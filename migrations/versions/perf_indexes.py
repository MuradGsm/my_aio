"""Индексы под поиск, каталог и историю чатов.

Положите файл в alembic/versions/, впишите down_revision (id вашей последней ревизии) и выполните:
    alembic upgrade head
Расширение pg_trgm входит в стандартную поставку Postgres, права суперпользователя обычно не нужны (PG 13+).
"""
from alembic import op

revision = "perf_indexes_001"
down_revision = "a5d1c3e7b902"
branch_labels = None
depends_on = None

# Горячие поля из фильтров и сортировки (listing_repo.number / condition).
NUMERIC_KEYS = ["year", "km", "engine", "power"]
SORT_DESC_KEYS = ["year", "km"]  # сортировка «сначала новые / с меньшим пробегом»: нужен индекс именно DESC NULLS LAST
TEXT_KEYS = ["make", "model"]  # фильтр type=str сравнивает lower(attrs->>key)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # Текстовый поиск q: ILIKE '%слово%' по названию и описанию
    op.execute("CREATE INDEX IF NOT EXISTS ix_listings_title_trgm ON listings USING gin (title gin_trgm_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_listings_descr_trgm ON listings USING gin (description gin_trgm_ops)")

    # Главный запрос каталога: активные объявления категории, новые сверху
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_listings_active_cat_created "
        "ON listings (category_id, created_at DESC) WHERE status = 'active'"
    )

    # Содержимое attrs ищется только через @>, для этого jsonb_path_ops меньше и быстрее
    op.execute("DROP INDEX IF EXISTS ix_listings_attrs")
    op.execute("CREATE INDEX ix_listings_attrs ON listings USING gin (attrs jsonb_path_ops)")

    for key in NUMERIC_KEYS:
        op.execute(
            f"CREATE INDEX IF NOT EXISTS ix_listings_attr_{key} ON listings (((attrs ->> '{key}')::numeric))"
        )
    for key in SORT_DESC_KEYS:
        op.execute(
            f"CREATE INDEX IF NOT EXISTS ix_listings_attr_{key}_desc "
            f"ON listings (((attrs ->> '{key}')::numeric) DESC NULLS LAST)"
        )
    for key in TEXT_KEYS:
        op.execute(f"CREATE INDEX IF NOT EXISTS ix_listings_attr_{key}_lower ON listings (lower(attrs ->> '{key}'))")

    # История диалогов
    op.execute("CREATE INDEX IF NOT EXISTS ix_chat_turns_chat_id_id ON chat_turns (chat_id, id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_chats_user_updated ON chats (user_id, updated_at DESC)")


def downgrade() -> None:
    for name in (
        "ix_chats_user_updated",
        "ix_chat_turns_chat_id_id",
        *[f"ix_listings_attr_{k}_lower" for k in TEXT_KEYS],
        *[f"ix_listings_attr_{k}_desc" for k in SORT_DESC_KEYS],
        *[f"ix_listings_attr_{k}" for k in NUMERIC_KEYS],
        "ix_listings_active_cat_created",
        "ix_listings_descr_trgm",
        "ix_listings_title_trgm",
    ):
        op.execute(f"DROP INDEX IF EXISTS {name}")
    op.execute("DROP INDEX IF EXISTS ix_listings_attrs")
    op.execute("CREATE INDEX ix_listings_attrs ON listings USING gin (attrs)")