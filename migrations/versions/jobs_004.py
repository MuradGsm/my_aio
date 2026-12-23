"""Срок объявлений для машин и недвижимости, история цены."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "jobs_004"
down_revision = "jobs_003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("listings", sa.Column("price_history", postgresql.JSONB(), nullable=False, server_default="[]"))
    op.execute("update listings set expires_at = now() + interval '30 days' where expires_at is null "
               "and category_id in (select id from categories where slug in ('cars', 'realty'))")


def downgrade() -> None:
    op.drop_column("listings", "price_history")
