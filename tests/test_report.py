from sd_eval.report import render_report


def _metrics():
    return {
        "kind_accuracy": 1.0,
        "field_accuracy": {"demand_type": 0.9, "capability": 0.8},
        "primary_accuracy": 0.85,
        "out_of_dictionary_rate": 0.0,
        "evidence_compliance": 1.0,
        "empty_field_accuracy": 0.95,
        "multi_prf": {f: {"precision": 0.9, "recall": 0.8, "f1": 0.85, "tp": 4, "fp": 1, "fn": 2}
                       for f in ("industries", "markets", "coop_modes")},
        "count": 60,
    }


def _coverage():
    return {"total": 60, "kind_counts": {"demand": 30, "supply": 30},
            "demand_type_coverage": {"场地租赁": 3}, "demand_type_coverage_count": 12,
            "unknown_demand_types": []}


def test_report_contains_every_metric_row():
    md = render_report(_metrics(), _coverage())
    for token in ("kind 准确率", "demand_type 准确率", "capability 准确率",
                  "主轴综合准确率", "字典外编码输出率", "evidence 原文子串合规率",
                  "应为空字段正确率", "需求类型覆盖数"):
        assert token in md


def test_report_passes_with_exit_zero_wording():
    md = render_report(_metrics(), _coverage())
    assert "**通过**" in md and "退出码 0" in md


def test_report_fails_with_reasons():
    md = render_report(_metrics(), _coverage(), exit_reasons=["out_of_dictionary_rate>0"])
    assert "**通过**" not in md
    assert "out_of_dictionary_rate>0" in md


def test_report_with_baseline_renders_delta_table():
    base = _metrics()
    base["field_accuracy"] = {"demand_type": 0.95, "capability": 0.85}
    base["primary_accuracy"] = 0.90
    md = render_report(_metrics(), _coverage(), baseline=base)
    assert "与基线对比" in md
    assert "-5.00" in md      # demand_type 0.90 - 0.95
    assert "退步" in md


def test_report_renders_multi_value_prf_rows():
    md = render_report(_metrics(), _coverage())
    for fld in ("industries", "markets", "coop_modes"):
        assert f"| {fld} |" in md


def test_report_states_fictional_data_and_launch_threshold():
    md = render_report(_metrics(), _coverage())
    assert "虚构" in md
    assert "85%" in md

