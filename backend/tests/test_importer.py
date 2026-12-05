import hashlib
import io

import numpy as np
import pandas as pd
import pytest

from energy import analysis, config, importer

from conftest import make_csv


def rows(header: str, line, days: int = 10, step: str = "h", preamble: str = "", start: str = "2025-03-01") -> str:
    index = pd.date_range(start, periods=days * (24 if step == "h" else 96), freq=step)
    return preamble + header + "\n" + "\n".join(line(t) for t in index)


def load(text: str, mapping: dict | None = None, name: str = "f.csv") -> importer.Imported:
    return importer.load(text.encode(), name, mapping)


def roles(data) -> dict:
    return {c["name"]: c["role"] for c in data.column_info}


def levels_of(data, level: str) -> str:
    return " ".join(c["text"] for c in data.checks if c["level"] == level)


def wave(t) -> float:
    """Different from hour to hour, so that nothing looks constant."""
    return 20 + (t.hour % 12) * 3 + t.minute / 15


# --- formats ---------------------------------------------------------------------

def test_swedish_export_with_decimal_comma_and_windows_encoding():
    text = rows("Tidpunkt;Förbrukning (kWh)", lambda t: f"{t:%Y-%m-%d %H:%M};1 234,5")
    data = importer.load(text.encode("cp1252"), "export.csv")
    assert data.total_column == "Förbrukning (kWh)" and data.unit == "kWh" and data.interval_minutes == 60
    assert data.kw.iloc[0, 0] == pytest.approx(1234.5) and data.ready


def test_comma_separated_english_export_with_thousands_separators():
    text = rows("Timestamp,Energy usage (kWh)", lambda t: f'{t:%Y-%m-%d %H:%M},"1,{200 + t.hour}"')
    data = load(text)
    assert data.kw.iloc[0, 0] == 1200 and data.ready


def test_preamble_ids_and_separate_date_and_time_columns():
    preamble = "Rapport\nAnläggnings-ID;73599912\nPeriod;2025-03-01;2025-03-10\n"
    text = rows(
        "Datum;Tid;Anläggnings-ID;Förbrukning (kWh);Temperatur",
        lambda t: f"{t:%Y-%m-%d};{t:%H:%M};73599912;{t.hour + 1};4,5",
        preamble=preamble,
    )
    data = load(text)
    assert data.columns == ["Förbrukning (kWh)"]
    assert data.kw.index[1] == pd.Timestamp("2025-03-01 01:00") and data.kw.iloc[1, 0] == 2


@pytest.mark.parametrize(
    "stamp",
    [
        lambda t: f"{t:%d.%m.%Y %H:%M}",
        lambda t: f"{t:%d/%m/%Y %H:%M}",
        lambda t: f"{t:%d-%m-%y %H:%M}",
        lambda t: f"{t:%m/%d/%Y %I:%M %p}",
        lambda t: f"{t:%Y%m%d %H:%M}",
        lambda t: f"{t:%Y-%m-%d %H:%M} - {t + pd.Timedelta('1h'):%H:%M}",
        lambda t: f"{t:%Y-%m-%d %H:%M}-{t + pd.Timedelta('1h'):%H:%M}",
        lambda t: f"{t:%Y-%m-%dT%H:%M:%S}",
    ],
)
def test_common_date_formats(stamp):
    data = load(rows("Tid;kWh", lambda t: f"{stamp(t)};5", days=20))
    assert data.kw.index[0] == pd.Timestamp("2025-03-01 00:00") and data.interval_minutes == 60
    assert data.kw.index[-1] == pd.Timestamp("2025-03-20 23:00")


def test_utc_times_become_swedish_local_time():
    data = load(rows("Tid,kWh", lambda t: f"{t:%Y-%m-%dT%H:%M:%S}+00:00,5"))
    assert data.kw.index[0] == pd.Timestamp("2025-03-01 01:00")  # UTC midnight is 01:00 in winter
    assert data.mapping["label"] == "start"


def test_a_date_order_the_file_cannot_settle_is_asked_about():
    # day and month are equal in every row, so both readings give the same series
    lines = [f"{d:02d}/{d:02d}/2025 {h:02d}:00;{h + d}" for d in range(1, 9) for h in range(24)]
    text = "Tid;kWh\n" + "\n".join(lines)
    data = load(text)
    assert not data.ready and any("dag/månad" in q for q in data.questions)
    assert not load(text, {"date_order": "dmy"}).questions


