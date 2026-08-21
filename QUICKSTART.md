# Quick Start Guide

Get the Buddhist Dhammas knowledge graph running in 5 minutes.

## Prerequisites

- Docker Desktop (for MongoDB)
- Python 3.8+
- An Anthropic API key (only needed for essay generation)

## Setup

```bash
# 1. Create your local secrets file and generate passwords
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(24))"   # run twice
# Edit .env: set MONGO_ROOT_PASSWORD, MONGO_APP_PASSWORD, and the same app
# password inside MONGO_URI. .env is gitignored — never commit it.

# 2. Check your environment
python check_setup.py

# 3. Start MongoDB (bound to 127.0.0.1 only, with auth enabled)
docker compose up -d

# 4. Create the database users (once per data volume)
./scripts/mongo_init_auth.sh

# 5. Install Python dependencies
pip install -r requirements.txt

# 6. (Optional) Generate essays — costs ~$0.50-1.00
export ANTHROPIC_API_KEY=sk-ant-your-key-here
python generate_essays.py

# 7. Seed the database
python seed_db.py

# 8. Validate everything
python validate_db.py

# 9. Explore!
python query_examples.py
```

> **Security note.** MongoDB is published on `127.0.0.1` only and runs with
> `--auth`. Do not remove the `127.0.0.1:` prefix from `docker-compose.yml`:
> without it Docker publishes the database on every network interface, and
> `tests/test_docker_compose_security.py` will fail. The container also uses
> `restart: "no"` so it does not come back on its own every time Docker
> Desktop starts.

## What Each Script Does

| Script | Purpose | Safe to re-run? |
|--------|---------|-----------------|
| `check_setup.py` | Verifies prerequisites | Yes (read-only) |
| `generate_essays.py` | Creates essay files via Claude API | Yes (skips existing) |
| `seed_db.py` | Parses spreadsheet, seeds MongoDB | Yes (drops + recreates) |
| `validate_db.py` | Checks data integrity | Yes (read-only) |
| `query_examples.py` | Demonstrates query patterns | Yes (read-only) |

## After Spreadsheet Changes

```bash
python seed_db.py        # Re-parse and re-seed
python validate_db.py    # Verify integrity
```

## Production Operations

### Re-seeding the Production Database

The production database (MongoDB Atlas) is **not** automatically seeded on deploy.
After any changes to `seed_db.py`, essay files, or the spreadsheet, you must
manually re-seed:

```bash
# 1. Activate the virtual environment
source venv/bin/activate

# 2. Load production environment variables
source .env

# 3. Re-seed (idempotent — drops and recreates collections)
python seed_db.py

# 4. Verify in the browser
open https://dharma.aptitude.guru
```

The `.env` file contains the `MONGO_URI` for MongoDB Atlas. The seed script is
idempotent and safe to re-run — it drops existing collections and recreates them.
Essays stored in `data/essays/` are loaded into the database during seeding but
the files themselves are never modified.

### Deploy Checklist

1. Push code to `main` (Railway auto-deploys the backend)
2. If data changed (seed_db.py, essays, spreadsheet): re-seed production DB
3. Verify at https://dharma.aptitude.guru

### When to Re-seed

| Change | Re-seed needed? |
|--------|-----------------|
| Essay file content changed | Yes |
| `seed_db.py` logic changed | Yes |
| Spreadsheet data changed | Yes |
| Frontend-only changes | No |
| Backend API route changes | No |

## Troubleshooting

**MongoDB won't connect**: Make sure Docker is running and the container is up:
```bash
docker compose ps
docker compose logs mongodb
```

**Missing Python packages**: Install them:
```bash
pip install -r requirements.txt
```

**Essays not loading**: Run `generate_essays.py` first, then re-run `seed_db.py`.
