"""Initial schema for users, daily_usage, study_sources, source_chunks, notes, chats, flashcards.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.models.study import PG_TSV_INDEX_SQL, SQLITE_FTS_STATEMENTS

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("display_label", sa.String(length=64), nullable=False),
        sa.Column("is_guest", sa.Boolean(), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("ip_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_user_key", "users", ["user_key"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "daily_usage",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("date_utc", sa.String(length=10), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_key", "date_utc", name="uq_daily_usage_user_date"),
    )
    op.create_index("ix_daily_usage_user_key", "daily_usage", ["user_key"])
    op.create_index("ix_daily_usage_date_utc", "daily_usage", ["date_utc"])

    op.create_table(
        "study_sources",
        sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=120), nullable=False),
        sa.Column("source_ref", sa.String(length=512), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("duration_or_pages", sa.String(length=64), nullable=True),
        sa.Column("was_truncated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_study_sources_user_key", "study_sources", ["user_key"])
    op.create_index("ix_study_sources_content_hash", "study_sources", ["content_hash"])

    op.create_table(
        "source_chunks",
        sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("source_id", sa.String(length=64), sa.ForeignKey("study_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("timestamp_start", sa.Integer(), nullable=True),
        sa.Column("page_num", sa.Integer(), nullable=True),
        sa.Column("citation_label", sa.String(length=32), nullable=False),
    )
    op.create_index("ix_source_chunks_source_id", "source_chunks", ["source_id"])

    op.create_table(
        "study_notes",
        sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("source_id", sa.String(length=64), sa.ForeignKey("study_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("exam_mode", sa.String(length=32), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_study_notes_source_id", "study_notes", ["source_id"])
    op.create_index("ix_study_notes_user_key", "study_notes", ["user_key"])
    op.create_index("ix_study_notes_content_hash", "study_notes", ["content_hash"])

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("source_id", sa.String(length=64), sa.ForeignKey("study_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("citations_json", sa.JSON(), nullable=False),
        sa.Column("is_grounded", sa.Boolean(), nullable=False),
        sa.Column("guardrail_triggered", sa.Boolean(), nullable=False),
        sa.Column("general_ai_mode", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_chat_messages_source_id", "chat_messages", ["source_id"])
    op.create_index("ix_chat_messages_user_key", "chat_messages", ["user_key"])

    op.create_table(
        "flashcards",
        sa.Column("id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("source_id", sa.String(length=64), sa.ForeignKey("study_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_key", sa.String(length=64), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("citation_label", sa.String(length=32), nullable=True),
        sa.Column("easiness_factor", sa.Float(), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=False),
        sa.Column("repetitions", sa.Integer(), nullable=False),
        sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_flashcards_source_id", "flashcards", ["source_id"])
    op.create_index("ix_flashcards_user_key", "flashcards", ["user_key"])
    op.create_index("ix_flashcards_next_review_at", "flashcards", ["next_review_at"])

    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute(sa.text(PG_TSV_INDEX_SQL))
    elif dialect == "sqlite":
        for stmt in SQLITE_FTS_STATEMENTS:
            op.execute(sa.text(stmt))


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "sqlite":
        op.execute(sa.text("DROP TRIGGER IF EXISTS source_chunks_au"))
        op.execute(sa.text("DROP TRIGGER IF EXISTS source_chunks_ad"))
        op.execute(sa.text("DROP TRIGGER IF EXISTS source_chunks_ai"))
        op.execute(sa.text("DROP TABLE IF EXISTS source_chunks_fts"))
    elif dialect == "postgresql":
        op.execute(sa.text("DROP INDEX IF EXISTS ix_source_chunks_tsv"))

    op.drop_table("flashcards")
    op.drop_table("chat_messages")
    op.drop_table("study_notes")
    op.drop_table("source_chunks")
    op.drop_table("study_sources")
    op.drop_table("daily_usage")
    op.drop_table("users")