def test_excel_picks_the_data_sheet_and_the_total():
    index = pd.date_range("2025-03-01", periods=240, freq="h")
    frame = pd.DataFrame({"Tidpunkt": index, "Kompressor": 10 + index.hour, "Total förbrukning": 90 + index.hour,
                          "Solproduktion": 500 + index.hour})
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer) as writer:
        pd.DataFrame({"Info": ["Rapport"]}).to_excel(writer, sheet_name="Om", index=False)
        frame.to_excel(writer, sheet_name="Värden", index=False)
    data = importer.load(buffer.getvalue(), "m.xlsx")
    assert data.mapping["sheet"] == "Värden" and data.total_column == "Total förbrukning"
    # the file names no unit, so it must be asked for
    assert data.unit is None and not data.ready and "enhet" in data.questions[0]
    assert roles(data)["Solproduktion"] == "excluded"
    chosen = importer.load(buffer.getvalue(), "m.xlsx", {"unit": "kWh", "machines": ["Kompressor"]})
    assert chosen.ready and chosen.columns == ["Total förbrukning", "Kompressor"]


# --- columns -----------------------------------------------------------------------

@pytest.mark.parametrize(
    "name,unit",
    [
        ("Elförbrukning (kWh)", "kWh"), ("Uttag kWh", "kWh"), ("Förbrukad energi, MWh", "MWh"), ("Energi (Wh)", "Wh"),
        ("Medeleffekt [kW]", "kW"), ("Effekt MW", "MW"), ("Active Power (W)", "W"), ("Consumption_MWh", "MWh"),
        ("Usage_kWh", "kWh"), ("Load kW", "kW"), ("Energy kWh/h", "kW"), ("Mätvärde (kilowattimmar)", "kWh"),
    ],
)
def test_swedish_and_english_names_and_all_units(name, unit):
    text = rows(f"Tid;Utetemperatur;{name};Pris (SEK)", lambda t: f"{t:%Y-%m-%d %H:%M};5;{wave(t):.1f};1", step="15min")
    data = load(text.replace(".0;", ";"))
    assert (data.total_column, data.unit, data.ready) == (name, unit, True)


@pytest.mark.parametrize(
    "unit,expected_kw",
    [("kWh", 100.0), ("MWh", 100_000.0), ("Wh", 0.1), ("kW", 25.0), ("MW", 25_000.0), ("W", 0.025)],
)
def test_energy_per_quarter_and_power_are_converted_differently(unit, expected_kw):
    data = load(rows("Tid;Total", lambda t: f"{t:%Y-%m-%d %H:%M};25", step="15min"), {"unit": unit})
    assert data.interval_minutes == 15 and data.kw.iloc[0, 0] == pytest.approx(expected_kw)


def test_a_missing_unit_is_never_assumed():
    text = rows("Tid;Energi", lambda t: f"{t:%Y-%m-%d %H:%M};25", step="15min")
    data = load(text)
    assert data.unit is None and not data.ready and data.columns == [] and "enhet" in data.questions[0]
    assert load(text, {"unit": "kW"}).kw.iloc[0, 0] == 25


def test_a_unit_written_above_the_table_or_under_the_header_is_used():
    line = lambda t: f"{t:%Y-%m-%d %H:%M};25"
    assert load(rows("Tid;Förbrukning", line, preamble="Enhet: kWh\n")).unit == "kWh"
    assert load(rows("Tid;Förbrukning\n;(MWh)", line)).unit == "MWh"


def test_two_possible_totals_are_asked_about_not_guessed():
    text = rows("Tid;Mätare 1 (kWh);Mätare 2 (kWh)", lambda t: f"{t:%Y-%m-%d %H:%M};{wave(t):.0f};{wave(t) * 9:.0f}")
    data = load(text)
    assert data.total_column is None and not data.ready and data.columns == []
    assert load(text, {"total_column": "Mätare 1 (kWh)"}).columns == ["Mätare 1 (kWh)", "Mätare 2 (kWh)"]


def test_the_largest_numbers_do_not_win():
    text = rows("Tid;Serienr;Värde A;Förbrukning (kWh)",
                lambda t: f"{t:%Y-%m-%d %H:%M};99887766;{wave(t) * 1000:.0f};{wave(t):.0f}")
    assert load(text).total_column == "Förbrukning (kWh)"


