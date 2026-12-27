"""Phase 1A ingestion fields and tables

Revision ID: 0002_phase1a
Revises: 0001_phase0
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase1a"
down_revision: Union[str, None] = "0001_phase0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "uploaded_files",
        sa.Column("sanitized_filename", sa.String(length=512), nullable=False, server_default=""),
    )
    op.add_column(
        "uploaded_files",
        sa.Column("detected_content_type", sa.String(length=128), nullable=False, server_default=""),
    )
    op.add_column(
        "uploaded_files",
        sa.Column("sha256", sa.String(length=64), nullable=False, server_default=""),
    )
    op.add_column(
        "uploaded_files",
        sa.Column("file_kind", sa.String(length=32), nullable=False, server_default="unknown"),
    )
    op.add_column(
        "uploaded_files",
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
    )
    op.add_column("uploaded_files", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column(
        "uploaded_files",
        sa.Column("duplicate_of_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_uploaded_files_sha256", "uploaded_files", ["sha256"])
    op.create_foreign_key(
        "fk_uploaded_files_duplicate_of",
        "uploaded_files",
        "uploaded_files",
        ["duplicate_of_id"],
        ["id"],
    )

    op.create_table(
        "ingestion_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("uploaded_file_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.String(length=64), nullable=True),
        sa.Column("finished_at", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["uploaded_file_id"], ["uploaded_files.id"]),
    )
    op.create_index("ix_ingestion_jobs_uploaded_file_id", "ingestion_jobs", ["uploaded_file_id"])

    op.create_table(
        "extracted_document_metadata",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("uploaded_file_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("extractor", sa.String(length=64), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("column_count", sa.Integer(), nullable=True),
        sa.Column("image_width", sa.Integer(), nullable=True),
        sa.Column("image_height", sa.Integer(), nullable=True),
        sa.Column("text_preview", sa.Text(), nullable=True),
        sa.Column("ocr_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("normalized_reference", sa.String(length=512), nullable=True),
        sa.Column("extra", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["uploaded_file_id"], ["uploaded_files.id"]),
        sa.UniqueConstraint("uploaded_file_id"),
    )
    op.create_index(
        "ix_extracted_document_metadata_uploaded_file_id",
        "extracted_document_metadata",
        ["uploaded_file_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_extracted_document_metadata_uploaded_file_id", table_name="extracted_document_metadata")
    op.drop_table("extracted_document_metadata")
    op.drop_index("ix_ingestion_jobs_uploaded_file_id", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")
    op.drop_constraint("fk_uploaded_files_duplicate_of", "uploaded_files", type_="foreignkey")
    op.drop_index("ix_uploaded_files_sha256", table_name="uploaded_files")
    op.drop_column("uploaded_files", "duplicate_of_id")
    op.drop_column("uploaded_files", "error_message")
    op.drop_column("uploaded_files", "status")
    op.drop_column("uploaded_files", "file_kind")
    op.drop_column("uploaded_files", "sha256")
    op.drop_column("uploaded_files", "detected_content_type")
    op.drop_column("uploaded_files", "sanitized_filename")
