"""抽取服务访问层。

真实服务由其他工单提供（依赖清单标注「无」，本单用接口桩先行的约定）。
评测脚本只依赖一个最小协议 Extractor.extract，因此单元测试与示例报告都能
用录制响应完全离线复跑，不访问外网、不依赖数据库读写。
"""
from __future__ import annotations

import json
from typing import Callable, Dict, List, Mapping, Protocol

from .schema import FIELD_SCHEMA, MULTI_FIELDS


class Extractor(Protocol):
    def extract(self, case_id: str, text: str) -> Mapping:
        ...


def normalize_prediction(pred: Mapping) -> Dict[str, object]:
    """把服务输出补成完整字段模式；缺失字段按类型给空值，不臆造内容。"""
    out: Dict[str, object] = {}
    for fld, shape in FIELD_SCHEMA.items():
        value = pred.get(fld) if isinstance(pred, Mapping) else None
        if shape in ("list", "multi", "evidence"):
            if value is None:
                value = []
            elif isinstance(value, str):
                value = [value]
            else:
                value = list(value)
        else:
            if value is None:
                value = ""
            elif not isinstance(value, str):
                value = str(value)
        out[fld] = value
    return out


class RecordingExtractor:
    """用录制响应复跑的抽取器：case_id -> 录制里的 prediction。"""

    def __init__(self, recordings_path: str):
        with open(recordings_path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        self._by_id: Dict[str, Mapping] = {}
        for item in raw.get("recordings", []):
            cid = str(item.get("id"))
            self._by_id[cid] = item.get("response", {}) or {}

    def extract(self, case_id: str, text: str) -> Mapping:
        if case_id not in self._by_id:
            raise KeyError(f"录制响应缺少样本 {case_id}")
        return normalize_prediction(self._by_id[case_id])


class CallableExtractor:
    """测试与联调用：包装一个 (case_id, text) -> prediction 的函数。"""

    def __init__(self, fn: Callable[[str, str], Mapping]):
        self._fn = fn

    def extract(self, case_id: str, text: str) -> Mapping:
        return normalize_prediction(self._fn(case_id, text))


def predict_all(extractor: Extractor, cases) -> List[Dict[str, object]]:
    """对全部样本调用抽取服务，返回规范化后的预测列表。"""
    return [dict(extractor.extract(c.id, c.text)) for c in cases]

