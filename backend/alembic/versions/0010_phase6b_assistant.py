"""Phase 6B assistant conversations

Revision ID: 0010_phase6b
Revises: 0009_phase6a
Create Date: 2026-12-18
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010_phase6b"
down_revision: Union[str, None] = "0009_phase6a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "assistant_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(255), nullable=False, server_default="Assistant conversation"),
        sa.Column("bom_analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("visual_bom_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("estimation_run_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("pcb_analysis_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("context_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.ForeignKeyConstraint(["bom_analysis_id"], ["bom_analyses.id"]),
        sa.ForeignKeyConstraint(["visual_bom_id"], ["visual_boms.id"]),
        sa.ForeignKeyConstraint(["estimation_run_id"], ["material_estimation_runs.id"]),
        sa.ForeignKeyConstraint(["pcb_analysis_id"], ["pcb_image_analyses.id"]),
    )
    op.create_index("ix_assistant_conversations_project_id", "assistant_conversations", ["project_id"])
    op.create_index("ix_assistant_conversations_bom_analysis_id", "assistant_conversations", ["bom_analysis_id"])
    op.create_index("ix_assistant_conversations_visual_bom_id", "assistant_conversations", ["visual_bom_id"])
    op.create_index(
        "ix_assistant_conversations_estimation_run_id", "assistant_conversations", ["estimation_run_id"]
    )
    op.create_index("ix_assistant_conversations_pcb_analysis_id", "assistant_conversations", ["pcb_analysis_id"])

    op.create_table(
        "assistant_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(64), nullable=True),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("tool_calls", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("provider_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("clarification_needed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["assistant_conversations.id"]),
    )
    op.create_index("ix_assistant_messages_conversation_id", "assistant_messages", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("assistant_messages")
    op.drop_table("assistant_conversations")
