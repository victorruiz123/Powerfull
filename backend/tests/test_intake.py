"""Any file the company uploads: formats, archives, and several measurement files together."""
import io
import json
import zipfile

import pandas as pd
import pytest

from energy import combine, intake

from conftest import make_csv

HOURS = pd.date_range("2025-03-01", periods=240, freq="h")


def value(t) -> int:
    return 20 + (t.hour % 12) * 3


def series(name: str = "Förbrukning (kWh)", stamps=HOURS, number=value) -> bytes:
    return ("Tid;" + name + "\n" + "\n".join(f"{t:%Y-%m-%d %H:%M};{number(t)}" for t in stamps)).encode()


def zipped(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def docx(*paragraphs: str, row: tuple = ()) -> bytes:
    def run(text):
        return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"

    table = "<w:tbl><w:tr>" + "".join(f"<w:tc>{run(c)}</w:tc>" for c in row) + "</w:tr></w:tbl>" if row else ""
    body = "".join(run(p) for p in paragraphs) + table
    xml = f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>'
    return zipped({"word/document.xml": xml.encode()})


def sources(*files, roles: dict | None = None) -> list[combine.Source]:
    out = []
    for number, (name, content) in enumerate(files, 1):
        parsed = intake.parse(name, content)
        assert parsed.kind == "measurement", (name, parsed.note)
        out.append(combine.Source(number, name, parsed.data, (roles or {}).get(number)))
    return out


# --- formats -------------------------------------------------------------------------

def test_the_same_values_in_every_table_format():
    frame = pd.DataFrame({"Tidpunkt": HOURS, "Förbrukning (kWh)": [value(t) for t in HOURS]})
    texts = frame.assign(Tidpunkt=frame["Tidpunkt"].dt.strftime("%Y-%m-%d %H:%M"))
    excel, ods, parquet = io.BytesIO(), io.BytesIO(), io.BytesIO()
    frame.to_excel(excel, index=False)
    frame.to_excel(ods, index=False, engine="odf")
    frame.to_parquet(parquet)
    rows = texts.to_dict("records")
    xml = "<data>" + "".join(f'<value time="{r["Tidpunkt"]}"><kWh>{r["Förbrukning (kWh)"]}</kWh></value>' for r in rows) + "</data>"
    files = {
        "a.csv": texts.to_csv(index=False, sep=";").encode(),
        "a.tsv": texts.to_csv(index=False, sep="\t").encode(),
        "a.txt": texts.to_csv(index=False, sep="|").encode(),
        "utf16.csv": texts.to_csv(index=False, sep="\t").encode("utf-16"),
        "a.xlsx": excel.getvalue(),
        "a.ods": ods.getvalue(),
        "a.parquet": parquet.getvalue(),
        "a.json": json.dumps({"site": "x", "readings": rows}).encode(),
        "columns.json": json.dumps({"time": list(texts["Tidpunkt"]), "kWh": [value(t) for t in HOURS]}).encode(),
        "a.xml": xml.encode(),
        "no_extension": texts.to_csv(index=False, sep=";").encode(),
    }
    for name, content in files.items():
        parsed = intake.parse(name, content)
        assert parsed.kind == "measurement", (name, parsed.note)
        data = parsed.data
        assert data.unit == "kWh" and len(data.kw) == 240, name
        assert data.kw[data.total_column].iloc[13] == value(HOURS[13]), name


def test_one_row_per_meter_becomes_one_column_per_meter():
    lines = ["Tidpunkt;Mätare;Förbrukning;Enhet"]
    for t in HOURS:
        lines += [f"{t:%Y-%m-%d %H:%M};Huvudmätare;{value(t) * 3};kWh", f"{t:%Y-%m-%d %H:%M};Kompressor;{value(t)};kWh"]
    data = intake.parse("lang.csv", "\n".join(lines).encode()).data
    assert data.total_column == "Huvudmätare (kWh)" and data.columns == ["Huvudmätare (kWh)", "Kompressor (kWh)"]
    assert data.kw.iloc[13, 0] == 3 * value(HOURS[13]) and len(data.kw) == 240 and "varsin kolumn" in data.notes[0]


def test_documents_of_different_kinds_are_read_as_text():
    word = intake.parse("m.docx", docx("Maskinlista för verkstaden", row=("Ugn", "80 kW")))
    assert word.kind == "document" and "Ugn | 80 kW" in word.text
    page = intake.parse("s.html", b"<html><script>x()</script><p>Skift 06-15</p></html>")
    assert page.text == "Skift 06-15"
    mail = intake.parse("m.eml", b"From: a@b.se\nSubject: Ugnen\n\nUgnen drar 80 kW.\n")
    assert "Ugnen drar 80 kW." in mail.text and "a@b.se" not in mail.text
    sheet = io.BytesIO()
    pd.DataFrame({"Maskin": ["Ugn"], "Effekt (kW)": [80]}).to_excel(sheet, index=False)
    listed = intake.parse("lista.xlsx", sheet.getvalue())
    assert listed.kind == "document" and "Maskin: Ugn | Effekt (kW): 80" in listed.text
    daily = intake.parse("dygn.csv", ("Datum;kWh\n" + "\n".join(f"2025-01-{d:02d};100" for d in range(1, 31))).encode())
    assert daily.kind == "document" and "dygns" in daily.note and "kWh: 100" in daily.text
    prices = intake.parse("pris.csv", series("Pris (SEK)"))
    assert prices.kind == "document"  # dated numbers that are not consumption


def test_pictures_and_unreadable_files_are_listed_not_refused():
    from PIL import Image

    picture = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(picture, "PNG")
    shown = intake.parse("skylt.png", picture.getvalue())
    assert shown.kind == "image" and shown.blob and shown.mime == "image/jpeg"
    for name, content in (("a.exe", b"MZ\x00\x00\x01"), ("tom.csv", b""), ("gammal.doc", b"\xd0\xcf\x11\xe0"),
                          ("trasig.pdf", b"%PDF-1.4 nonsense"), ("trasig.xlsx", b"not excel")):
        parsed = intake.parse(name, content)
        assert parsed.kind == "unreadable" and parsed.note, name


# --- archives --------------------------------------------------------------------------

def test_archives_are_unpacked_in_memory(tmp_path, monkeypatch):
    inner = zipped({"c.txt": b"en anteckning"})
    content = zipped({
        "data/a.csv": series(), "../../b.md": b"# om oss", "__MACOSX/a.csv": b"skr", ".dold": b"x", "mer.zip": inner,
    })
    monkeypatch.chdir(tmp_path)
    entries, problems = intake.expand("allt.zip", content)
    assert [(e.name, e.origin) for e in entries] == [("a.csv", "allt.zip"), ("b.md", "allt.zip"), ("c.txt", "mer.zip")]
    assert not problems and not list(tmp_path.iterdir())


def test_a_huge_archive_is_stopped(monkeypatch):
    monkeypatch.setattr(intake, "MAX_UNPACKED", 1000)
    entries, problems = intake.expand("bomb.zip", zipped({"a.csv": b"0" * 5000}))
    assert not entries and "för stort" in problems[0]


def test_an_office_file_is_not_unpacked():
    assert [e.name for e in intake.expand("m.docx", docx("x"))[0]] == ["m.docx"]


# --- several measurement files ---------------------------------------------------------

def test_periods_of_the_same_meter_are_joined_and_overlaps_counted_once():
    first, second = HOURS[:130], HOURS[120:]
    result = combine.combine(sources(("jan.csv", series(stamps=first)), ("feb.csv", series(stamps=second))))
    assert result.ready and [r.role for r in result.roles.values()] == ["main", "main"]
    assert len(result.data.kw) == 240 and not result.data.kw.index.duplicated().any()
    assert "10 mätvärden fanns i flera filer" in " ".join(result.data.notes)


def test_a_part_meter_becomes_a_machine_and_is_never_added_to_the_total():
    main = ("huvudmätare.csv", series())
    quarters = pd.date_range("2025-03-01", periods=960, freq="15min")
    part = ("kompressor.csv", series("Förbrukning (kW)", quarters, lambda t: 4 + t.minute // 15))
    result = combine.combine(sources(part, main))
    assert result.ready and result.roles[1].role == "part" and result.roles[2].role == "main"
    data = result.data
    assert data.columns == ["Förbrukning (kWh)", "kompressor (kW)"]
    assert data.kw["Förbrukning (kWh)"].iloc[5] == value(HOURS[5])
    assert data.kw["kompressor (kW)"].iloc[5] == pytest.approx(5.5)  # the hour's mean


def test_which_meter_is_the_site_is_asked_when_nothing_says_so():
    one = ("a.csv", series())
    other = ("b.csv", series(number=lambda t: value(t) * 2))
    result = combine.combine(sources(one, other))
    assert not result.ready and {r.role for r in result.roles.values()} == {"ask"} and len(result.questions) == 2
    chosen = combine.combine(sources(one, other, roles={1: "main", 2: "off"}))
    assert chosen.ready and chosen.data.kw.iloc[5, 0] == value(HOURS[5])
    assert not combine.combine(sources(one, other, roles={1: "off", 2: "off"})).ready


def test_a_part_of_a_month_is_accepted_but_too_little_altogether_is_not():
    short = combine.combine(sources(("dag.csv", series(stamps=HOURS[:48]))))
    assert not short.ready and "minst 7 dagars" in short.data.checks[0]["text"]
    both = combine.combine(sources(("a.csv", series(stamps=HOURS[:120])), ("b.csv", series(stamps=HOURS[120:]))))
    assert both.ready