@pytest.mark.parametrize("name", ["Tryckluft", "Press nr 3", "Refrigeration", "Kvarn", "Eco 2 Kompressor", "Separator"])
def test_machine_names_are_not_mistaken_for_something_else(name):
    text = rows(f"Tid;Total (kWh);{name}", lambda t: f"{t:%Y-%m-%d %H:%M};{wave(t) * 3:.0f};{wave(t):.0f}")
    column = {c["name"]: c for c in load(text).column_info}[name]
    assert column["role"] == "unused" and column["selectable"]


def test_counters_are_recognised_by_their_values_whatever_they_are_called():
    start = pd.Timestamp("2025-03-01")
    text = rows(
        "Tid;Kolumn A;Kolumn B;Förbrukning (kWh)",
        lambda t: f"{t:%Y-%m-%d %H:%M};{t.hour * 3600 + t.minute * 60};{(t - start).total_seconds() / 90:.0f};{wave(t):.0f}",
        step="15min",
    )
    data = load(text)
    reasons = {c["name"]: (c["role"], c["category"], c["selectable"]) for c in data.column_info}
    assert reasons["Kolumn A"] == ("excluded", "counter", False)
    assert reasons["Kolumn B"] == ("excluded", "register", False)
    with pytest.raises(importer.DataError, match="tidräknare"):
        load(text, {"total_column": "Kolumn A"})


# --- timestamps and intervals ---------------------------------------------------

def uci_like(days: int = 10) -> str:
    """Same layout as the UCI steel file: end-of-quarter times, 00:00 dated with the day that ends."""
    lines = ["date,Usage_kWh,Lagging_Current_Reactive.Power_kVarh,Leading_Current_Reactive_Power_kVarh,CO2(tCO2),"
             "Lagging_Current_Power_Factor,Leading_Current_Power_Factor,NSM,WeekStatus,Day_of_week,Load_Type"]
    for end in pd.date_range("2018-01-01 00:15", periods=days * 96, freq="15min"):
        date = end - pd.Timedelta("1D") if end == end.normalize() else end
        nsm = end.hour * 3600 + end.minute * 60
        lines.append(f"{date:%d/%m/%Y} {end:%H:%M},{wave(end):.2f},2.95,0,0,73.21,100,{nsm},Weekday,Monday,Light_Load")
    return "\n".join(lines)


def test_a_file_laid_out_like_the_steel_dataset():
    data = load(uci_like())
    assert (data.mapping["time_column"], data.total_column, data.unit) == ("date", "Usage_kWh", "kWh")
    assert data.interval_minutes == 15 and data.mapping["label"] == "end" and data.ready and data.mapping["machines"] == []
    assert data.kw.index[0] == pd.Timestamp("2018-01-01 00:00")
    assert data.kw.index[-1] == pd.Timestamp("2018-01-10 23:45") and data.kw.index.is_monotonic_increasing
    assert not [c for c in data.checks if c["level"] in ("error", "warn")]
    excluded = {c["name"]: c["category"] for c in data.column_info if c["role"] == "excluded"}
    assert excluded == {
        "Lagging_Current_Reactive.Power_kVarh": "reactive", "Leading_Current_Reactive_Power_kVarh": "reactive",
        "CO2(tCO2)": "emissions", "Lagging_Current_Power_Factor": "power_factor",
        "Leading_Current_Power_Factor": "power_factor", "NSM": "counter",
    }


@pytest.mark.parametrize("column", ["NSM", "CO2(tCO2)", "Lagging_Current_Power_Factor", "Leading_Current_Reactive_Power_kVarh"])
def test_unrelated_columns_cannot_be_chosen_as_consumption(column):
    with pytest.raises(importer.DataError, match="kan inte användas"):
        load(uci_like(), {"total_column": column})
    with pytest.raises(importer.DataError, match="kan inte användas"):
        load(uci_like(), {"machines": [column]})


def test_the_midnight_row_does_not_hide_the_date_order():
    # only the first twelve days of a month: both readings are possible dates
    data = load(uci_like(days=12))
    assert data.mapping["date_order"] == "dmy" and not data.questions and len(data.kw) == 12 * 96


