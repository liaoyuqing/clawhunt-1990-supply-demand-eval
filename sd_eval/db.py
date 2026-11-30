"""评测结果落库（写入测试环境的 AI 复核队列）。

连接串只从环境变量 SD_EVAL_DB_URL 读取，代码与仓库内不保存任何口令。
业务表遵循统一约定：id(UUID)、org_id、site_id、created_at、created_by、
updated_at、deleted_at（软删除）。评测产生的抽取结果只写入本地测试环境，
不对外发送。
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Mapping, Optional

from sqlalchemy import (
    DateTime, Float, ForeignKey, Integer, String, create_engine,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    created_by: Mapped[str] = mapped_column(String(64), default="sd-eval")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    org_id: Mapped[str] = mapped_column(String(64), default="00000000-0000-0000-0000-000000000000")
    site_id: Mapped[str] = mapped_column(String(64), default="00000000-0000-0000-0000-000000000000")


class EvalRun(Base, TimestampMixin):
    __tablename__ = "sd_eval_run"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    dataset_path: Mapped[str] = mapped_column(String(512), default="")
    recordings_path: Mapped[str] = mapped_column(String(512), default="")
    baseline_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    primary_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    kind_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    out_of_dictionary_rate: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_compliance: Mapped[float] = mapped_column(Float, default=0.0)
    exit_code: Mapped[int] = mapped_column(Integer, default=0)
    metrics_json: Mapped[dict] = mapped_column(JSONB, default=dict)


class EvalCaseResult(Base, TimestampMixin):
    __tablename__ = "sd_eval_case_result"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("sd_eval_run.id", ondelete="CASCADE"), index=True)
    case_id: Mapped[str] = mapped_column(String(64), index=True)
    prediction: Mapped[dict] = mapped_column(JSONB, default=dict)
    out_of_dict: Mapped[list] = mapped_column(JSONB, default=list)


def db_url_from_env() -> Optional[str]:
    """只从环境变量读取连接串；未设置时返回 None（评测仍可离线出报告）。"""
    return os.environ.get("SD_EVAL_DB_URL") or None


def make_engine(url: str = None):
    url = url or db_url_from_env()
    if not url:
        raise RuntimeError("未配置 SD_EVAL_DB_URL，无法写库；可用 --no-db 只出报告")
    return create_engine(url, future=True, pool_pre_ping=True)


def save_run(engine, run_meta: Mapping, metrics: Mapping, cases, preds: List[Mapping],
             offenders: List) -> str:
    """把一次运行与逐样本结果写入测试库，返回 run id。"""
    Session = sessionmaker(bind=engine, future=True)
    run_id = _uuid()
    with Session.begin() as session:
        run = EvalRun(
            id=run_id,
            dataset_path=str(run_meta.get("dataset_path", "")),
            recordings_path=str(run_meta.get("recordings_path", "")),
            baseline_path=run_meta.get("baseline_path"),
            total=int(metrics.get("count", 0)),
            primary_accuracy=float(metrics.get("primary_accuracy", 0.0)),
            kind_accuracy=float(metrics.get("kind_accuracy", 0.0)),
            out_of_dictionary_rate=float(metrics.get("out_of_dictionary_rate", 0.0)),
            evidence_compliance=float(metrics.get("evidence_compliance", 0.0)),
            exit_code=int(run_meta.get("exit_code", 0)),
            metrics_json=dict(metrics),
        )
        session.add(run)
        session.flush()  # 先落 run 行，满足子表外键约束
        offense_by_idx: Dict[int, List] = {}
        for idx, fld, token in offenders:
            offense_by_idx.setdefault(idx, []).append({"field": fld, "token": token})
        for idx, (case, pred) in enumerate(zip(cases, preds)):
            session.add(
                EvalCaseResult(
                    run_id=run_id,
                    case_id=case.id,
                    prediction=dict(pred),
                    out_of_dict=offense_by_idx.get(idx, []),
                )
            )
    return run_id

