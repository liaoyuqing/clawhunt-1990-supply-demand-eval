import json
import os

import pytest

from sd_eval.dataset import coverage_summary, demand_type_coverage, load_cases
from sd_eval.schema import DEMAND_TYPES, EvalCase


def test_dataset_has_at_least_fifty_cases(dataset_path):
    cases = load_cases(dataset_path)
    assert len(cases) >= 50


def test_dataset_demand_and_supply_are_balanced(dataset_path):
    cov = coverage_summary(load_cases(dataset_path))
    demand = cov["kind_counts"].get("demand", 0)
    supply = cov["kind_counts"].get("supply", 0)
    assert demand == supply == 30


def test_dataset_demand_type_coverage_at_least_eight(dataset_path):
    cov = coverage_summary(load_cases(dataset_path))
    assert cov["demand_type_coverage_count"] >= 8


def test_dataset_demand_types_all_inside_dictionary(dataset_path):
    cov = coverage_summary(load_cases(dataset_path))
    assert cov["unknown_demand_types"] == []
    assert set(cov["demand_type_coverage"]).issubset(set(DEMAND_TYPES))


def test_dataset_ids_unique(dataset_path):
    cases = load_cases(dataset_path)
    assert len({c.id for c in cases}) == len(cases)


def test_dataset_every_case_declares_expected_and_evidence(dataset_path):
    for case in load_cases(dataset_path):
        assert case.expected.get("kind"), case.id
        assert case.expected.get("evidence"), case.id
        assert isinstance(case.should_be_empty, tuple)


def test_dataset_includes_colloquial_and_offdictionary_samples(dataset_path):
    cases = load_cases(dataset_path)
    noted = [c for c in cases if c.notes]
    assert len(noted) >= 5
    keywords = "".join(c.text for c in noted)
    assert "短剧" in keywords


def test_coverage_counts_each_demand_type(dataset_path):
    cases = load_cases(dataset_path)
    cov = demand_type_coverage(cases)
    assert sum(cov.values()) == 30   # 需求侧 30 条，每条一个需求类型


def test_load_cases_rejects_duplicate_id(tmp_path):
    p = tmp_path / "bad.jsonl"
    row = {"id": "X1", "text": "t", "expected": {"kind": ["demand"]}, "should_be_empty": []}
    p.write_text(json.dumps(row, ensure_ascii=False) + "\n" + json.dumps(row, ensure_ascii=False) + "\n",
                 encoding="utf-8")
    with pytest.raises(ValueError, match="重复"):
        load_cases(str(p))


def test_load_cases_rejects_bad_json(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text("{not json}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="不是合法 JSON"):
        load_cases(str(p))


def test_load_cases_skips_blank_and_comment_lines(tmp_path):
    p = tmp_path / "ok.jsonl"
    row = {"id": "X1", "text": "t", "expected": {"kind": ["supply"]}, "should_be_empty": []}
    p.write_text("# 注释\n\n" + json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    assert len(load_cases(str(p))) == 1

