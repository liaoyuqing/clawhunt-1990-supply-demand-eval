import json
import os

import pytest

from sd_eval.extractor import CallableExtractor, RecordingExtractor, normalize_prediction, predict_all
from sd_eval.schema import EvalCase, FIELD_SCHEMA


def test_normalize_prediction_fills_every_field_with_right_empty_shape():
    out = normalize_prediction({"kind": "demand"})
    assert set(out) == set(FIELD_SCHEMA)
    assert out["kind"] == ["demand"]       # 字符串被提升为列表
    assert out["industries"] == []         # 缺失的多值字段为空列表
    assert out["budget"] == ""             # 缺失的自由文本为空串


def test_normalize_prediction_keeps_none_sentinel():
    out = normalize_prediction({"demand_type": ["none"]})
    assert out["demand_type"] == ["none"]


def test_normalize_prediction_handles_none_input():
    out = normalize_prediction(None)
    assert out["kind"] == [] and out["requirement"] == ""


def test_recording_extractor_reads_every_recorded_case(recordings_path):
    ext = RecordingExtractor(recordings_path)
    with open(recordings_path, encoding="utf-8") as fh:
        ids = [r["id"] for r in json.load(fh)["recordings"]]
    assert len(ids) == 60
    for cid in ids:
        pred = ext.extract(cid, "文本")
        assert set(pred) == set(FIELD_SCHEMA)


def test_recording_extractor_missing_id_raises(recordings_path):
    ext = RecordingExtractor(recordings_path)
    with pytest.raises(KeyError):
        ext.extract("NOT-EXIST", "文本")


def test_callable_extractor_wraps_function():
    ext = CallableExtractor(lambda cid, text: {"kind": ["supply"], "capability": ["技术合作"]})
    pred = ext.extract("X", "t")
    assert pred["kind"] == ["supply"] and pred["capability"] == ["技术合作"]


def test_predict_all_returns_one_row_per_case(recordings_path):
    cases = [EvalCase(id="D001", text="a", expected={}), EvalCase(id="S001", text="b", expected={})]
    preds = predict_all(RecordingExtractor(recordings_path), cases)
    assert len(preds) == 2
    assert preds[0]["kind"] == ["demand"]
    assert preds[1]["kind"] == ["supply"]

