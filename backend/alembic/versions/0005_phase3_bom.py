"""Phase 3 BOM analysis tables

Revision ID: 0005_phase3
Revises: 0004_phase2
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_phase3"
down_revision: Union[str, None] = "0004_phase2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "boards",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
    )
    op.create_index("ix_boards_project_id", "boards", ["project_id"])

    op.create_table(
        "bom_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("board_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("analysis_status", sa.String(32), nullable=False),
        sa.Column("source_file_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invalid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("identified_components", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unidentified_components", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completed_at", sa.String(64), nullable=True),
        sa.Column("column_mapping", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("validation_report", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("summary_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("materials_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("report_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"]),
        sa.ForeignKeyConstraint(["source_file_id"], ["uploaded_files.id"]),
    )
    op.create_index("ix_bom_analyses_board_id", "bom_analyses", ["board_id"])
    op.create_index("ix_bom_analyses_source_file_id", "bom_analyses", ["source_file_id"])

    op.create_table(
        "bom_lines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("row_number", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("original_part_number", sa.String(255), nullable=True),
        sa.Column("normalized_part_number", sa.String(255), nullable=True),
        sa.Column("manufacturer", sa.String(255), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("quantity", sa.String(64), nullable=True),
        sa.Column("quantity_value", sa.Float(), nullable=True),
        sa.Column("reference_designators", sa.String(1024), nullable=True),
        sa.Column("identification_status", sa.String(32), nullable=False),
        sa.Column("validation_status", sa.String(32), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("candidate_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["bom_analyses.id"]),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
    )
    op.create_index("ix_bom_lines_analysis_id", "bom_lines", ["analysis_id"])
    op.create_index("ix_bom_lines_component_id", "bom_lines", ["component_id"])
    op.create_index("ix_bom_lines_normalized_part_number", "bom_lines", ["normalized_part_number"])


def downgrade() -> None:
    op.drop_table("bom_lines")
    op.drop_table("bom_analyses")
    op.drop_table("boards")
