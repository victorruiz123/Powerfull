"""Take in whatever the company uploads: unpack it, and say what each file is.

Every file ends up as "measurement" (values over time, read by importer.py), "document"
(text), "image" (also scanned PDFs) or "unreadable". Nothing is rejected outright.
Archives are unpacked in memory; their paths are never written to disk.
"""
from __future__ import annotations

import email
import gzip
import io
import logging
import re
import tarfile
import xml.etree.ElementTree as ElementTree
import zipfile
from dataclasses import dataclass
from email import policy
from html.parser import HTMLParser
from pathlib import PurePosixPath

import pandas as pd

from . import importer, tables
from .tables import MAX_BYTES, DataError

MAX_ENTRIES = 300
MAX_UNPACKED = 600 * 1024 * 1024
MAX_TEXT = 200_000  # characters kept per document
MAX_TABLE_ROWS = 300  # rows of a table that is read as a document
MAX_INLINE = 14 * 1024 * 1024  # largest file sent as it is to the model
MAX_XML_PART = 50 * 1024 * 1024

IMAGES = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif",
    ".bmp": "image/bmp", ".tif": "image/tiff", ".tiff": "image/tiff", ".heic": "image/heic", ".heif": "image/heif",
}
_ZIP_DOCUMENTS = (".xlsx", ".xlsm", ".docx", ".pptx", ".odt", ".ods", ".odp")

log = logging.getLogger(__name__)


@dataclass
class Entry:
    name: str
    origin: str  # name of the archive or mail it came from, or ""
    content: bytes


@dataclass
class Parsed:
    kind: str  # "measurement", "document", "image" or "unreadable"
    note: str = ""
    data: importer.Imported | None = None
    text: str = ""  # a document's text, or what stands beside the values in a measurement file
    blob: bytes | None = None  # sent to the model when there is no text to read
    mime: str | None = None


def suffix(name: str) -> str:
    return PurePosixPath(name.lower()).suffix


def clean_name(name: str) -> str:
    """The file name without any folders, safe to show."""
    last = re.split(r"[\\/]", name)[-1]
    return re.sub(r"[\x00-\x1f]", "", last).strip()[:120] or "file"


# --- archives ------------------------------------------------------------------------

def _hidden(path: str) -> bool:
    return any(part.startswith(".") or part == "__MACOSX" for part in re.split(r"[\\/]", path) if part not in ("", ".", ".."))


def _read_limited(stream, limit: int) -> bytes:
    content = stream.read(limit + 1)
    if len(content) > limit:
        raise DataError("The archive is too large when unpacked.")
    return content


def _members(name: str, content: bytes, left: int):
    """(path, content, problem) for everything inside an archive."""
    lower = name.lower()
    if lower.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
        with tarfile.open(fileobj=io.BytesIO(content)) as archive:
            for member in archive:
                if member.isfile() and not _hidden(member.name):
                    data = _read_limited(archive.extractfile(member), min(left, MAX_BYTES))
                    left -= len(data)
                    yield member.name, data, None
    elif lower.endswith(".gz"):
        with gzip.GzipFile(fileobj=io.BytesIO(content)) as stream:
            yield name[:-3], _read_limited(stream, min(left, MAX_BYTES)), None
    else:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for info in archive.infolist():
                if info.is_dir() or _hidden(info.filename):
                    continue
                if info.flag_bits & 0x1:
                    yield info.filename, b"", "The file is password protected."
                    continue
                with archive.open(info) as stream:
                    data = _read_limited(stream, min(left, MAX_BYTES))
                left -= len(data)
                yield info.filename, data, None


def _is_archive(name: str, content: bytes) -> bool:
    ext = suffix(name)
    if ext in (".zip", ".tar", ".tgz", ".gz") or name.lower().endswith((".tar.bz2", ".tar.xz")):
        return True
    return content[:4] == b"PK\x03\x04" and ext not in _ZIP_DOCUMENTS and ext not in tables.EXTENSIONS


