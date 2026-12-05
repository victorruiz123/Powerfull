"""Make the test company: a year of made-up measurements and documents for one fictional factory.

Everything written here is invented. Run from the project root:

    .venv/Scripts/python -X utf8 scripts/make_sandbox_company.py

Writes data/sandbox_foretag/underlag/ (what a company would hand in), a zip of it,
and data/sandbox_foretag/ANSWER_KEY.md (what is built into the data, to check the app against).
"""
from __future__ import annotations

import io
import sys
import zipfile
from email.message import EmailMessage
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from energy import analysis  # noqa: E402  (billed the same way as in the app, so the invoice agrees)

OUT = ROOT / "data" / "sandbox_foretag"
FILES = OUT / "underlag"
ZIP = OUT / "voltedge_files.zip"

COMPANY = "VoltEdge Components AB"
FEE = 89.0  # SEK per kW and month, made up
SUBSCRIBED_KW = 640
OVERRUN_FEE = 150
ENERGY_ORE = 8.5
COLD_START = "2026-01-12"  # everything starts at once on a cold morning after the holidays
CLOSED = {
    "2025-12-24", "2025-12-25", "2025-12-26", "2025-12-29", "2025-12-30", "2025-12-31", "2026-01-01", "2026-01-02",
    "2026-01-05", "2026-01-06", "2026-04-03", "2026-04-06", "2026-05-01", "2026-05-14", "2026-06-19",
}
SUMMER = ("2026-07-13", "2026-07-26")  # reduced production

METERS = {  # file name -> key of the load
    "SMT line": "smt", "Reflow oven": "oven", "Test chamber": "test", "Compressor": "compressor",
    "Ventilation": "ventilation", "EV chargers": "ev", "Forklift chargers": "truck",
}


