"""Persist prompt-guard screening metadata against redacted document text."""

import sqlalchemy as sa
from alembic import op

revision = "0017_document_screening"
down_revision = "0016_document_verification"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "anonymized_document_content",
        sa.Column("prompt_guard_provider", sa.String(20), nullable=True),
    )
    op.add_column(
        "anonymized_document_content",
        sa.Column("prompt_guard_model", sa.String(100), nullable=True),
    )
    op.add_column(
        "anonymized_document_content",
        sa.Column("prompt_guard_score", sa.Float(), nullable=True),
    )
    op.add_column(
        "anonymized_document_content",
        sa.Column("prompt_guard_decision", sa.String(20), nullable=True),
    )
    op.add_column(
        "anonymized_document_content",
        sa.Column("prompt_guard_checked_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("anonymized_document_content", "prompt_guard_checked_at")
    op.drop_column("anonymized_document_content", "prompt_guard_decision")
    op.drop_column("anonymized_document_content", "prompt_guard_score")
    op.drop_column("anonymized_document_content", "prompt_guard_model")
    op.drop_column("anonymized_document_content", "prompt_guard_provider")