def expand(name: str, content: bytes, origin: str = "", depth: int = 0) -> tuple[list[Entry], list[str]]:
    """The files to read, and what had to be left out."""
    name = clean_name(name)
    if suffix(name) == ".eml" and depth < 2:
        entries = [Entry(name, origin, content)]
        for part_name, data in _attachments(content):
            inner, _ = expand(part_name, data, name, depth + 1)
            entries += inner
        return entries[:MAX_ENTRIES], []
    if not _is_archive(name, content):
        return [Entry(name, origin, content)], []
    if depth >= 2:
        return [], [f"{name}: archives inside archives are not unpacked."]

    entries: list[Entry] = []
    problems: list[str] = []
    left = MAX_UNPACKED
    try:
        for path, data, problem in _members(name, content, left):
            if problem:
                problems.append(f"{clean_name(path)}: {problem}")
                continue
            left -= len(data)
            inner, more = expand(path, data, name, depth + 1)
            entries += inner
            problems += more
            if len(entries) > MAX_ENTRIES:
                problems.append(f"{name}: only the first {MAX_ENTRIES} files were read.")
                break
    except DataError as error:
        problems.append(f"{name}: {error}")
    except Exception as error:  # damaged or unsupported archives raise many different types
        log.warning("Could not unpack an archive (%s)", type(error).__name__)
        problems.append(f"{name}: the archive could not be unpacked.")
    return entries[:MAX_ENTRIES], problems


# --- text out of documents -------------------------------------------------------------

def _attachments(content: bytes):
    try:
        message = email.message_from_bytes(content, policy=policy.default)
        for part in message.iter_attachments():
            data = part.get_payload(decode=True)
            if data and part.get_filename():
                yield part.get_filename(), data
    except Exception:  # a broken mail is still listed, just without attachments
        return


class _Html(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        self.hidden += tag in ("script", "style")
        if tag in ("tr", "p", "br", "div", "li", "h1", "h2", "h3", "table"):
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" | ")

    def handle_endtag(self, tag):
        self.hidden -= tag in ("script", "style") and self.hidden > 0

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _html(text: str) -> str:
    parser = _Html()
    parser.feed(text)
    return "".join(parser.parts)


def _mail(content: bytes) -> str:
    message = email.message_from_bytes(content, policy=policy.default)
    body = message.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body else ""
    if body and body.get_content_type() == "text/html":
        text = _html(text)
    return f"Subject: {message.get('subject', '')}\n{text}"  # addresses are left out


def _rtf(text: str) -> str:
    text = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1252", "replace"), text)
    text = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m[1]) % 65536), text)
    text = re.sub(r"\\(par|line|row)\b ?", "\n", text)
    text = re.sub(r"\\(tab|cell)\b ?", " | ", text)
    return re.sub(r"\\[a-zA-Z]+-?\d* ?|\\[^a-zA-Z]|[{}]", "", text)


def _zip_xml(content: bytes, wanted: str) -> list[ElementTree.Element]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = sorted(
            (n for n in archive.namelist() if re.fullmatch(wanted, n)),
            key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n)],
        )
        roots = []
        for name in names[:300]:
            with archive.open(name) as stream:
                roots.append(ElementTree.fromstring(_read_limited(stream, MAX_XML_PART)))
        return roots


