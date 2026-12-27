"""Phase 4A PCB vision tables

Revision ID: 0006_phase4a
Revises: 0005_phase3
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_phase4a"
down_revision: Union[str, None] = "0005_phase3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pcb_image_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_file_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("processing_status", sa.String(32), nullable=False),
        sa.Column("model_version", sa.String(128), nullable=True),
        sa.Column("dataset_version", sa.String(128), nullable=True),
        sa.Column("mode", sa.String(64), nullable=False, server_default="demo"),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("processed_image_path", sa.String(1024), nullable=True),
        sa.Column("overlay_image_path", sa.String(1024), nullable=True),
        sa.Column("inference_ms", sa.Float(), nullable=True),
        sa.Column("image_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("completed_at", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["analysis_id"], ["analyses.id"]),
        sa.ForeignKeyConstraint(["source_file_id"], ["uploaded_files.id"]),
    )
    op.create_index("ix_pcb_image_analyses_analysis_id", "pcb_image_analyses", ["analysis_id"])
    op.create_index("ix_pcb_image_analyses_source_file_id", "pcb_image_analyses", ["source_file_id"])

    op.create_table(
        "component_detections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("pcb_analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("detection_class", sa.String(64), nullable=False),
        sa.Column("bounding_box", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("detection_confidence", sa.Float(), nullable=False),
        sa.Column("crop_path", sa.String(1024), nullable=True),
        sa.Column("class_source", sa.String(64), nullable=False, server_default="model"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["pcb_analysis_id"], ["pcb_image_analyses.id"]),
    )
    op.create_index("ix_component_detections_pcb_analysis_id", "component_detections", ["pcb_analysis_id"])

    op.create_table(
        "ocr_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("detection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("normalized_text", sa.String(512), nullable=True),
        sa.Column("ocr_confidence", sa.Float(), nullable=True),
        sa.Column("recognition_status", sa.String(32), nullable=False),
        sa.Column("text_regions", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("engine", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["detection_id"], ["component_detections.id"]),
    )
    op.create_index("ix_ocr_results_detection_id", "ocr_results", ["detection_id"])


def downgrade() -> None:
    op.drop_table("ocr_results")
    op.drop_table("component_detections")
    op.drop_table("pcb_image_analyses")
