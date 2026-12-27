"""Phase 2 component identification tables

Revision ID: 0004_phase2
Revises: 0003_phase1b
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_phase2"
down_revision: Union[str, None] = "0003_phase1b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "manufacturers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("normalized_name", sa.String(255), nullable=False),
        sa.Column("website", sa.String(1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("normalized_name"),
    )
    op.create_index("ix_manufacturers_normalized_name", "manufacturers", ["normalized_name"])

    op.create_table(
        "electronic_components",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("manufacturer_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("part_number", sa.String(255), nullable=False),
        sa.Column("normalized_part_number", sa.String(255), nullable=False),
        sa.Column("component_name", sa.String(255), nullable=True),
        sa.Column("component_family", sa.String(128), nullable=True),
        sa.Column("component_category", sa.String(128), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("package_type", sa.String(128), nullable=True),
        sa.Column("technical_specifications", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("identification_status", sa.String(64), nullable=False, server_default="unresolved"),
        sa.Column("markings", sa.String(512), nullable=True),
        sa.Column("is_synthetic_fixture", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["manufacturer_id"], ["manufacturers.id"]),
    )
    op.create_index("ix_electronic_components_part_number", "electronic_components", ["part_number"])
    op.create_index(
        "ix_electronic_components_normalized_part_number",
        "electronic_components",
        ["normalized_part_number"],
    )
    op.create_index("ix_electronic_components_manufacturer_id", "electronic_components", ["manufacturer_id"])

    op.create_table(
        "component_datasheets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=True),
        sa.Column("local_file_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("document_version", sa.String(64), nullable=True),
        sa.Column("publication_date", sa.String(32), nullable=True),
        sa.Column("retrieval_date", sa.String(32), nullable=True),
        sa.Column("extraction_status", sa.String(64), nullable=False, server_default="pending"),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="unverified"),
        sa.Column("extracted_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
        sa.ForeignKeyConstraint(["local_file_id"], ["uploaded_files.id"]),
    )
    op.create_index("ix_component_datasheets_component_id", "component_datasheets", ["component_id"])

    op.create_table(
        "material_declarations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("declaration_type", sa.String(64), nullable=False),
        sa.Column("manufacturer", sa.String(255), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("document_reference", sa.String(512), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="unverified"),
        sa.Column("extraction_date", sa.String(64), nullable=True),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
        sa.ForeignKeyConstraint(["source_id"], ["material_sources.id"]),
    )
    op.create_index("ix_material_declarations_component_id", "material_declarations", ["component_id"])

    op.create_table(
        "component_materials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("declaration_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("original_material_name", sa.String(255), nullable=False),
        sa.Column("mass_fraction", sa.String(64), nullable=True),
        sa.Column("mass_value", sa.String(64), nullable=True),
        sa.Column("unit", sa.String(32), nullable=True),
        sa.Column("evidence_type", sa.String(64), nullable=False),
        sa.Column("confidence", sa.String(64), nullable=False),
        sa.Column("estimation_status", sa.String(64), nullable=False, server_default="unknown"),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="unverified"),
        sa.Column("unresolved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("mapping_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"]),
        sa.ForeignKeyConstraint(["declaration_id"], ["material_declarations.id"]),
    )
    op.create_index("ix_component_materials_component_id", "component_materials", ["component_id"])
    op.create_index("ix_component_materials_material_id", "component_materials", ["material_id"])

    op.create_table(
        "component_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_type", sa.String(64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("document_page", sa.Integer(), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="unverified"),
        sa.Column("confidence", sa.String(64), nullable=False),
        sa.Column("provider_name", sa.String(128), nullable=True),
        sa.Column("source_url", sa.String(1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
        sa.ForeignKeyConstraint(["source_id"], ["material_sources.id"]),
    )
    op.create_index("ix_component_evidence_component_id", "component_evidence", ["component_id"])

    op.create_table(
        "component_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("component_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("selected_candidate_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("previous_status", sa.String(64), nullable=True),
        sa.Column("new_status", sa.String(64), nullable=True),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["component_id"], ["electronic_components.id"]),
    )
    op.create_index("ix_component_reviews_component_id", "component_reviews", ["component_id"])


def downgrade() -> None:
    op.drop_table("component_reviews")
    op.drop_table("component_evidence")
    op.drop_table("component_materials")
    op.drop_table("material_declarations")
    op.drop_table("component_datasheets")
    op.drop_table("electronic_components")
    op.drop_table("manufacturers")
