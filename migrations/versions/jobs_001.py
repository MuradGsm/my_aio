"""Срок жизни объявления и проверенная компания пользователя."""
import sqlalchemy as sa
from alembic import op

revision = "jobs_001"
down_revision = "complex_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("listings", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("verified_company", sa.String(80), nullable=True))
    # уже размещённые вакансии и резюме получают полный срок, чтобы не пропасть сразу
    op.execute("update listings set expires_at = now() + interval '30 days' "
               "where category_id in (select id from categories where slug = 'jobs')")


def downgrade() -> None:
    op.drop_column("users", "verified_company")
    op.drop_column("listings", "expires_at")
