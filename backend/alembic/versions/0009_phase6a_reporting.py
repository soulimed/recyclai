"""Phase 6A generated reports history

Revision ID: 0009_phase6a
Revises: 0008_phase5
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_phase6a"
down_revision: Union[str, None] = "0008_phase5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "generated_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("report_type", sa.String(64), nullable=False),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("schema_version", sa.String(64), nullable=False, server_default="recyclai-report-v1"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("bom_analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("visual_bom_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pcb_analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("estimation_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=True),
        sa.Column("stored_path", sa.String(1024), nullable=True),
        sa.Column("content_type", sa.String(128), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("payload_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("generated_at", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["bom_analysis_id"], ["bom_analyses.id"]),
        sa.ForeignKeyConstraint(["visual_bom_id"], ["visual_boms.id"]),
        sa.ForeignKeyConstraint(["pcb_analysis_id"], ["pcb_image_analyses.id"]),
        sa.ForeignKeyConstraint(["estimation_run_id"], ["material_estimation_runs.id"]),
    )
    op.create_index("ix_generated_reports_report_type", "generated_reports", ["report_type"])
    op.create_index("ix_generated_reports_format", "generated_reports", ["format"])
    op.create_index("ix_generated_reports_bom_analysis_id", "generated_reports", ["bom_analysis_id"])
    op.create_index("ix_generated_reports_visual_bom_id", "generated_reports", ["visual_bom_id"])
    op.create_index("ix_generated_reports_pcb_analysis_id", "generated_reports", ["pcb_analysis_id"])
    op.create_index("ix_generated_reports_estimation_run_id", "generated_reports", ["estimation_run_id"])


def downgrade() -> None:
    op.drop_table("generated_reports")