def _office(content: bytes, ext: str) -> str:
    """Word, PowerPoint and OpenDocument files: one line per paragraph or table row."""
    wanted = {".docx": r"word/document\.xml", ".pptx": r"ppt/slides/slide\d+\.xml"}.get(ext, r"content\.xml")
    lines: list[str] = []

    def local(element) -> str:
        return element.tag.rsplit("}", 1)[-1]

    def paragraph_text(element) -> str:
        if ext in (".docx", ".pptx"):
            return "".join(e.text or "" for e in element.iter() if local(e) == "t")
        return "".join(element.itertext())

    def walk(element):
        kind = local(element)
        if kind in ("tr", "table-row"):
            cells = [
                " ".join(paragraph_text(p) for p in cell.iter() if local(p) in ("p", "h")).strip()
                for cell in element if local(cell) in ("tc", "table-cell")
            ]
            lines.append(" | ".join(c for c in cells if c))
        elif kind in ("p", "h"):
            lines.append(paragraph_text(element))
        else:
            for child in element:
                walk(child)

    for root in _zip_xml(content, wanted):
        walk(root)
    return "\n".join(line for line in lines if line.strip())


def table_text(rows: list[list[str]], limit: int = MAX_TABLE_ROWS) -> str:
    """"header: value" per row, so that a quoted row still says what its numbers mean."""
    rows = [row for row in rows if any(row)]
    if not rows:
        return ""
    filled = [sum(bool(c) for c in row) for row in rows[:20]]
    header_at = filled.index(max(filled))
    header = rows[header_at]
    lines = [" ".join(c for c in row if c) for row in rows[:header_at]]
    if len(rows) == header_at + 1:
        lines.append(" | ".join(c for c in header if c))
    for row in rows[header_at + 1: header_at + 1 + limit]:
        pairs = [
            f"{header[i]}: {cell}" if i < len(header) and header[i] else cell
            for i, cell in enumerate(row) if cell
        ]
        lines.append(" | ".join(pairs))
    if len(rows) - header_at - 1 > limit:
        lines.append(f"(The table has {len(rows) - header_at - 1} rows; the first {limit} are shown.)")
    return "\n".join(lines)


def _sheets_text(content: bytes, skip: str | None = None) -> str:
    book = pd.read_excel(io.BytesIO(content), sheet_name=None, header=None, dtype=object, nrows=MAX_TABLE_ROWS + 20)
    parts = []
    for name, frame in book.items():
        if str(name) == skip:
            continue
        rows = [[tables._cell(v) for v in row] for row in frame.itertuples(index=False, name=None)]
        text = table_text(rows)
        if text:
            parts.append(f"Sheet {name}:\n{text}")
    return "\n\n".join(parts)


def _table_document(name: str, content: bytes) -> str:
    ext = suffix(name)
    if ext in tables.SPREADSHEETS:
        return _sheets_text(content)
    if ext in (".json", ".xml"):
        return tables.decode(content)
    if ext == ".parquet":
        return table_text(tables._parquet(content))
    if ext in (".csv", ".tsv"):
        return table_text(tables._text(content)[0])
    return tables.decode(content)


def _pdf(content: bytes, name: str) -> Parsed:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted and not reader.decrypt(""):
            return Parsed("unreadable", "The PDF is password protected.")
        pages = len(reader.pages)
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:200])
    except Exception as error:  # pypdf raises many different types
        log.warning("Could not read a PDF (%s)", type(error).__name__)
        return Parsed("unreadable", "The PDF could not be read.")
    length = f"{pages} {'page' if pages == 1 else 'pages'}"
    if len(text.strip()) >= 80 * min(pages, 5):
        return Parsed("document", f"PDF, {length}", text=text[:MAX_TEXT])
    if len(content) <= MAX_INLINE:
        return Parsed("image", f"Scanned PDF, {length}: the text cannot be read directly", text=text[:MAX_TEXT],
                      blob=content, mime="application/pdf")
    return Parsed("unreadable", "A scanned PDF that is too large. Split it into smaller parts.")


def _image(content: bytes, ext: str) -> Parsed:
    mime = IMAGES.get(ext, "image/png")
    try:
        from PIL import Image

        picture = Image.open(io.BytesIO(content))
        picture.thumbnail((2200, 2200))
        buffer = io.BytesIO()
        picture.convert("RGB").save(buffer, "JPEG", quality=85)
        return Parsed("image", "Image", blob=buffer.getvalue(), mime="image/jpeg")
    except Exception:  # formats Pillow cannot open, such as HEIC
        if mime in ("image/heic", "image/heif") and len(content) <= MAX_INLINE:
            return Parsed("image", "Image", blob=content, mime=mime)
        return Parsed("unreadable", "The image could not be read.")


