import pandas as pd
import pytest

from energy import analysis, importer

from conftest import make_csv

MOVE_OVEN = {"type": "shift", "column": "Ugn (kW)", "kw": None, "days": "weekdays", "block": [7, 9], "move": [18, 22]}


@pytest.fixture
def data():
    return importer.load(make_csv(), "t.csv")


def test_monthly_peaks_and_fee(data):
    result = analysis.overview(data, analysis.Tariff(fee=100))
    assert result["peak_kw"] == 200 and [m["billed_kw"] for m in result["months"]] == [200, 200]
    assert result["months"][0]["fee_sek"] == 20_000 and result["annual_fee_sek"] == 240_000
    assert result["top_hours"][0]["machines"] == {"Ugn (kW)": 100.0}
    assert result["top_hours"][0]["unmetered_kw"] == 100.0


def test_three_highest_days_and_daytime_window():
    series = pd.Series(10.0, index=pd.date_range("2025-01-01", "2025-01-31 23:00", freq="h"))
    series["2025-01-07 12:00"], series["2025-01-08 12:00"], series["2025-01-09 02:00"] = 100.0, 70.0, 40.0
    series["2025-01-07 13:00"] = 90.0  # same day as the highest: not counted twice
    assert analysis.monthly(series, analysis.Tariff(basis="top3"))[0]["billed_kw"] == pytest.approx(70.0)
    assert analysis.monthly(series, analysis.Tariff())[0]["billed_kw"] == 100
    series["2025-01-11 12:00"] = 500.0  # a Saturday
    assert analysis.monthly(series, analysis.Tariff(window="weekdays_6_22"))[0]["billed_kw"] == 100


def test_invalid_tariffs_are_refused():
    for bad in ({"fee": -1}, {"basis": "other"}, {"window": "never"}):
        with pytest.raises(ValueError):
            analysis.Tariff(**bad)


def test_moving_a_load_lowers_the_peak_and_keeps_the_energy(data):
    tariff = analysis.Tariff(fee=100)
    result = analysis.evaluate(data, tariff, [MOVE_OVEN])
    # without the oven in the morning, 200 kW becomes 100; the moved energy adds 50 kW to 100 or 50 in the evening
    assert result["avg_peak_cut_kw"] == pytest.approx(100.0)
    assert result["annual_saving_sek"] == pytest.approx(100 * 100 * 12)
    frame = analysis.hourly(data)
    total, energy = analysis.apply(frame, data.total_column, [MOVE_OVEN])
    assert total.sum() == pytest.approx(frame[data.total_column].sum()) and energy["moved"] > 0 and energy["removed"] == 0
    assert result["fit_share"] == pytest.approx(1.0)


def test_a_bad_move_creates_a_new_peak_and_is_shown_as_a_loss(data):
    into_the_peak = {**MOVE_OVEN, "column": None, "kw": 100, "block": [18, 22], "move": [7, 8]}
    assert analysis.evaluate(data, analysis.Tariff(), [into_the_peak])["annual_saving_sek"] < 0


def test_the_same_load_is_never_counted_twice(data):
    tariff = analysis.Tariff()
    once = analysis.evaluate(data, tariff, [MOVE_OVEN])["annual_saving_sek"]
    twice = analysis.evaluate(data, tariff, [MOVE_OVEN, MOVE_OVEN])["annual_saving_sek"]
    assert twice == pytest.approx(once)


def test_reduction_removes_energy_and_advice_changes_nothing(data):
    reduce = {"type": "reduce", "column": None, "kw": 30, "days": "all", "block": [0, 24], "move": None}
    result = analysis.evaluate(data, analysis.Tariff(), [reduce])
    assert result["avg_peak_cut_kw"] == pytest.approx(30) and result["kwh_removed_per_year"] > 0
    assert analysis.evaluate(data, analysis.Tariff(), [{"type": "advice"}])["annual_saving_sek"] == 0


def test_a_window_may_pass_midnight(data):
    night = {**MOVE_OVEN, "move": [22, 5]}
    frame = analysis.hourly(data)
    total, _ = analysis.apply(frame, data.total_column, [night])
    changed = total[total > frame[data.total_column] + 0.01]
    assert set(changed.index.hour) == {22, 23, 0, 1, 2, 3, 4}


def test_a_machine_is_never_squeezed_above_its_own_maximum(data):
    one_hour = {**MOVE_OVEN, "move": [18, 19]}  # two hours of oven, one hour to put it in
    result = analysis.evaluate(data, analysis.Tariff(), [one_hour])
    assert result["fit_share"] == pytest.approx(0.5) and result["avg_peak_cut_kw"] == pytest.approx(50)
    frame = analysis.hourly(data)
    total, energy = analysis.apply(frame, data.total_column, [one_hour])
    assert (total - frame[data.total_column]).max() == pytest.approx(100)
    assert total.sum() == pytest.approx(frame[data.total_column].sum())


def test_only_measures_that_help_together_are_preselected(data):
    good = {**MOVE_OVEN, "id": "good"}
    harmful = {**MOVE_OVEN, "id": "harmful", "column": None, "kw": 100, "block": [18, 22], "move": [7, 8]}
    advice = {"id": "advice", "type": "advice"}
    assert analysis.best_combination(data, analysis.Tariff(), [harmful, advice, good, {**good, "id": "again"}]) == ["good"]


def test_levels_describe_what_a_cut_takes(data):
    result = analysis.levels(analysis.hourly(data)[data.total_column], analysis.Tariff(fee=100))
    ten = next(level for level in result if level["cut_pct"] == 10)
    assert ten["kw_cut"] == pytest.approx(20) and ten["annual_saving_sek"] == pytest.approx(20 * 100 * 12)
    assert ten["longest_run_h"] == 2 and ten["hours_per_month"] > 0
