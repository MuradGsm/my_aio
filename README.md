# Avto AI (FastAPI)

## Запуск
    docker compose up -d                      # Postgres и Redis
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload             # http://localhost:8000/health

Ожидаемый ответ: {"api":"ok","postgres":"ok","redis":"ok"}
