from sd_eval.text import evidence_list_ok, is_evidence_ok, normalize


def test_normalize_strips_zero_width_and_collapses_space():
    assert normalize("  A\u200bB\u00a0 C ") == "AB C"


def test_normalize_is_nfkc_and_case_preserved():
    assert normalize("ＡＢＣ　１") == "ABC 1"


def test_is_evidence_ok_accepts_real_substring_after_normalization():
    src = "我们想找一处能放下十来条产线的厂房，最好带卸货平台。"
    assert is_evidence_ok("能放下十来条产线的厂房", src)
    assert is_evidence_ok("  能放下\u200b十来条产线的厂房 ", src)


def test_is_evidence_ok_rejects_paraphrase_and_empty():
    src = "我们想找一处能放下十来条产线的厂房。"
    assert not is_evidence_ok("想租厂房", src)
    assert not is_evidence_ok("", src)
    assert not is_evidence_ok("   ", src)


def test_evidence_list_ok_requires_non_empty_and_all_substrings():
    src = "做新能源电池的，缺几个懂电化学的博士，还有一个生产总监，急招。"
    assert evidence_list_ok(["懂电化学的博士", "生产总监"], src)
    assert not evidence_list_ok([], src)
    assert not evidence_list_ok(["懂电化学的博士", "缺个厂长"], src)

