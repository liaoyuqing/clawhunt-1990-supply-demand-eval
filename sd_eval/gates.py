"""退出码判定与两次运行对比。"""
from __future__ import annotations

from typing import Dict, List, Mapping, Tuple

from .schema import PRIMARY_FIELDS

DEFAULT_REGRESSION_PP = 2.0  # 主轴字段准确率退步阈值：2 个百分点


def _pct(x: float) -> float:
    return round(float(x) * 100.0, 4)


def compare_runs(baseline: Mapping, current: Mapping, threshold_pp: float = DEFAULT_REGRESSION_PP) -> List[Dict[str, object]]:
    """逐主轴字段比较两次运行，返回退步明细（delta_pp 为当前减基线）。"""
    rows: List[Dict[str, object]] = []
    base_fields = baseline.get("field_accuracy", {}) or {}
    cur_fields = current.get("field_accuracy", {}) or {}
    for fld in PRIMARY_FIELDS:
        if fld not in base_fields or fld not in cur_fields:
            continue
        b = _pct(base_fields[fld])
        c = _pct(cur_fields[fld])
        delta = round(c - b, 4)
        rows.append({"field": fld, "baseline_pp": b, "current_pp": c, "delta_pp": delta,
                     "regressed": delta < -abs(threshold_pp)})
    b_primary = _pct(baseline.get("primary_accuracy", 0.0))
    c_primary = _pct(current.get("primary_accuracy", 0.0))
    rows.append({"field": "primary_accuracy", "baseline_pp": b_primary, "current_pp": c_primary,
                 "delta_pp": round(c_primary - b_primary, 4),
                 "regressed": (c_primary - b_primary) < -abs(threshold_pp)})
    return rows


def decide_exit_code(current: Mapping, baseline: Mapping = None, threshold_pp: float = DEFAULT_REGRESSION_PP) -> Tuple[int, List[str]]:
    """判定退出码：字典外率>0 或主轴退步超阈值 -> 1，否则 0。返回 (code, reasons)。"""
    reasons: List[str] = []
    if float(current.get("out_of_dictionary_rate", 0.0)) > 0.0:
        reasons.append("out_of_dictionary_rate>0")
    if baseline is not None:
        for row in compare_runs(baseline, current, threshold_pp):
            if row["regressed"]:
                reasons.append(f"regression:{row['field']}:{row['delta_pp']}pp")
    return (1 if reasons else 0), reasons

