"""Phase 1B CRM/SRM knowledge base tables

Revision ID: 0003_phase1b
Revises: 0002_phase1a
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase1b"
down_revision: Union[str, None] = "0002_phase1a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "materials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("canonical_key", sa.String(128), nullable=False),
        sa.Column("standardized_name", sa.String(255), nullable=False),
        sa.Column("chemical_symbol", sa.String(32), nullable=True),
        sa.Column("chemical_formula", sa.String(128), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("atomic_number", sa.Integer(), nullable=True),
        sa.Column("manually_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("canonical_key"),
    )
    op.create_index("ix_materials_canonical_key", "materials", ["canonical_key"])
    op.create_index("ix_materials_standardized_name", "materials", ["standardized_name"])
    op.create_index("ix_materials_chemical_symbol", "materials", ["chemical_symbol"])

    op.create_table(
        "material_aliases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("alias", sa.String(255), nullable=False),
        sa.Column("alias_type", sa.String(64), nullable=False, server_default="common"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"]),
    )
    op.create_index("ix_material_aliases_material_id", "material_aliases", ["material_id"])
    op.create_index("ix_material_aliases_alias", "material_aliases", ["alias"])

    op.create_table(
        "material_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("publisher", sa.String(255), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=False),
        sa.Column("document_type", sa.String(64), nullable=False),
        sa.Column("publication_date", sa.String(32), nullable=True),
        sa.Column("retrieval_date", sa.String(32), nullable=False),
        sa.Column("checksum", sa.String(64), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="verified"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "regulatory_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("regulation_reference", sa.String(255), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("effective_from", sa.String(32), nullable=True),
        sa.Column("effective_until", sa.String(32), nullable=True),
        sa.Column("source_url", sa.String(1024), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_regulatory_versions_regulation_reference", "regulatory_versions", ["regulation_reference"])

    op.create_table(
        "material_classifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("classification_type", sa.String(32), nullable=False),
        sa.Column("is_classified", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("regulatory_reference", sa.String(255), nullable=False),
        sa.Column("regulatory_version", sa.String(64), nullable=False),
        sa.Column("effective_from", sa.String(32), nullable=True),
        sa.Column("effective_until", sa.String(32), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="pending_review"),
        sa.Column("verified_at", sa.String(64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["material_id"], ["materials.id"]),
        sa.ForeignKeyConstraint(["source_id"], ["material_sources.id"]),
    )
    op.create_index("ix_material_classifications_material_id", "material_classifications", ["material_id"])
    op.create_index(
        "ix_material_classifications_classification_type",
        "material_classifications",
        ["classification_type"],
    )


def downgrade() -> None:
    op.drop_table("material_classifications")
    op.drop_table("regulatory_versions")
    op.drop_table("material_sources")
    op.drop_table("material_aliases")
    op.drop_table("materials")
