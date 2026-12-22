"""Локация объявления: метро, посёлок, ориентир, координаты."""
import sqlalchemy as sa
from alembic import op

revision = "location_001"
down_revision = "semantic_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("listings", sa.Column("metro", sa.String(50), nullable=True))
    op.add_column("listings", sa.Column("settlement", sa.String(50), nullable=True))
    op.add_column("listings", sa.Column("landmark", sa.String(100), nullable=True))
    op.add_column("listings", sa.Column("lat", sa.Float(), nullable=True))
    op.add_column("listings", sa.Column("lon", sa.Float(), nullable=True))
    op.create_index("ix_listings_metro", "listings", ["metro"])
    op.create_index("ix_listings_settlement", "listings", ["settlement"])


def downgrade() -> None:
    op.drop_index("ix_listings_settlement", "listings")
    op.drop_index("ix_listings_metro", "listings")
    for name in ("lon", "lat", "landmark", "settlement", "metro"):
        op.drop_column("listings", name)
