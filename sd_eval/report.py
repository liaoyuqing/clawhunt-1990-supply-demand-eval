"""Markdown 报告渲染。"""
from __future__ import annotations

from typing import Dict, List, Mapping, Optional

from .gates import compare_runs
from .schema import MULTI_FIELDS, PRIMARY_FIELDS


def _pct(x) -> str:
    return f"{float(x) * 100:.2f}%"


def render_report(metrics: Mapping, coverage: Mapping, baseline: Optional[Mapping] = None,
                  sources: Optional[Mapping] = None, exit_reasons: Optional[List[str]] = None) -> str:
    """把指标、覆盖与（可选）对比渲染成 Markdown。"""
    lines: List[str] = []
    lines.append("# sd-eval 供需抽取评测报告")
    lines.append("")
    lines.append("> 全部数据为虚构测试数据，不包含任何真实企业或个人信息。")
    lines.append("")
    if sources:
        lines.append("## 运行来源")
        lines.append("")
        for k, v in sources.items():
            lines.append(f"- {k}: `{v}`")
        lines.append("")
    lines.append("## 评测集覆盖")
    lines.append("")
    lines.append(f"- 样本总数: **{coverage.get('total', 0)}**")
    kc = coverage.get("kind_counts", {})
    lines.append(f"- 需求(demand)/供给(supply): {kc.get('demand', 0)} / {kc.get('supply', 0)}")
    lines.append(f"- 需求类型覆盖数: **{coverage.get('demand_type_coverage_count', 0)}**")
    lines.append("")
    lines.append("| 需求类型 | 条数 |")
    lines.append("| --- | ---: |")
    for name, cnt in (coverage.get("demand_type_coverage", {}) or {}).items():
        lines.append(f"| {name} | {cnt} |")
    lines.append("")
    lines.append("## 核心指标")
    lines.append("")
    lines.append("| 指标 | 数值 |")
    lines.append("| --- | ---: |")
    lines.append(f"| kind 准确率 | {_pct(metrics.get('kind_accuracy', 0))} |")
    fa = metrics.get("field_accuracy", {})
    for fld in ("demand_type", "capability"):
        lines.append(f"| {fld} 准确率 | {_pct(fa.get(fld, 0))} |")
    lines.append(f"| 主轴综合准确率 | {_pct(metrics.get('primary_accuracy', 0))} |")
    lines.append(f"| 字典外编码输出率 | {_pct(metrics.get('out_of_dictionary_rate', 0))} |")
    lines.append(f"| evidence 原文子串合规率 | {_pct(metrics.get('evidence_compliance', 0))} |")
    lines.append(f"| 应为空字段正确率 | {_pct(metrics.get('empty_field_accuracy', 0))} |")
    lines.append("")
    lines.append("## 多值字段 精确率/召回率/F1（微平均）")
    lines.append("")
    lines.append("| 字段 | Precision | Recall | F1 | TP | FP | FN |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    prf = metrics.get("multi_prf", {})
    for fld in MULTI_FIELDS:
        m = prf.get(fld, {})
        f1 = _pct(m.get("f1", 0))
        lines.append(f"| {fld} | {_pct(m.get('precision', 0))} | {_pct(m.get('recall', 0))} | {f1} | {m.get('tp', 0)} | {m.get('fp', 0)} | {m.get('fn', 0)} |")
    lines.append("")
    if baseline is not None:
        lines.append("## 与基线对比（主轴字段，单位百分点）")
        lines.append("")
        lines.append("| 字段 | 基线 | 本次 | Δ(pp) | 退步 |")
        lines.append("| --- | ---: | ---: | ---: | :---: |")
        for row in compare_runs(baseline, metrics):
            flag = "是" if row["regressed"] else "否"
            delta = f"{row['delta_pp']:+.2f}"
            lines.append(f"| {row['field']} | {row['baseline_pp']:.2f} | {row['current_pp']:.2f} | {delta} | {flag} |")
        lines.append("")
    lines.append("## 上线门槛")
    lines.append("")
    lines.append("- 主轴字段（需求类型 + 能力）准确率 ≥ 85%（以人工标注为准）。")
    lines.append("- 字典外编码输出率目标为 0；>0 时评测脚本退出码非 0。")
    lines.append("- 主轴字段准确率较基线退步超过 2 个百分点时退出码非 0。")
    lines.append("")
    lines.append("## 结论")
    lines.append("")
    if exit_reasons:
        lines.append("**不通过**，退出码 1。原因：" + "；".join(exit_reasons))
    else:
        lines.append("**通过**，退出码 0。")
    lines.append("")
    return "\n".join(lines)