def test_the_user_can_say_what_the_time_marks():
    by_start = load(uci_like(), {"label": "start"})
    assert by_start.kw.index[0] == pd.Timestamp("2018-01-01 00:15")
    ends = rows("Sluttid;kWh", lambda t: f"{t:%Y-%m-%d %H:%M};5", start="2025-03-01 01:00")
    assert load(ends).kw.index[0] == pd.Timestamp("2025-03-01 00:00")


def test_quarters_are_aggregated_to_hours_by_their_own_period():
    data = load(rows("Tid;kWh", lambda t: f"{t:%Y-%m-%d %H:%M};{1 + t.minute // 15}", step="15min"))
    assert analysis.hourly(data).iloc[0, 0] == pytest.approx(1 + 2 + 3 + 4)  # kWh in the hour = mean kW
    stats = analysis.measurement_stats(data)
    assert stats["max_interval_kwh"] == 4 and stats["max_interval_kw"] == 16 and stats["max_hourly_kw"] == 10
    assert stats["total_kwh"] == pytest.approx(10 * 24 * 10) and stats["mean_kw"] == pytest.approx(10.0)


def test_a_file_that_changes_from_hours_to_quarters():
    hours = pd.date_range("2025-03-01", "2025-03-07 23:00", freq="h")
    quarters = pd.date_range("2025-03-08", "2025-03-14 23:45", freq="15min")
    lines = [f"{t:%Y-%m-%d %H:%M};40" for t in hours] + [f"{t:%Y-%m-%d %H:%M};10" for t in quarters]
    data = load("Tid;kWh\n" + "\n".join(lines))
    assert set(data.minutes) == {60.0, 15.0} and "blandar" in " ".join(data.notes)
    assert np.allclose(data.kw["kWh"], 40.0)  # 40 kWh an hour and 10 kWh a quarter are the same power
    assert analysis.measurement_stats(data)["total_kwh"] == pytest.approx(40 * 24 * 14)


def test_the_repeated_hour_in_autumn_is_not_a_duplicate():
    index = pd.date_range("2025-10-20", "2025-10-29 23:00", freq="h", tz="Europe/Stockholm").tz_localize(None)
    data = load("Tid;kWh\n" + "\n".join(f"{t:%Y-%m-%d %H:%M};{10 + i % 7}" for i, t in enumerate(index)))
    assert len(data.kw) == len(index) and not levels_of(data, "warn")


# --- data quality ----------------------------------------------------------------

def test_missing_values_and_gaps_are_reported():
    def line(t):
        if pd.Timestamp("2025-03-04") <= t < pd.Timestamp("2025-03-05"):
            return f"{t:%Y-%m-%d %H:%M};" + ("" if t.hour < 2 else "-")
        return f"{t:%Y-%m-%d %H:%M};{wave(t):.0f}"

    text = rows("Tid;kWh", line, days=20)
    data = load(text)
    assert "24 mätvärden saknas" in levels_of(data, "warn") and data.ready
    without = "\n".join(line for line in text.split("\n") if not line.startswith(("2025-03-06", "2025-03-07")))
    assert "Längsta luckan är 48 timmar" in levels_of(load(without), "warn")


def test_duplicates():
    base = rows("Tid;kWh", lambda t: f"{t:%Y-%m-%d %H:%M};{wave(t):.0f}", days=20)
    lines = base.split("\n")
    once = load("\n".join(lines + lines[1:4]))
    assert len(once.kw) == 480 and "3 rader var exakta dubbletter" in levels_of(once, "warn") and once.ready
    two_meters = load("\n".join(lines + [f"{line}9" for line in lines[1:]]))
    assert "flera anläggningar" in levels_of(two_meters, "error") and not two_meters.ready


def test_unrealistic_results_are_stopped_or_flagged():
    huge = load(rows("Tid;MWh", lambda t: f"{t:%Y-%m-%d %H:%M};{5000 + t.hour}"))
    assert "orimligt" in levels_of(huge, "error") and not huge.ready
    tiny = load(rows("Tid;Wh", lambda t: f"{t:%Y-%m-%d %H:%M};{100 + t.hour}"))
    assert "enheten" in levels_of(tiny, "warn")
    spike = load(rows("Tid;kWh", lambda t: f"{t:%Y-%m-%d %H:%M};{5000 if t == pd.Timestamp('2025-03-03 12:00') else wave(t):.0f}"))
    assert "extremt mycket högre" in levels_of(spike, "warn")
    negative = load(rows("Tid;kWh", lambda t: f"{t:%Y-%m-%d %H:%M};{-wave(t):.0f}"))
    assert not negative.ready


