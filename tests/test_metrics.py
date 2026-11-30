import pytest

from sd_eval.metrics import (
    compute_metrics, empty_field_accuracy, evidence_compliance, field_accuracy,
    kind_accuracy, out_of_dictionary_details, out_of_dictionary_rate,
    prf_micro, primary_accuracy,
)
from sd_eval.schema import EvalCase


def _cases(should_empty_list):
    return [EvalCase(id=f"c{i}", text="t", expected={}, should_be_empty=tuple(s))
            for i, s in enumerate(should_empty_list)]


# ---- kind_accuracy ----
def test_kind_accuracy_all_right():
    labels = [{"kind": ["demand"]}, {"kind": ["supply"]}]
    preds = [{"kind": ["demand"]}, {"kind": ["supply", "demand"]}]
    assert kind_accuracy(labels, preds) == 1.0


def test_kind_accuracy_half_right():
    labels = [{"kind": ["demand"]}, {"kind": ["supply"]}]
    preds = [{"kind": ["demand"]}, {"kind": ["demand"]}]
    assert kind_accuracy(labels, preds) == 0.5


def test_kind_accuracy_empty_prediction_counts_as_miss():
    labels = [{"kind": ["demand"]}]
    preds = [{"kind": []}]
    assert kind_accuracy(labels, preds) == 0.0


def test_kind_accuracy_skips_cases_without_gold_kind():
    labels = [{"kind": []}, {"kind": ["demand"]}]
    preds = [{"kind": ["supply"]}, {"kind": ["demand"]}]
    assert kind_accuracy(labels, preds) == 1.0


# ---- field_accuracy ----
def test_field_accuracy_exact_set_match():
    labels = [{"demand_type": ["场地租赁"]}, {"demand_type": ["政策申报", "技术合作"]}]
    preds = [{"demand_type": ["场地租赁"]}, {"demand_type": ["技术合作", "政策申报"]}]
    assert field_accuracy(labels, preds, "demand_type") == 1.0


def test_field_accuracy_order_and_duplicate_insensitive():
    labels = [{"demand_type": ["政策申报", "技术合作"]}]
    preds = [{"demand_type": ["技术合作", "政策申报", "政策申报"]}]
    assert field_accuracy(labels, preds, "demand_type") == 1.0


def test_field_accuracy_miss_on_extra_value():
    labels = [{"demand_type": ["场地租赁"]}]
    preds = [{"demand_type": ["场地租赁", "政策申报"]}]
    assert field_accuracy(labels, preds, "demand_type") == 0.0


def test_field_accuracy_empty_sets_are_equal():
    labels = [{"demand_type": []}]
    preds = [{"demand_type": []}]
    assert field_accuracy(labels, preds, "demand_type") == 1.0


def test_field_accuracy_none_sentinel_equals_empty():
    labels = [{"markets": []}]
    preds = [{"markets": ["none"]}]
    assert field_accuracy(labels, preds, "markets") == 1.0


# ---- prf_micro ----
def test_prf_micro_perfect():
    labels = [{"industries": ["人工智能", "生物医药"]}]
    preds = [{"industries": ["生物医药", "人工智能"]}]
    m = prf_micro(labels, preds, "industries")
    assert (m["precision"], m["recall"], m["f1"]) == (1.0, 1.0, 1.0)


def test_prf_micro_extra_value_lowers_precision_only():
    labels = [{"industries": ["人工智能"]}]
    preds = [{"industries": ["人工智能", "新能源"]}]
    m = prf_micro(labels, preds, "industries")
    assert m["tp"] == 1 and m["fp"] == 1 and m["fn"] == 0
    assert m["precision"] == pytest.approx(0.5)
    assert m["recall"] == 1.0
    assert m["f1"] == pytest.approx(2 * 0.5 * 1.0 / 1.5)


def test_prf_micro_missing_value_lowers_recall_only():
    labels = [{"industries": ["人工智能", "新能源"]}]
    preds = [{"industries": ["人工智能"]}]
    m = prf_micro(labels, preds, "industries")
    assert m["precision"] == 1.0
    assert m["recall"] == pytest.approx(0.5)


def test_prf_micro_both_empty_is_perfect():
    m = prf_micro([{"markets": []}], [{"markets": ["none"]}], "markets")
    assert m["precision"] == 1.0 and m["recall"] == 1.0


# ---- out_of_dictionary_rate ----
def test_ood_rate_zero_when_all_in_dictionary():
    preds = [{"demand_type": ["场地租赁"], "industries": ["人工智能"], "markets": ["华东"]}]
    assert out_of_dictionary_rate([{}], preds) == 0.0


def test_ood_rate_nonzero_for_new_wording():
    preds = [{"demand_type": ["场地租赁", "海外建厂"], "industries": ["人工智能"]}]
    rate = out_of_dictionary_rate([{}], preds)
    assert rate == pytest.approx(1 / 3)


