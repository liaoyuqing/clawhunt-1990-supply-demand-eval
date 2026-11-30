"""评测集加载与统计。"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Dict, List

from .schema import DEMAND_TYPES, EvalCase


def load_cases(path: str) -> List[EvalCase]:
    """逐行读取 JSONL 评测集，返回 EvalCase 列表。"""
    cases: List[EvalCase] = []
    seen = set()
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"评测集第 {lineno} 行不是合法 JSON: {exc}") from exc
            cid = obj.get("id")
            if not cid:
                raise ValueError(f"评测集第 {lineno} 行缺少 id")
            if cid in seen:
                raise ValueError(f"评测集 id 重复: {cid}")
            seen.add(cid)
            cases.append(
                EvalCase(
                    id=str(cid),
                    text=obj.get("text", ""),
                    expected=obj.get("expected", {}) or {},
                    should_be_empty=tuple(obj.get("should_be_empty", []) or []),
                    notes=obj.get("notes", ""),
                )
            )
    return cases


def demand_type_coverage(cases: List[EvalCase]) -> Dict[str, int]:
    """统计评测集中出现的需求类型覆盖计数（基于标注 demand_type）。"""
    counter: Counter = Counter()
    for case in cases:
        value = case.expected.get("demand_type")
        if value is None:
            continue
        items = [value] if isinstance(value, str) else list(value)
        for item in items:
            token = str(item).strip()
            if token:
                counter[token] += 1
    return dict(sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])))


def coverage_summary(cases: List[EvalCase]) -> Dict[str, object]:
    """输出总量、需求/供给条数、需求类型覆盖数与未知类型明细。"""
    kinds = Counter()
    for case in cases:
        kind = case.expected.get("kind")
        if isinstance(kind, list):
            kind = kind[0] if kind else ""
        kinds[str(kind)] += 1
    coverage = demand_type_coverage(cases)
    unknown = sorted(set(coverage) - set(DEMAND_TYPES))
    return {
        "total": len(cases),
        "kind_counts": dict(kinds),
        "demand_type_coverage": coverage,
        "demand_type_coverage_count": len(coverage),
        "unknown_demand_types": unknown,
    }

