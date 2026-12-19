"""add favorites

Revision ID: d1f6a3b8c2e4
Revises: c4a7d2e91b3f
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d1f6a3b8c2e4"
down_revision: Union[str, Sequence[str], None] = "c4a7d2e91b3f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "favorites",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("listing_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["listing_id"], ["listings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "listing_id", name="uq_favorites_user_listing"),
    )
    op.create_index(op.f("ix_favorites_listing_id"), "favorites", ["listing_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_favorites_listing_id"), table_name="favorites")
    op.drop_table("favorites")
