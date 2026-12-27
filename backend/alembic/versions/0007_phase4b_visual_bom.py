"""Phase 4B vision-component integration tables

Revision ID: 0007_phase4b
Revises: 0006_phase4a
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_phase4b"
down_revision: Union[str, None] = "0006_phase4a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("component_detections", sa.Column("identification_status", sa.String(64), nullable=False, server_default="DETECTED"))
    op.add_column("component_detections", sa.Column("identification_confidence", sa.Float(), nullable=True))
    op.add_column("component_detections", sa.Column("selected_component_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("component_detections", sa.Column("match_source", sa.String(64), nullable=True))
    op.add_column("component_detections", sa.Column("corrected_ocr_text", sa.String(512), nullable=True))
    op.create_foreign_key(
        "fk_component_detections_selected_component",
        "component_detections",
        "electronic_components",
        ["selected_component_id"],
        ["id"],
    )
    op.create_index("ix_component_detections_identification_status", "component_detections", ["identification_status"])
    op.create_index("ix_component_detections_selected_component_id", "component_detections", ["selected_component_id"])

    op.create_table(
        "vision_component_matches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("detection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rank", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("matching_method", sa.String(64), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("manufacturer_name", sa.String(255), nullable=True),
        sa.Column("part_number", sa.String(255), nullable=True),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("uncertainty_reason", sa.Text(), nullable=True),
        sa.Column("is_selected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["detection_id"], ["component_detections.id"]),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
    )
    op.create_index("ix_vision_component_matches_detection_id", "vision_component_matches", ["detection_id"])
    op.create_index("ix_vision_component_matches_component_id", "vision_component_matches", ["component_id"])

    op.create_table(
        "vision_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("detection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("selected_component_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("selected_match_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("original_ocr_text", sa.Text(), nullable=True),
        sa.Column("corrected_ocr_text", sa.Text(), nullable=True),
        sa.Column("previous_status", sa.String(64), nullable=True),
        sa.Column("new_status", sa.String(64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["detection_id"], ["component_detections.id"]),
    )
    op.create_index("ix_vision_reviews_detection_id", "vision_reviews", ["detection_id"])

    op.create_table(
        "visual_boms",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("pcb_analysis_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(64), nullable=False, server_default="draft"),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("bom_analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("transferred_at", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["pcb_analysis_id"], ["pcb_image_analyses.id"]),
        sa.ForeignKeyConstraint(["bom_analysis_id"], ["bom_analyses.id"]),
    )
    op.create_index("ix_visual_boms_pcb_analysis_id", "visual_boms", ["pcb_analysis_id"])
    op.create_index("ix_visual_boms_bom_analysis_id", "visual_boms", ["bom_analysis_id"])

    op.create_table(
        "visual_bom_lines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("visual_bom_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("detection_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("group_key", sa.String(255), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("detection_class", sa.String(64), nullable=False),
        sa.Column("ocr_text", sa.Text(), nullable=True),
        sa.Column("ocr_confidence", sa.Float(), nullable=True),
        sa.Column("detection_confidence", sa.Float(), nullable=False),
        sa.Column("identification_confidence", sa.Float(), nullable=True),
        sa.Column("identification_status", sa.String(64), nullable=False),
        sa.Column("review_status", sa.String(64), nullable=False, server_default="unreviewed"),
        sa.Column("manufacturer", sa.String(255), nullable=True),
        sa.Column("part_number", sa.String(255), nullable=True),
        sa.Column("bounding_box", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("crop_path", sa.String(1024), nullable=True),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("bom_line_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["visual_bom_id"], ["visual_boms.id"]),
        sa.ForeignKeyConstraint(["detection_id"], ["component_detections.id"]),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
        sa.ForeignKeyConstraint(["bom_line_id"], ["bom_lines.id"]),
    )
    op.create_index("ix_visual_bom_lines_visual_bom_id", "visual_bom_lines", ["visual_bom_id"])
    op.create_index("ix_visual_bom_lines_detection_id", "visual_bom_lines", ["detection_id"])
    op.create_index("ix_visual_bom_lines_component_id", "visual_bom_lines", ["component_id"])
    op.create_index("ix_visual_bom_lines_group_key", "visual_bom_lines", ["group_key"])
    op.create_index("ix_visual_bom_lines_bom_line_id", "visual_bom_lines", ["bom_line_id"])


def downgrade() -> None:
    op.drop_table("visual_bom_lines")
    op.drop_table("visual_boms")
    op.drop_table("vision_reviews")
    op.drop_table("vision_component_matches")
    op.drop_index("ix_component_detections_selected_component_id", table_name="component_detections")
    op.drop_index("ix_component_detections_identification_status", table_name="component_detections")
    op.drop_constraint("fk_component_detections_selected_component", "component_detections", type_="foreignkey")
    op.drop_column("component_detections", "corrected_ocr_text")
    op.drop_column("component_detections", "match_source")
    op.drop_column("component_detections", "selected_component_id")
    op.drop_column("component_detections", "identification_confidence")
    op.drop_column("component_detections", "identification_status")
