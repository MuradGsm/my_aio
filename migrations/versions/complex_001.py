"""Справочник жилых комплексов."""
import sqlalchemy as sa
from alembic import op

revision = "complex_001"
down_revision = "trust_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "complexes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("city", sa.String(50), nullable=False),
        sa.Column("metro", sa.String(50), nullable=True),
        sa.Column("settlement", sa.String(50), nullable=True),
        sa.Column("developer", sa.String(100), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lon", sa.Float(), nullable=True),
    )
    op.create_index("ix_complexes_city", "complexes", ["city"])
    op.create_index("uq_complexes_name", "complexes", [sa.text("lower(name)")], unique=True)
    op.add_column("listings", sa.Column("complex_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_listings_complex", "listings", "complexes", ["complex_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index("ix_listings_complex_id", "listings", ["complex_id"])


def downgrade() -> None:
    op.drop_column("listings", "complex_id")  # индекс и внешний ключ уходят вместе с колонкой
    op.drop_table("complexes")
