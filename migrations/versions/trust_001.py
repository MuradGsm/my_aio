"""Отпечатки фото для поиска дублей."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "trust_001"
down_revision = "location_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("listings", sa.Column("photo_hashes", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("listings", "photo_hashes")
