"""建 sd_eval_run / sd_eval_case_result 两张表。

Revision ID: 0001
Revises:
Create Date: 2026-11-30
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "sd_eval_run",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("org_id", sa.String(64), nullable=False),
        sa.Column("site_id", sa.String(64), nullable=False),
        sa.Column("created_at", _TS, nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", _TS, nullable=False),
        sa.Column("deleted_at", _TS, nullable=True),
        sa.Column("dataset_path", sa.String(512), nullable=False),
        sa.Column("recordings_path", sa.String(512), nullable=False),
        sa.Column("baseline_path", sa.String(512), nullable=True),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("primary_accuracy", sa.Float(), nullable=False),
        sa.Column("kind_accuracy", sa.Float(), nullable=False),
        sa.Column("out_of_dictionary_rate", sa.Float(), nullable=False),
        sa.Column("evidence_compliance", sa.Float(), nullable=False),
        sa.Column("exit_code", sa.Integer(), nullable=False),
        sa.Column("metrics_json", postgresql.JSONB(), nullable=False),
    )
    op.create_table(
        "sd_eval_case_result",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("org_id", sa.String(64), nullable=False),
        sa.Column("site_id", sa.String(64), nullable=False),
        sa.Column("created_at", _TS, nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("updated_at", _TS, nullable=False),
        sa.Column("deleted_at", _TS, nullable=True),
        sa.Column("run_id", sa.String(64), sa.ForeignKey("sd_eval_run.id", ondelete="CASCADE"), nullable=False),
        sa.Column("case_id", sa.String(64), nullable=False),
        sa.Column("prediction", postgresql.JSONB(), nullable=False),
        sa.Column("out_of_dict", postgresql.JSONB(), nullable=False),
    )
    op.create_index("ix_sd_eval_case_result_run_id", "sd_eval_case_result", ["run_id"])
    op.create_index("ix_sd_eval_case_result_case_id", "sd_eval_case_result", ["case_id"])


def downgrade() -> None:
    op.drop_index("ix_sd_eval_case_result_case_id", table_name="sd_eval_case_result")
    op.drop_index("ix_sd_eval_case_result_run_id", table_name="sd_eval_case_result")
    op.drop_table("sd_eval_case_result")
    op.drop_table("sd_eval_run")

