"""PG 落库用例：需要 SD_EVAL_DB_URL，未配置时跳过（不是静默通过）。"""
import os

import pytest

from sd_eval.db import db_url_from_env, make_engine, save_run
from sd_eval.schema import EvalCase

pytestmark = pytest.mark.skipif(
    not os.environ.get("SD_EVAL_DB_URL"),
    reason="未设置 SD_EVAL_DB_URL，跳过 PG 落库用例",
)


def test_db_url_only_from_env():
    assert db_url_from_env() == os.environ["SD_EVAL_DB_URL"]


def test_make_engine_without_url_raises(monkeypatch):
    monkeypatch.delenv("SD_EVAL_DB_URL", raising=False)
    with pytest.raises(RuntimeError, match="SD_EVAL_DB_URL"):
        make_engine()


def test_save_run_writes_run_and_case_rows():
    from sqlalchemy import text
    engine = make_engine()
    cases = [EvalCase(id="D001", text="t", expected={}), EvalCase(id="S001", text="t", expected={})]
    preds = [{"kind": ["demand"]}, {"kind": ["supply"]}]
    metrics = {"count": 2, "primary_accuracy": 0.9, "kind_accuracy": 1.0,
               "out_of_dictionary_rate": 0.0, "evidence_compliance": 1.0}
    run_id = save_run(engine, {"dataset_path": "d.jsonl", "recordings_path": "r.json",
                              "baseline_path": None, "exit_code": 0},
                      metrics, cases, preds, [(1, "capability", "农业服务")])
    with engine.connect() as conn:
        total = conn.execute(text(
            "select count(*) from sd_eval_case_result where run_id = :rid"), {"rid": run_id}
        ).scalar_one()
        assert total == 2
        rate = conn.execute(text(
            "select out_of_dictionary_rate from sd_eval_run where id = :rid"), {"rid": run_id}
        ).scalar_one()
        assert float(rate) == 0.0
        offenders = conn.execute(text(
            "select out_of_dict from sd_eval_case_result where run_id = :rid and case_id = :cid"),
            {"rid": run_id, "cid": "S001"}
        ).scalar_one()
        assert offenders[0]["token"] == "农业服务"
        # 统一约定字段齐全
        cols = conn.execute(text(
            "select column_name from information_schema.columns where table_name = 'sd_eval_run'"
        )).scalars().all()
        for name in ("id", "org_id", "site_id", "created_at", "created_by", "updated_at", "deleted_at"):
            assert name in cols
    # 清理本次写入（测试环境自建数据，只删自己这一 run）
    with engine.begin() as conn:
        conn.execute(text("delete from sd_eval_case_result where run_id = :rid"), {"rid": run_id})
        conn.execute(text("delete from sd_eval_run where id = :rid"), {"rid": run_id})

