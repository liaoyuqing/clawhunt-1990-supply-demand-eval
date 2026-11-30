"""评测指标函数。每个函数只依赖「标注」与「抽取结果」，便于单元测试。"""
from __future__ import annotations

from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

from .schema import (
    FIELD_DICT,
    MULTI_FIELDS,
    NONE_SENTINEL,
    PRIMARY_FIELDS,
    canonical_multi,
    field_dictionary,
)
from .text import evidence_list_ok


def _as_list(value) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def kind_accuracy(labels: Sequence[Mapping], preds: Sequence[Mapping]) -> float:
    """kind 准确率：预测 kind 列表的 top1 与标注 kind[0] 相等。"""
    n = 0
    hit = 0
    for lab, pr in zip(labels, preds):
        gold = _as_list(lab.get("kind"))
        pred = _as_list(pr.get("kind"))
        if not gold:
            continue
        n += 1
        if pred and pred[0] == gold[0]:
            hit += 1
    return hit / n if n else 1.0


def field_accuracy(labels: Sequence[Mapping], preds: Sequence[Mapping], field: str) -> float:
    """单/多值受控字段的逐条精确集合匹配置信（准确率）。"""
    n = 0
    hit = 0
    for lab, pr in zip(labels, preds):
        n += 1
        g = canonical_multi(lab.get(field))
        p = canonical_multi(pr.get(field))
        if g == p:
            hit += 1
    return hit / n if n else 1.0


def _micro_counts(labels: Sequence[Mapping], preds: Sequence[Mapping], field: str) -> Tuple[int, int, int]:
    tp = fp = fn = 0
    for lab, pr in zip(labels, preds):
        g = canonical_multi(lab.get(field))
        p = canonical_multi(pr.get(field))
        tp += len(p & g)
        fp += len(p - g)
        fn += len(g - p)
    return tp, fp, fn


def prf_micro(labels: Sequence[Mapping], preds: Sequence[Mapping], field: str) -> Dict[str, float]:
    """多值字段微平均精确率 / 召回率 / F1（空集正确处理）。"""
    tp, fp, fn = _micro_counts(labels, preds, field)
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def out_of_dictionary_rate(labels: Sequence[Mapping], preds: Sequence[Mapping]) -> float:
    """字典外编码输出率 = 字典外编码个数 / 全部受控字段输出编码个数。

    - 只统计受控字段（demand_type/capability/industries/markets/coop_modes）。
    - 大小写折叠后的 "none" 哨兵视为合法空值，不计入「字典外」。
    - 分母为 0（完全没有受控编码输出）时返回 0.0。
    """
    total = 0
    bad = 0
    for pr in preds:
        for fld, dict_name in FIELD_DICT.items():
            dictionary = set(field_dictionary(fld) or ())
            for raw in _as_list(pr.get(fld)):
                token = str(raw).strip()
                if not token:
                    continue
                if token.casefold() == NONE_SENTINEL:
                    continue
                total += 1
                if token not in dictionary:
                    bad += 1
    return bad / total if total else 0.0


def out_of_dictionary_details(labels: Sequence[Mapping], preds: Sequence[Mapping]) -> Dict[str, object]:
    """返回字典外编码的明细，供报告与断言使用。"""
    offenders: List[Tuple[int, str, str]] = []
    total = 0
    bad = 0
    for idx, pr in enumerate(preds):
        for fld in FIELD_DICT:
            dictionary = set(field_dictionary(fld) or ())
            for raw in _as_list(pr.get(fld)):
                token = str(raw).strip()
                if not token or token.casefold() == NONE_SENTINEL:
                    continue
                total += 1
                if token not in dictionary:
                    bad += 1
                    offenders.append((idx, fld, token))
    rate = bad / total if total else 0.0
    return {"rate": rate, "total": total, "bad": bad, "offenders": offenders}


def evidence_compliance(labels: Sequence[Mapping], preds: Sequence[Mapping], texts: Sequence[str]) -> float:
    """evidence 原文子串合规率：每条样本 evidence 全部片段均为原文子串才算合规。"""
    n = 0
    ok = 0
    for pr, text in zip(preds, texts):
        n += 1
        snippets = _as_list(pr.get("evidence"))
        if evidence_list_ok(snippets, text):
            ok += 1
    return ok / n if n else 1.0


def empty_field_accuracy(labels: Sequence[Mapping], preds: Sequence[Mapping], cases) -> float:
    """应为空字段的正确率。

    cases 提供每条样本的 should_be_empty 字段名集合；只在这些字段上统计。
    字段正确为空（空列表 / 空串 / 空集）即算正确。
    """
    total = 0
    ok = 0
    for pr, case in zip(preds, cases):
        for fld in case.should_be_empty:
            total += 1
            value = pr.get(fld)
            if fld in MULTI_FIELDS:
                empty = len(canonical_multi(value)) == 0
            elif isinstance(value, (list, tuple, set)):
                empty = len([v for v in value if str(v).strip()]) == 0
            else:
                empty = not (value is not None and str(value).strip())
            if empty:
                ok += 1
    return ok / total if total else 1.0


def primary_accuracy(labels: Sequence[Mapping], preds: Sequence[Mapping]) -> float:
    """主轴综合准确率 = 主轴字段（需求类型 + 能力）逐条精确集合匹配的均值。"""
    vals = [field_accuracy(labels, preds, f) for f in PRIMARY_FIELDS]
    return sum(vals) / len(vals) if vals else 1.0


def compute_metrics(labels: Sequence[Mapping], preds: Sequence[Mapping], cases, texts: Sequence[str]) -> Dict[str, object]:
    """汇总一次评测的全部指标。"""
    multi_prf = {f: prf_micro(labels, preds, f) for f in MULTI_FIELDS}
    return {
        "kind_accuracy": kind_accuracy(labels, preds),
        "field_accuracy": {f: field_accuracy(labels, preds, f) for f in ("demand_type", "capability")},
        "multi_prf": multi_prf,
        "out_of_dictionary_rate": out_of_dictionary_rate(labels, preds),
        "evidence_compliance": evidence_compliance(labels, preds, texts),
        "empty_field_accuracy": empty_field_accuracy(labels, preds, cases),
        "primary_accuracy": primary_accuracy(labels, preds),
        "count": len(list(preds)),
    }

