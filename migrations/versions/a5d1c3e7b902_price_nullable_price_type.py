"""price nullable, add price_type

Revision ID: a5d1c3e7b902
Revises: f3b8c1d6e9a2
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a5d1c3e7b902"
down_revision: Union[str, Sequence[str], None] = "f3b8c1d6e9a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("listings", "price", existing_type=sa.Numeric(12, 2), nullable=True)
    op.add_column(
        "listings",
        sa.Column("price_type", sa.String(length=12), server_default="fixed", nullable=False),
    )


def downgrade() -> None:
    op.execute("UPDATE listings SET price = 0 WHERE price IS NULL")
    op.drop_column("listings", "price_type")
    op.alter_column("listings", "price", existing_type=sa.Numeric(12, 2), nullable=False)