def _document(text: str, note: str) -> Parsed:
    text = text.replace("\x00", "").strip()
    if not text:
        return Parsed("unreadable", "The file holds no readable text.")
    return Parsed("document", note, text=text[:MAX_TEXT])


def _beside_the_values(name: str, content: bytes, data: importer.Imported) -> str:
    """Notes above the table and other sheets: often says what the site is."""
    parts = [line for line in data.preamble if len(line) > 3]
    if suffix(name) in tables.SPREADSHEETS:
        try:
            other = _sheets_text(content, skip=data.mapping.get("sheet"))
            parts += [other] if other else []
        except Exception:
            pass
    text = "\n".join(parts).strip()
    return text[:20_000] if len(text) >= 40 else ""


def measurement(name: str, content: bytes, mapping: dict | None = None) -> Parsed:
    """Read as values over time. Raises DataError if the file is not that."""
    data = importer.load(content, name if suffix(name) in tables.EXTENSIONS else f"{name}.csv", mapping, min_days=0)
    return Parsed("measurement", data=data, text=_beside_the_values(name, content, data))


def parse(name: str, content: bytes, mapping: dict | None = None) -> Parsed:
    ext = suffix(name)
    if len(content) > MAX_BYTES:
        return Parsed("unreadable", "The file is larger than 200 MB.")
    if not content.strip():
        return Parsed("unreadable", "The file is empty.")
    try:
        if content[:5] == b"%PDF-" or ext == ".pdf":
            return _pdf(content, name)
        if ext in IMAGES or content[:8] == b"\x89PNG\r\n\x1a\n" or content[:3] == b"\xff\xd8\xff":
            return _image(content, ext)
        if ext in (".docx", ".pptx", ".odt", ".odp"):
            return _document(_office(content, ext), {".docx": "Word", ".pptx": "PowerPoint"}.get(ext, "OpenDocument"))
        if ext in (".html", ".htm"):
            return _document(_html(tables.decode(content)), "Web page")
        if ext == ".eml":
            return _document(_mail(content), "Email")
        if ext == ".rtf":
            return _document(_rtf(tables.decode(content)), "Text")
        if ext in (".md", ".log", ".yaml", ".yml", ".ini"):
            return _document(tables.decode(content), "Text")
        if ext in (".doc", ".ppt", ".msg"):
            return Parsed("unreadable", "An old Office format. Save as .docx, .pptx or PDF and upload again.")

        binary = b"\x00" in content[:4000] and content[:2] not in (b"\xff\xfe", b"\xfe\xff")
        if ext not in tables.EXTENSIONS and binary:
            return Parsed("unreadable", "This file type cannot be read.")
        try:
            return measurement(name, content, mapping)
        except DataError as error:
            if mapping:  # the saved choices no longer fit: read it from scratch
                return parse(name, content)
            why = str(error)
        sheet_like = ext == ".parquet" or ext in tables.SPREADSHEETS
        if binary and not sheet_like:
            return Parsed("unreadable", why)
        try:
            text = _table_document(name, content)
        except Exception:  # not even readable as a plain table
            return Parsed("unreadable", why)
        tabular = sheet_like or ext in (".csv", ".tsv", ".json", ".xml")
        if not tabular:
            return _document(text, "Text")
        return _document(text, "Table without a time series" if "date and time" in why else f"Table used as background material. {why}")
    except DataError as error:
        return Parsed("unreadable", str(error))
    except Exception as error:  # one broken file must never stop the others
        log.warning("Could not read an uploaded file (%s)", type(error).__name__, exc_info=True)
        return Parsed("unreadable", "The file could not be read.")
