"""Семантический поиск: колонки с векторами и HNSW-индекс (pgvector).

Положите файл в alembic/versions/ и выполните:  alembic upgrade head
Расширение vector должно быть установлено в Postgres (CREATE EXTENSION требует прав владельца базы).
Размерность 1024 соответствует baai/bge-m3. При смене модели с другой размерностью нужна новая миграция.
"""
from alembic import op

revision = "semantic_001"
down_revision = "perf_indexes_001"
branch_labels = None
depends_on = None

DIM = 1024


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(f"ALTER TABLE listings ADD COLUMN IF NOT EXISTS embedding vector({DIM})")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS embedding_model varchar(60)")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS embedding_hash varchar(40)")
    # Косинусное расстояние: так обучена модель. m и ef_construction стандартные, для десятков тысяч объявлений с запасом.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_listings_embedding_hnsw ON listings "
        "USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_listings_embedding_hnsw")
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS embedding_hash")
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS embedding_model")
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS embedding")
