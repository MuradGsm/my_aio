
# aio.az

A classifieds site for Azerbaijan with a chat assistant. People can search and post listings either through the usual catalogue and forms or by writing to the assistant in Russian or Azerbaijani.

The project is under development and has not been deployed to production yet.

## What it does

**Sections:** cars, real estate, goods, services, jobs, organisations, food, and places to visit.

**Search**

- Field filters for each section, plus word search.
- Optional semantic search using pgvector.
- Profession and service names match across Russian and Azerbaijani.
- Metro station and settlement filters for Baku, and a map view where listings have locations.

**Listings**

- Photo upload with EXIF data (including GPS) removed.
- Price or salary estimates calculated from active listings. The language model only reports the numbers.
- Warnings for unusually low prices on real estate and cars.
- Duplicate detection and user reports for moderators.
- Server-rendered metadata for `/listing/{id}`, `sitemap.xml` and `robots.txt`.

**Accounts:** registration, password reset, favourites, messages between users, chat history, and rate limits on chat and phone number requests.

## Stack

- Python, FastAPI, SQLAlchemy 2, Alembic
- PostgreSQL 16 with `pgvector` and `pg_trgm`
- Redis for caching, rate limits and temporary chat data
- LangGraph and LangChain, using any OpenAI-compatible model API
- Plain JavaScript frontend with no build step, Leaflet and OpenStreetMap

## Getting started

You need Python 3.10 or newer and Docker.

### 1. Install

```bash
git clone https://github.com/MuradGsm/my_aio.git
cd my_aio
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d             # PostgreSQL and Redis
```

### 2. Configure

Settings are split between two files in the project root. Both are ignored by git. `.env.example` lists the common variables.

`.env` holds application settings:

```ini
DATABASE_URL=postgresql+psycopg://avto:avto@localhost:5432/avto
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=
PUBLIC_URL=http://127.0.0.1:8000
```

`SECRET_KEY` must be at least 32 characters long:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

`.env.agent` holds model settings. The assistant reads these from this file or from the process environment, not from `.env`, and the application will not start without the first three.

```ini
LLM_BASE_URL=https://integrate.api.nvidia.com/v1
LLM_MODEL=
NVIDIA_API_KEY=          # API key for whichever provider LLM_BASE_URL points to
VISION_MODEL=            # used to read uploaded photos
```

Optional variables: `LLM_ROUTER_MODEL` (a smaller model for intent routing) and `LLM_FALLBACK_MODEL`.

### 3. Prepare the database and run

```bash
alembic upgrade head
python update_fields.py          # loads section definitions into the database
uvicorn app.main:app --reload
```

Open http://localhost:8000. `GET /health` reports the state of the API, PostgreSQL and Redis. Interactive API documentation is at `/docs` when `DOCS_ENABLED=true`.

### Demo data

```bash
python -m scripts.seed           # cars
python -m scripts.seed_more      # other sections
python -m scripts.seed_realty    # real estate; add --delete to remove
```

### Administrator access

Register on the site, then run:

```bash
python make_admin.py you@example.com
```

## Optional features

**Semantic search.** Set `EMBED_BASE_URL`, `EMBED_API_KEY` and `EMBED_MODEL`, then `EMBED_INDEX=true`. The model must return 1024-dimensional vectors. Index existing listings with `python -m app.services.embedding_service`, then set `SEMANTIC_SEARCH=true`. `.env.example` is set up for `bge-m3` on a local Ollama server.

**Email.** Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM`. Without `SMTP_HOST`, password reset links are written to the server log.

**Residential complexes.** Import a CSV in the format of `scripts/complexes.example.csv`:

```bash
python -m scripts.import_complexes complexes.csv
```

The rows in the example file are test data.

## Project layout

```
app/
  agent/          chat assistant: graph, tools, streaming
  api/routers/    HTTP endpoints
  categories/     one file per section: fields, translations, assistant hints
  core/           configuration, database, cache, rate limits, reference data
  models/         SQLAlchemy models
  repositories/   database queries
  services/       business logic
  static/         frontend
migrations/       Alembic revisions
scripts/          demo data, imports and maintenance
tests/            unit and integration tests
```

## Adding or changing a section

Forms, filters, validation and the assistant's tools are all built from the field definitions in `app/categories/`.

1. Add or edit a file in `app/categories/`.
2. For a new section, add its module to `MODULES` in `app/categories/__init__.py`.
3. Run `python update_fields.py`.
4. Restart the application.

A new section may also need an icon and card settings in `app/static/js/core.js`. Field values are stored in Russian; Azerbaijani labels are used for display.

## Tests

Integration tests need PostgreSQL, Redis and a separate database. **The test database is cleared before every test.**

```bash
docker compose exec postgres createdb -U avto avto_test
pip install -r requirements-dev.txt
pytest
```

To use a different database, set `TEST_DATABASE_URL`. Its name must end in `_test`.

`python -m scripts.eval_agent` checks the assistant against a real model and therefore needs a working API key.

## Before deploying

- Docker Compose runs only PostgreSQL and Redis. There is no application image or HTTPS setup yet.
- Replace the default database credentials and set `PUBLIC_URL` to the real domain.
- The default map tiles come from the public OpenStreetMap server, which is not meant for heavy traffic. Set `MAP_TILE_URL` and `MAP_ATTRIBUTION` for another provider.
- Currency rates (`USD_RATE`, `EUR_RATE`) are configured manually.
- Set up backups for the database and the `media/` directory.