def test_a_frozen_meter_is_flagged():
    data = load(rows("Tid;kWh", lambda t: f"{t:%Y-%m-%d %H:%M};{7 if t.day in (3, 4) else wave(t):.0f}"))
    assert "Samma värde upprepas i 48 timmar" in levels_of(data, "warn")


@pytest.mark.parametrize(
    "content,name,message",
    [
        (b"", "a.csv", "tom"),
        (b"namn;varde\nx;1\ny;2", "a.csv", "datum"),
        ("Datum;kWh\n" + "\n".join(f"2025-01-{d:02d};100" for d in range(1, 31)), "a.csv", "dygns"),
        (make_csv(days=3), "a.csv", "minst 7 dagars"),
        (b"PK\x03\x04junk\x00\x00", "a.csv", "textfil"),
        (b"not excel", "a.xlsx", "Excel-filen"),
        (b"x", "a.xls", "Excel-filen"),
    ],
)
def test_unusable_files_are_explained(content, name, message):
    content = content.encode() if isinstance(content, str) else content
    with pytest.raises(importer.DataError, match=message):
        importer.load(content, name)


def test_the_sample_file_loads():
    data = importer.load((config.SAMPLE / "exempel_fabrik.csv").read_bytes(), "exempel_fabrik.csv")
    assert data.total_column == "Total förbrukning (kW)" and len(data.columns) == 7 and data.ready
    assert data.kw[data.total_column].max() == pytest.approx(543.9)


# --- the original UCI file ---------------------------------------------------------

UCI = config.ROOT / "data" / "raw" / "uci_steel" / "Steel_industry_data.csv"
UCI_SHA256 = "9b1cee6f9cb9cd9df2b95814ca90a9a2ff15b7f5f1fba0fae3c643e82072eacc"


@pytest.mark.skipif(not UCI.exists(), reason="data/raw/uci_steel/Steel_industry_data.csv is not downloaded (see README)")
def test_regression_with_the_original_steel_dataset():
    content = UCI.read_bytes()
    assert hashlib.sha256(content).hexdigest() == UCI_SHA256
    data = importer.load(content, UCI.name)

    assert (data.mapping["time_column"], data.total_column, data.unit) == ("date", "Usage_kWh", "kWh")
    assert data.mapping == {**data.mapping, "label": "end", "date_order": "dmy", "machines": []}
    assert data.ready and data.interval_minutes == 15 and len(data.kw) == 35_040
    assert [c["name"] for c in data.column_info if c["role"] == "excluded"] == [
        "Lagging_Current_Reactive.Power_kVarh", "Leading_Current_Reactive_Power_kVarh", "CO2(tCO2)",
        "Lagging_Current_Power_Factor", "Leading_Current_Power_Factor", "NSM",
    ]
    assert not [c for c in data.checks if c["level"] in ("error", "warn")]

    stats = analysis.measurement_stats(data)
    assert stats["max_interval_kwh"] == pytest.approx(157.18)
    assert stats["max_interval_kw"] == pytest.approx(628.72)
    assert stats["total_kwh"] == pytest.approx(959_636.71, abs=0.01)
    assert stats["mean_kw"] == pytest.approx(109.55, abs=0.005)
    assert (stats["start"], stats["end"]) == ("2018-01-01T00:00:00", "2018-12-31T23:45:00")

    hours = analysis.hourly(data)["Usage_kWh"]
    assert len(hours) == 8760 and hours.notna().all()
    assert hours.iloc[0] == pytest.approx(3.17 + 4.00 + 3.24 + 3.31)  # the four quarters of the first hour
    assert hours.sum() == pytest.approx(stats["total_kwh"])
    overview = analysis.overview(data, analysis.Tariff())
    assert overview["peak_kw"] == pytest.approx(stats["max_hourly_kw"]) and overview["peak_kw"] <= 628.72
    assert overview["total_kwh"] == pytest.approx(959_636.71, abs=0.01) and overview["full_months"] == 12