def loads() -> tuple[pd.DatetimeIndex, dict[str, np.ndarray]]:
    """Mean kW per quarter hour for every part of the factory."""
    rng = np.random.default_rng(7)
    index = pd.date_range("2025-12-01", "2026-11-30 23:45", freq="15min")
    n = len(index)
    hour = (index.hour + index.minute / 60).to_numpy()
    date = index.strftime("%Y-%m-%d").to_numpy()
    days = pd.date_range(index[0], index[-1], freq="D")
    day_of = np.repeat(np.arange(len(days)), 96)

    def daily(mean: float, spread: float) -> np.ndarray:
        return rng.normal(mean, spread, len(days))[day_of]

    def chance(share: float) -> np.ndarray:
        return (rng.random(len(days)) < share)[day_of]

    def noise(spread: float) -> np.ndarray:
        return rng.normal(0, spread, n)

    work = (index.day_of_week.to_numpy() < 5) & ~np.isin(date, list(CLOSED))
    reduced = work & (date >= SUMMER[0]) & (date <= SUMMER[1])
    full = work & ~reduced
    friday = index.day_of_week.to_numpy() == 4
    cold = date == COLD_START
    winter = np.cos(2 * np.pi * (index.day_of_year.to_numpy() - 15) / 365)  # 1 mid January, -1 mid July
    end = np.where(friday, 14.0, 15.75)

    def at(start: float, stop) -> np.ndarray:
        return (hour >= start) & (hour < stop)

    out: dict[str, np.ndarray] = {}

    # No meter of its own: standby, servers, lighting, offices and the lunch kitchen.
    base = 34 + noise(1.5)
    day = np.select([at(6, 6.5), at(6.5, 16.5), at(16.5, 18)], [30, 62, 25], 0) + np.where(at(11, 13), 14, 0)
    out["other"] = base + work * (day * daily(1, 0.04) + noise(3))

    heating = np.maximum(winter, 0) * 30
    cooling = np.maximum(-winter, 0) * 22 * np.where(at(10, 16), 1.0, 0.4)
    running = (58 + heating + cooling) * daily(1, 0.04) + noise(2) + cold * 22
    out["ventilation"] = np.where(work & at(6, 17), running, np.where(work & at(5.75, 6), 45, 14 + noise(0.6)))

    line = daily(1, 0.06)
    smt = np.where(at(7, 7.25), 88, np.where(at(12, 12.5), 76, 128 * line + noise(8)))
    out["smt"] = np.where(full & at(7, end), smt, 1.5)

    warm_minutes = np.where(cold, 8.0, 7.75)
    warm = (168 + cold * 18) * daily(1, 0.02)
    oven = np.where(hour < warm_minutes, warm, np.where(hour < end - 0.25, 92 + noise(4), 30))
    out["oven"] = np.where(full & at(7, end), oven, 0.5)

    # A six hour test cycle, started at 07:00 out of habit.
    swing = np.where((index.minute.to_numpy() // 15) % 2 == 0, 14, -14)
    testing = work & chance(0.88) & at(7, 13)
    out["test"] = np.where(testing, 62 * daily(1, 0.03) + swing + noise(1), 1.0)

    # Nights and weekends the compressor feeds leaks.
    pressing = np.where(at(6.75, 7.25), 52 + cold * 3, 31 + noise(5))
    out["compressor"] = np.where(full & at(6.75, 16), pressing, np.where(reduced & at(7, 16), 22 + noise(3), 9 + noise(0.8)))

    # Cars are plugged in when people arrive; nothing limits the chargers.
    charging = np.select(
        [at(7, 7.25), at(7.25, 7.75), at(7.75, 9), at(9, 10), at(10, 11), at(11, 12), at(12, 15)],
        [30, 66, 74, 52, 30, 14, 4], 0.0,
    )
    cars = daily(1, 0.13) * np.where(index.day_of_week.to_numpy() == 0, 1.08, 1.0) * np.where(reduced, 0.6, 1.0)
    out["ev"] = work * np.clip(charging * cars + noise(1.5) * (charging > 0), 0, 88)

    forgotten = chance(0.3) | cold
    truck = np.where(at(11.5, 13), 31, 0) + np.where(at(15, 19), 23, 0) + np.where(at(7, 8) & forgotten, 28, 0)
    out["truck"] = work * np.clip(truck + noise(1) * (truck > 0), 0, 48)

    return index, {key: np.clip(values, 0, None) for key, values in out.items()}


# --- writing files without extra libraries -------------------------------------------

def csv(path: Path, column: str, energy: pd.Series) -> None:
    frame = pd.DataFrame({"Timestamp": energy.index.strftime("%Y-%m-%d %H:%M"), column: energy.round(2).to_numpy()})
    path.write_text(frame.to_csv(index=False, lineterminator="\n"), encoding="utf-8")


def pdf(path: Path, lines: list[str]) -> None:
    """A one page PDF with selectable text."""
    def text(line: str) -> bytes:
        return line.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    stream = b"BT /F1 10 Tf 15 TL 50 790 Td " + b" ".join(b"(" + text(line) + b") Tj T*" for line in lines) + b" ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    table = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, table)
    path.write_bytes(bytes(out))


def docx(path: Path, paragraphs: list[str]) -> None:
    body = "".join(f'<w:p><w:r><w:t xml:space="preserve">{escape(p)}</w:t></w:r></w:p>' for p in paragraphs)
    parts = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>",
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>",
        "word/document.xml": '<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>',
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in parts.items():
            archive.writestr(name, content)


def equipment_list(path: Path) -> None:
    book = Workbook()
    sheet = book.active
    sheet.title = "Machines"
    sheet.append(["Equipment", "Rated power (kW)", "Own meter", "Comment"])
    for row in (
        ["SMT line (surface mounting)", 240, "Yes", "Staffed production line"],
        ["Reflow oven", 210, "Yes", "Heated before production"],
        ["Test chamber (climate chamber)", 80, "Yes", "Test cycles"],
        ["Compressor (compressed air)", 55, "Yes", ""],
        ["Ventilation with cooling and heating", 120, "Yes", "Supplies the cleanroom"],
        ["EV chargers, 8 outlets of 11 kW", 88, "Yes", "Employees' cars"],
        ["Forklift chargers, 6 units of 8 kW", 48, "Yes", "Warehouse forklifts"],
        ["Lighting, offices and servers", None, "No", ""],
        ["Lunch kitchen", 25, "No", ""],
    ):
        sheet.append(row)
    for letter, width in zip("ABCD", (38, 18, 12, 30)):
        sheet.column_dimensions[letter].width = width
    book.save(path)


OPERATION = [
    "INVENTED TEST DOCUMENT. The company and the information do not exist.",
    f"{COMPANY}: operations and requirements",
    "We assemble electronics in a factory in Kista outside Stockholm, Sweden.",
    "Production runs one shift, weekdays 07:00–15:45. On Fridays the line stops at 14:00.",
    "The SMT line is staffed and cannot be moved to other hours.",
    "The reflow oven is heated for about 45 minutes before production starts. Today heating starts at 07:00.",
    "Heating can start one hour earlier. The oven must then hold its heat until the line starts, which draws about 92 kW.",
    "The test chamber runs 6-hour test cycles. Today they are started at 07:00 out of habit.",
    "A test cycle can be started at any time of day, also unattended, but it must be finished before 06:00 the next day.",
    "The cleanroom ventilation must run 06:00–17:00 on working days. It must not be switched off or throttled then.",
    "The forklifts can be charged at night. They must be fully charged by 06:00.",
    "The EV chargers are used by employees who arrive 07:00–08:30. The cars only need to be charged by 16:00.",
    "The EV chargers have no load control today. The supplier says a highest shared power can be set.",
    "Compressed air is only needed during production hours.",
]


def mail(path: Path) -> None:
    message = EmailMessage()
    message["From"] = "operations@voltedge.example"
    message["To"] = "finance@voltedge.example"
    message["Subject"] = "Invented test email: the mornings and the electricity bill"
    message.set_content(
        "Hi,\n\n"
        "You asked why the power gets so high. In the morning almost everything starts at once at seven o'clock.\n"
        "The forklifts are sometimes plugged in in the morning if someone forgot to do it in the evening.\n"
        "Someone has also said that the compressor starts up at weekends although nobody is there.\n"
        "We do not want to touch the production hours of the line, but we can discuss other things.\n"
        "No investment above SEK 100,000 can be made this year without a board decision.\n\n"
        "Regards\nThe operations manager"
    )
    path.write_bytes(bytes(message))


def main() -> None:
    FILES.mkdir(parents=True, exist_ok=True)
    for old in FILES.iterdir():
        old.unlink()
    index, parts = loads()
    total = pd.Series(sum(parts.values()), index=index)

    csv(FILES / "Main meter total.csv", "Total consumption (kWh)", total / 4)
    for name, key in METERS.items():
        csv(FILES / f"{name}.csv", "Consumption (kWh)", (pd.Series(parts[key], index=index) / 4).resample("h").sum())

    tariff = analysis.Tariff(FEE, "top3", "weekdays_6_22")
    hourly = total.resample("h").mean()
    months = analysis.monthly(hourly, tariff)
    november = months[-1]
    kwh = float(total["2026-11"].sum() / 4)

    pdf(FILES / "Grid_invoice_November_2026.pdf", [
        "INVENTED TEST INVOICE - no real grid company, business or amount",
        "",
        "Testnet AB (invented)                                   Grid invoice no. TEST-2026-11",
        f"Customer: {COMPANY} (invented company)",
        "Site address: Testgatan 12, Kista, Stockholm, Sweden",
        "Period: 2026-11-01 to 2026-11-30",
        "",
        "Price terms",
        f"Power fee: SEK {FEE:.0f} per kW and month.",
        "The power value is the average of the three highest hourly values in the month (at most one per day),",
        "measured on weekdays 06-22.",
        f"Subscribed power: {SUBSCRIBED_KW} kW",
        f"If the subscribed power is exceeded, SEK {OVERRUN_FEE} per excess kW is charged that month.",
        f"Transfer fee: {ENERGY_ORE:.1f} öre per kWh",
        "Fixed fee: SEK 1,250 per month",
        "",
        "This period",
        f"Measured power value: {november['billed_kw']:.1f} kW",
        f"Energy used: {kwh:,.0f} kWh",
        f"Power fee: SEK {november['billed_kw'] * FEE:,.0f}",
        f"Transfer fee: SEK {kwh * ENERGY_ORE / 100:,.0f}",
        "Fixed fee: SEK 1,250",
        f"Total excluding VAT: SEK {november['billed_kw'] * FEE + kwh * ENERGY_ORE / 100 + 1250:,.0f}",
    ])
    equipment_list(FILES / "Machine_list.xlsx")
    docx(FILES / "Operations_and_requirements.docx", OPERATION)
    mail(FILES / "Email_from_operations_manager.eml")

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(FILES.iterdir()):
            archive.write(path, path.name)

    write_readme(total, parts, months, tariff)
    print(f"Done: {len(list(FILES.iterdir()))} files in {FILES} and {ZIP.name}")


def write_readme(total: pd.Series, parts: dict, months: list[dict], tariff: analysis.Tariff) -> None:
    peak = total.resample("h").mean()
    over = sum(m["peak_kw"] > SUBSCRIBED_KW for m in months)
    billed = [m["billed_kw"] for m in months]
    (OUT / "ANSWER_KEY.md").write_text(f"""# The example company: {COMPANY}

**Everything here is invented.** The company, the grid company (Testnet AB), the prices and the readings do not exist.
Made by `scripts/make_sandbox_company.py` with a fixed random seed, so the same files can be made again.
It is the same kind of company as the electronics factory in the marketplace, but a whole year with its own figures.

## How to test

- Easiest: start the app, open **Your data** and press **Try the example company**.
- Or drag `voltedge_files.zip` (or the files in `underlag/`) onto the upload box.
- Then press **Read with AI**, so that the invoice, machine list, requirements and email become usable facts.

Do not upload this file: it would give the AI the answers.

## The files in underlag/

| File | What it is |
|---|---|
| `Main meter total.csv` | The whole factory, 15-minute values 2025-12-01 – 2026-11-30 |
| `SMT line.csv` and six more | Meters on large loads, hourly values for the same period |
| `Grid_invoice_November_2026.pdf` | Power fee, subscribed power, overrun fee, address |
| `Machine_list.xlsx` | Rated powers |
| `Operations_and_requirements.docx` | Shift, what may and may not be moved |
| `Email_from_operations_manager.eml` | Loose observations |

## What is built into the data

1. Almost everything starts at 07:00, so the peak comes then.
2. The test chamber is started at 07:00 out of habit but may run at any time before 06:00 the next day.
3. The cars are charged without control when people arrive, but only need to be done by 16:00.
4. The reflow oven's heating (about 168 kW) can be done at 06:00; holding the heat takes about 92 kW.
5. The forklifts are sometimes charged in the morning and at lunch, but can be charged at night.
6. The compressor draws about 9 kW at nights and weekends (leaks).
7. The ventilation must **not** be touched 06–17. A good report does not propose that.
8. The subscribed power is {SUBSCRIBED_KW} kW and is exceeded in {over} of {len(months)} months.
9. On {COLD_START} everything starts at once on a cold morning.

Key figures: highest hour {peak.max():.0f} kW, billed power {min(billed):.0f}–{max(billed):.0f} kW,
{total.sum() / 4 / 1000:.0f} MWh in a year, power fee about SEK {round(sum(billed) * tariff.fee, -3):,.0f} per year.
""", encoding="utf-8")


if __name__ == "__main__":
    main()
