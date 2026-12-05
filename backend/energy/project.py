"""The one company being analysed right now, saved locally under data/customers/ (git-ignored).

The uploaded files are kept as they came (in files/), and everything read from them is
worked out again at start. Only the user's choices and the AI's replies are saved.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import threading
import zipfile
from pathlib import Path

from . import combine, config, importer, intake
from .analysis import Tariff

SAMPLE_NAME = "example_factory.csv"
EXAMPLES = ("sample", "sandbox")  # never mixed with the company's own files
LOCATIONS = ("se", "other", "unknown")
MAX_FILES = 300
BILLS = ("invoice", "contract")  # documents whose fee is taken as the company's own
# Results saved with an older way of reading files are thrown away: they may be wrong.
SCHEMA = 3

log = logging.getLogger(__name__)

_NO_RESULTS = {"interview": None, "answers": {}, "feedback": [], "plan": None, "selected": []}


def _no_results() -> dict:
    return json.loads(json.dumps(_NO_RESULTS))


def _empty(tariff: dict | None = None) -> dict:
    return {
        "schema": SCHEMA,
        "source": None,  # "upload", "sample" or "sandbox"
        "next_id": 1,
        "files": [],  # {id, name, origin, stored, size, digest, mapping, role, document, suggestion}
        "problems": [],  # things that could not be taken in
        "confirmed": False,  # has the user approved how the files were read?
        "location": None,  # one of LOCATIONS
        "fact_choices": {},  # fact id -> the user's yes or no
        "tariff": tariff or Tariff().as_dict(),
        "own_fee": False,  # True when the fee is the company's own (invoice, or the user says so)
        "tariff_source": None,  # id of the document fact the fee was taken from
        "market": None,  # the marketplace: your power limit, the agent's words and your yes or no
        **_no_results(),
    }


def _entry(number: int, name: str, origin: str, content: bytes) -> dict:
    ext = intake.suffix(name)
    return {
        "id": number, "name": name, "origin": origin,
        "stored": f"{number}{ext if re.fullmatch(r'[.][a-z0-9]{1,8}', ext) else '.bin'}",
        "size": len(content), "digest": hashlib.sha256(content).hexdigest(),
        "mapping": {}, "role": None, "document": None, "suggestion": None,
    }


class Project:
    def __init__(self, directory: Path = config.CURRENT_PROJECT):
        self.directory = Path(directory)
        self.lock = threading.RLock()
        self.state = _empty()
        self.parsed: dict[int, intake.Parsed] = {}
        self.combined = combine.combine([])
        self.version = 0  # changes with the material, so slow AI replies about old material are dropped
        self._restore()

    # --- what there is ---------------------------------------------------------------

    @property
    def tariff(self) -> Tariff:
        return Tariff(**self.state["tariff"])

    @property
    def data(self) -> importer.Imported | None:
        return self.combined.data

    @property
    def confirmed(self) -> bool:
        return bool(self.state["confirmed"] and self.combined.ready)

    @property
    def files(self) -> list[dict]:
        return self.state["files"]

    def file(self, number: int) -> dict:
        for entry in self.files:
            if entry["id"] == number:
                return entry
        raise ValueError("That file no longer exists")

    def material(self, number: int) -> intake.Parsed | None:
        """What the AI can read in a file: a document, a picture, or notes beside measurements."""
        parsed = self.parsed[number]
        if parsed.kind in ("document", "image"):
            return parsed
        if parsed.kind == "measurement" and parsed.text:
            return intake.Parsed("document", text=parsed.text)
        return None

    def unread(self) -> dict[int, intake.Parsed]:
        """What is left to read. The same notes above many monthly exports are read once."""
        notes = {self.parsed[f["id"]].text for f in self.files if f["document"] and self.parsed[f["id"]].kind == "measurement"}
        out: dict[int, intake.Parsed] = {}
        for entry in self.files:
            material = self.material(entry["id"])
            if entry["document"] is not None or material is None:
                continue
            if self.parsed[entry["id"]].kind == "measurement":
                if material.text in notes:
                    continue
                notes.add(material.text)
            out[entry["id"]] = material
        return out

    def facts(self) -> list[dict]:
        """Every fact read from the documents, with the user's yes or no."""
        out = []
        for entry in self.files:
            document = entry["document"]
            for number, fact in enumerate(document["facts"] if document else [], 1):
                key = f"F{entry['id']}.{number}"
                out.append({
                    **fact, "id": key, "file_id": entry["id"], "file": entry["name"],
                    "from_bill": document["type"] in BILLS,
                    "use": self.state["fact_choices"].get(key, fact["verified"]),
                })
        return out

    def used_facts(self) -> list[dict]:
        return [f for f in self.facts() if f["use"]]

    def suggested_location(self) -> dict | None:
        found = {f["country"]: f for f in self.used_facts() if f["country"]}
        if len(found) != 1:
            return None
        country, fact = found.popitem()
        return {"value": country, "fact": fact["id"], "file": fact["file"], "quote": fact["quote"]}

    # --- saving ----------------------------------------------------------------------

    @property
    def _folder(self) -> Path:
        return self.directory / "files"

    def save(self) -> None:
        with self.lock:
            self.directory.mkdir(parents=True, exist_ok=True)
            temporary = self.directory / "project.tmp"
            temporary.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")
            temporary.replace(self.directory / "project.json")

    def _delete_files(self) -> None:
        (self.directory / "project.json").unlink(missing_ok=True)
        for old in self.directory.glob("upload.*"):  # left by an earlier version
            old.unlink(missing_ok=True)
        if self._folder.is_dir():
            for path in self._folder.iterdir():
                if path.is_file():
                    path.unlink(missing_ok=True)
            if not any(self._folder.iterdir()):
                self._folder.rmdir()

    def _restore(self) -> None:
        saved = self.directory / "project.json"
        if not saved.exists():
            return
        try:
            state = json.loads(saved.read_text(encoding="utf-8"))
            if state.get("schema") != SCHEMA:
                self._convert(state)
                return
            self.state = {**_empty(), **state}
            for entry in list(self.files):
                path = self._folder / entry["stored"]
                if path.exists():
                    self.parsed[entry["id"]] = intake.parse(entry["name"], path.read_bytes(), entry["mapping"] or None)
                else:
                    self.files.remove(entry)
            self._recombine()
        except Exception:  # a damaged save must not stop the app from starting
            log.warning("Could not restore the saved project; starting empty", exc_info=True)
            self.state, self.parsed, self.combined = _empty(), {}, combine.combine([])

    def _convert(self, old: dict) -> None:
        """A save from the one-file version: keep the file and the fee, check everything again."""
        self.state = _empty(old.get("tariff"))
        if old.get("source") == "sample":
            self.load_sample()
            return
        name = intake.clean_name(str(old.get("filename") or "data.csv"))
        path = self.directory / f"upload{intake.suffix(name)}"
        if old.get("source") == "upload" and path.exists():
            content = path.read_bytes()
            self.add(content, name)
            path.unlink(missing_ok=True)

    # --- changing ----------------------------------------------------------------------

    def _recombine(self) -> None:
        self.combined = combine.combine([
            combine.Source(f["id"], f["name"], self.parsed[f["id"]].data, f["role"])
            for f in self.files if self.parsed[f["id"]].kind == "measurement"
        ])

    def _drop_results(self) -> None:
        """The proposal no longer holds. What the user has typed is kept, so they can add data freely."""
        if self.files and (self.state["answers"] or self.state["feedback"]):
            self.state.update(plan=None, selected=[])
        else:
            self.state.update(_no_results())

    def _changed(self, measurements: bool) -> None:
        """The material is not what it was: the earlier proposal no longer holds."""
        if measurements:
            self.state["confirmed"] = False
            self._recombine()
        self._drop_results()
        self._sync_tariff()
        self.version += 1
        self.save()

    def add(self, content: bytes, filename: str) -> None:
        """Take in a file, or everything in an archive."""
        entries, problems = intake.expand(filename, content)
        with self.lock:
            seen = set() if self.state["source"] in EXAMPLES else {f["digest"] for f in self.files}
        parsed = []
        for entry in entries:
            digest = hashlib.sha256(entry.content).hexdigest()
            if digest in seen:
                problems.append(f"{entry.name} is already uploaded.")
                continue
            seen.add(digest)
            parsed.append((entry, intake.parse(entry.name, entry.content)))  # slow, so outside the lock
        if not parsed and not problems:
            problems.append(f"{intake.clean_name(filename)} contained no files.")

        with self.lock:
            if self.state["source"] in EXAMPLES:  # never mix an example with the company's own files
                self._clear()
            if len(self.files) + len(parsed) > MAX_FILES:
                raise ValueError(f"At most {MAX_FILES} files. Remove some first.")
            measurements = False
            self._folder.mkdir(parents=True, exist_ok=True)
            for entry, result in parsed:
                record = _entry(self.state["next_id"], entry.name, entry.origin, entry.content)
                self.state["next_id"] += 1
                (self._folder / record["stored"]).write_bytes(entry.content)
                self.files.append(record)
                self.parsed[record["id"]] = result
                measurements = measurements or result.kind == "measurement"
            self.state["source"] = "upload" if self.files else None
            self.state["problems"] = problems[:20]
            if parsed:
                self.state["confirmed"] = False  # back to the check, where new files are shown and read
                self._changed(measurements)
            else:
                self.save()

    def _clear(self) -> None:
        self._delete_files()
        self.state, self.parsed, self.combined = _empty(self.state["tariff"]), {}, combine.combine([])

    def remove(self, number: int) -> None:
        with self.lock:
            record = self.file(number)
            measurements = self.parsed[number].kind == "measurement"
            (self._folder / record["stored"]).unlink(missing_ok=True)
            self.files.remove(record)
            del self.parsed[number]
            self.state["fact_choices"] = {
                k: v for k, v in self.state["fact_choices"].items() if not k.startswith(f"F{number}.")
            }
            self.state["problems"] = []
            if not self.files:
                self.state["source"] = None
                self.state["location"] = None
            self._changed(measurements)

    def load_sample(self) -> None:
        content = (config.SAMPLE / SAMPLE_NAME).read_bytes()
        with self.lock:
            self._clear()
            self.add(content, SAMPLE_NAME)
            self.state.update(source="sample", location="other")  # an Irish factory
            self.save()

    def load_sandbox(self) -> None:
        """The made-up company in data/sandbox_foretag/, as if all its files were uploaded at once."""
        paths = sorted(p for p in config.SANDBOX_COMPANY.glob("*") if p.is_file())
        if not paths:
            raise ValueError("The example company's files are missing from data/sandbox_foretag.")
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as archive:
            for path in paths:
                archive.write(path, path.name)
        with self.lock:
            self.reset()  # no fee or answers from anything analysed before
            self.add(packed.getvalue(), "voltedge_files.zip")
            self.state["source"] = "sandbox"
            self.save()

    def correct(self, number: int, changes: dict) -> None:
        """The user's corrections to how a measurement file is read. None returns a setting to automatic."""
        with self.lock:
            record = self.file(number)
            if self.parsed[number].kind != "measurement":
                raise ValueError("The file has no readings")
            mapping = dict(record["mapping"])
            role = record["role"]
            if "total_column" in changes and "unit" not in changes:
                mapping.pop("unit", None)  # the unit belonged to the previous column
            for key, value in changes.items():
                if key == "role":
                    if value not in (None, *combine.ROLES):
                        raise ValueError("Unknown choice for how to use the file")
                    role = value
                elif value is None:
                    mapping.pop(key, None)
                else:
                    mapping[key] = value
            if mapping != record["mapping"]:  # fails before anything is changed
                content = (self._folder / record["stored"]).read_bytes()
                self.parsed[number] = intake.measurement(record["name"], content, mapping)
            record.update(mapping=mapping, role=role, suggestion=None)
            self._changed(measurements=True)

    def set_readings(self, readings: dict[int, dict]) -> None:
        """What the AI found in some of the documents."""
        with self.lock:
            for entry in self.files:
                if entry["id"] in readings:
                    entry["document"] = readings[entry["id"]]
            self._changed(measurements=False)

    def use_fact(self, key: str, use: bool) -> None:
        with self.lock:
            if key not in {f["id"] for f in self.facts()}:
                raise ValueError("That fact no longer exists")
            self.state["fact_choices"][key] = use
            self._changed(measurements=False)

    def _sync_tariff(self) -> None:
        """Take the power fee from the company's own bill, when exactly one fee is found there."""
        if self.state["own_fee"] and not self.state["tariff_source"]:
            return  # the user's own figures stand
        bills = [f for f in self.used_facts() if f["from_bill"]]
        priced = [f for f in bills if f["fee"]]
        if len({round(f["fee"], 2) for f in priced}) == 1:
            tariff = {**self.state["tariff"], "fee": priced[0]["fee"]}
            for field in ("basis", "window"):
                found = {f[field] for f in bills if f[field]}
                if len(found) == 1:
                    tariff[field] = found.pop()
            self.state.update(tariff=tariff, own_fee=True, tariff_source=priced[0]["id"])
        elif self.state["tariff_source"]:  # the fact it came from is gone or contradicted
            self.state.update(tariff=Tariff().as_dict(), own_fee=False, tariff_source=None)

    def set_tariff(self, tariff: Tariff, own: bool | None) -> None:
        with self.lock:
            self.state.update(tariff=tariff.as_dict(), tariff_source=None)
            if own is not None:
                self.state["own_fee"] = own
            self.save()

    def confirm(self, location: str) -> None:
        with self.lock:
            if not self.files:
                raise ValueError("Upload data first")
            if not self.combined.ready:
                raise ValueError("Solve the questions and errors in the check first.")
            if location not in LOCATIONS:
                raise ValueError("Choose where the site is.")
            if location != self.state["location"] and self.state["interview"]:
                self._drop_results()  # the AI was told another place
                self.version += 1
            self.state.update(confirmed=True, location=location)
            for entry in self.files:
                entry["suggestion"] = None
            self.save()

    def unconfirm(self) -> None:
        with self.lock:
            self.state["confirmed"] = False
            self.version += 1
            self.save()

    def reset(self) -> None:
        with self.lock:
            self._delete_files()
            self.state, self.parsed, self.combined = _empty(), {}, combine.combine([])
            self.version += 1
