import pytest

from sd_eval.gates import compare_runs, decide_exit_code


def _m(primary, demand=None, capability=None, ood=0.0):
    return {
        "primary_accuracy": primary,
        "field_accuracy": {"demand_type": demand if demand is not None else primary,
                           "capability": capability if capability is not None else primary},
        "out_of_dictionary_rate": ood,
    }


def test_exit_zero_when_ood_zero_and_no_baseline():
    code, reasons = decide_exit_code(_m(0.9))
    assert code == 0 and reasons == []


def test_exit_one_when_ood_positive():
    code, reasons = decide_exit_code(_m(0.99, ood=0.01))
    assert code == 1
    assert "out_of_dictionary_rate>0" in reasons


def test_exit_one_when_primary_drops_more_than_two_pp():
    base = _m(0.90)
    cur = _m(0.87)   # -3pp
    code, reasons = decide_exit_code(cur, base)
    assert code == 1
    assert any(r.startswith("regression:primary_accuracy") for r in reasons)


def test_exit_zero_when_primary_drops_exactly_two_pp():
    base = _m(0.90)
    cur = _m(0.88)   # 恰好 -2pp，不算「超过」
    code, reasons = decide_exit_code(cur, base)
    assert code == 0 and reasons == []


def test_exit_one_when_single_field_drops_more_than_two_pp():
    base = _m(0.90, demand=0.95, capability=0.85)
    cur = _m(0.90, demand=0.90, capability=0.90)  # demand_type -5pp
    code, reasons = decide_exit_code(cur, base)
    assert code == 1
    assert any("demand_type" in r for r in reasons)


def test_exit_zero_when_metrics_improve():
    code, reasons = decide_exit_code(_m(0.95), _m(0.88))
    assert code == 0 and reasons == []


def test_compare_runs_rows_cover_primary_fields_and_aggregate():
    rows = compare_runs(_m(0.80), _m(0.82))
    assert [r["field"] for r in rows] == ["demand_type", "capability", "primary_accuracy"]
    assert all(r["delta_pp"] == pytest.approx(2.0) for r in rows)
    assert all(r["regressed"] is False for r in rows)


def test_compare_runs_marks_regression_flag():
    rows = compare_runs(_m(0.90, demand=0.95), _m(0.90, demand=0.92))
    by_field = {r["field"]: r for r in rows}
    assert by_field["demand_type"]["delta_pp"] == pytest.approx(-3.0)
    assert by_field["demand_type"]["regressed"] is True
    assert by_field["capability"]["regressed"] is False


def test_threshold_is_configurable():
    base = _m(0.90)
    cur = _m(0.885)   # -1.5pp
    assert decide_exit_code(cur, base, threshold_pp=2.0)[0] == 0
    assert decide_exit_code(cur, base, threshold_pp=1.0)[0] == 1


def test_ood_positive_beats_even_if_accuracy_improves():
    code, reasons = decide_exit_code(_m(0.99, ood=0.0001), _m(0.50))
    assert code == 1
    assert reasons == ["out_of_dictionary_rate>0"]

