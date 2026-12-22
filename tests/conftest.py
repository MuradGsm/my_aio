import os

# Заглушки: тесты не обращаются к модели, но код читает эти переменные при импорте
os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789-0123456789")
os.environ.setdefault("NVIDIA_API_KEY", "test")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ.setdefault("LLM_BASE_URL", "http://localhost:1/v1")

# Тесты никогда не трогают рабочие базу и Redis и не ходят в Ollama, что бы ни стояло в .env
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://avto:avto@localhost:5432/avto_test"
)
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["EMBED_INDEX"] = "false"
os.environ["SEMANTIC_SEARCH"] = "false"
