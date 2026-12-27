"""Phase 5 material estimation tables

Revision ID: 0008_phase5
Revises: 0007_phase4b
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_phase5"
down_revision: Union[str, None] = "0007_phase4b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "component_mass_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("original_value", sa.String(64), nullable=False),
        sa.Column("original_unit", sa.String(32), nullable=False),
        sa.Column("normalized_value_g", sa.Float(), nullable=True),
        sa.Column("source_type", sa.String(64), nullable=False),
        sa.Column("source_reference", sa.String(512), nullable=True),
        sa.Column("verification_status", sa.String(64), nullable=False),
        sa.Column("extraction_method", sa.String(128), nullable=True),
        sa.Column("uncertainty_notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
    )
    op.create_index("ix_component_mass_evidence_component_id", "component_mass_evidence", ["component_id"])

    op.create_table(
        "material_composition_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("component_material_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("original_material_name", sa.String(255), nullable=False),
        sa.Column("composition_kind", sa.String(64), nullable=False),
        sa.Column("original_value", sa.String(128), nullable=True),
        sa.Column("original_unit", sa.String(32), nullable=True),
        sa.Column("normalized_fraction", sa.Float(), nullable=True),
        sa.Column("range_low_fraction", sa.Float(), nullable=True),
        sa.Column("range_high_fraction", sa.Float(), nullable=True),
        sa.Column("absolute_mass_g", sa.Float(), nullable=True),
        sa.Column("source_type", sa.String(64), nullable=False),
        sa.Column("source_reference", sa.String(512), nullable=True),
        sa.Column("verification_status", sa.String(64), nullable=False),
        sa.Column("extraction_method", sa.String(128), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"]),
        sa.ForeignKeyConstraint(["component_material_id"], ["component_materials.id"]),
    )
    op.create_index("ix_material_composition_evidence_component_id", "material_composition_evidence", ["component_id"])
    op.create_index("ix_material_composition_evidence_material_id", "material_composition_evidence", ["material_id"])

    op.create_table(
        "material_estimation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("bom_analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("visual_bom_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(64), nullable=False, server_default="completed"),
        sa.Column("methodology_version", sa.String(64), nullable=False, server_default="recyclai-estimation-v1"),
        sa.Column("coverage", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("report_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("validation_report", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("completed_at", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["bom_analysis_id"], ["bom_analyses.id"]),
        sa.ForeignKeyConstraint(["visual_bom_id"], ["visual_boms.id"]),
    )
    op.create_index("ix_material_estimation_runs_bom_analysis_id", "material_estimation_runs", ["bom_analysis_id"])
    op.create_index("ix_material_estimation_runs_visual_bom_id", "material_estimation_runs", ["visual_bom_id"])

    op.create_table(
        "material_estimation_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("material_name", sa.String(255), nullable=False),
        sa.Column("chemical_symbol", sa.String(32), nullable=True),
        sa.Column("crm", sa.Boolean(), nullable=True),
        sa.Column("srm", sa.Boolean(), nullable=True),
        sa.Column("precious", sa.Boolean(), nullable=True),
        sa.Column("result_status", sa.String(64), nullable=False),
        sa.Column("verified_mass_g", sa.Float(), nullable=True),
        sa.Column("declared_mass_g", sa.Float(), nullable=True),
        sa.Column("estimated_mass_g", sa.Float(), nullable=True),
        sa.Column("range_low_g", sa.Float(), nullable=True),
        sa.Column("range_high_g", sa.Float(), nullable=True),
        sa.Column("unknown", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("component_instance_count", sa.Float(), nullable=False, server_default="0"),
        sa.Column("provenance", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["material_estimation_runs.id"]),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"]),
    )
    op.create_index("ix_material_estimation_results_run_id", "material_estimation_results", ["run_id"])
    op.create_index("ix_material_estimation_results_material_id", "material_estimation_results", ["material_id"])


def downgrade() -> None:
    op.drop_table("material_estimation_results")
    op.drop_table("material_estimation_runs")
    op.drop_table("material_composition_evidence")
    op.drop_table("component_mass_evidence")