def test_ood_rate_ignores_none_sentinel_case_insensitively():
    preds = [{"demand_type": ["场地租赁"], "markets": ["None"]}]
    assert out_of_dictionary_rate([{}], preds) == 0.0


def test_ood_rate_zero_denominator_returns_zero():
    assert out_of_dictionary_rate([{}], [{"demand_type": []}]) == 0.0


def test_ood_details_lists_offenders_with_field():
    preds = [{"demand_type": ["场地租赁"]}, {"demand_type": ["场地租赁"], "capability": ["农业服务"]}]
    det = out_of_dictionary_details([{}, {}], preds)
    # 分母 = 3 个受控编码（demand_type 两次 + capability 一次），字典外 1 个
    assert det["bad"] == 1 and det["total"] == 3
    assert det["offenders"][0][0] == 1
    assert det["offenders"][0][1] == "capability"
    assert det["offenders"][0][2] == "农业服务"


# ---- evidence_compliance ----
def test_evidence_compliance_all_substrings():
    texts = ["我们想租一个厂房，最好带卸货平台。"]
    preds = [{"evidence": ["租一个厂房"]}]
    assert evidence_compliance([{}], preds, texts) == 1.0


def test_evidence_compliance_paraphrase_fails():
    texts = ["我们想租一个厂房，最好带卸货平台。"]
    preds = [{"evidence": ["需要厂房"]}]
    assert evidence_compliance([{}], preds, texts) == 0.0


def test_evidence_compliance_empty_list_fails():
    assert evidence_compliance([{}], [{"evidence": []}], ["任意原文"]) == 0.0


def test_evidence_compliance_leading_trailing_space_passes_after_normalization():
    texts = ["找一家能长期供货的特种钢材供应商。"]
    preds = [{"evidence": ["  长期供货的特种钢材  "]}]
    assert evidence_compliance([{}], preds, texts) == 1.0


def test_evidence_compliance_inner_space_still_fails():
    # 归一化只压缩空白、不删除空白；插入的空格仍算改写，必须判不合规
    texts = ["找一家能长期供货的特种钢材供应商。"]
    preds = [{"evidence": ["长期供货的 特种钢材"]}]
    assert evidence_compliance([{}], preds, texts) == 0.0


# ---- empty_field_accuracy ----
def test_empty_field_accuracy_all_correct():
    cases = _cases([("budget",), ("contact",)])
    preds = [{"budget": "", "contact": []}, {"budget": None, "contact": "  "}]
    assert empty_field_accuracy([{}, {}], preds, cases) == 1.0


def test_empty_field_accuracy_partial():
    cases = _cases([("budget",), ("budget",)])
    preds = [{"budget": "预算面议"}, {"budget": ""}]
    assert empty_field_accuracy([{}, {}], preds, cases) == 0.5


def test_empty_field_accuracy_multi_field_none_sentinel_is_empty():
    cases = _cases([("coop_modes",)])
    assert empty_field_accuracy([{}], [{"coop_modes": ["none"]}], cases) == 1.0


def test_empty_field_accuracy_no_declared_empty_fields_is_one():
    cases = _cases([tuple()])
    assert empty_field_accuracy([{}], [{"budget": "x"}], cases) == 1.0


# ---- primary_accuracy / compute_metrics ----
def test_primary_accuracy_is_mean_of_two_fields():
    labels = [{"demand_type": ["场地租赁"], "capability": []},
              {"demand_type": ["政策申报"], "capability": []}]
    preds = [{"demand_type": ["场地租赁"], "capability": ["空间供给"]},
             {"demand_type": ["政策申报"], "capability": []}]
    # demand_type 2/2=1.0, capability 1/2=0.5 -> 0.75
    assert primary_accuracy(labels, preds) == pytest.approx(0.75)


def test_compute_metrics_has_every_required_key():
    cases = _cases([("budget",)])
    labels = [{"kind": ["demand"], "demand_type": ["场地租赁"], "capability": [],
               "industries": ["人工智能"], "markets": [], "coop_modes": []}]
    preds = [{"kind": ["demand"], "demand_type": ["场地租赁"], "capability": [],
              "industries": ["人工智能"], "markets": [], "coop_modes": [],
              "evidence": ["厂房"], "budget": ""}]
    m = compute_metrics(labels, preds, cases, ["想租厂房"])
    for key in ("kind_accuracy", "field_accuracy", "multi_prf", "out_of_dictionary_rate",
                "evidence_compliance", "empty_field_accuracy", "primary_accuracy", "count"):
        assert key in m
    assert m["count"] == 1
    assert set(m["multi_prf"]) == {"industries", "markets", "coop_modes"}

