# KSHAN Deployment, Local Setup & Backup Guide

## Local Development (Docker Compose)
1. Copy `.env.example` to `.env` and set strong secrets + `GENIFFY_API_KEY`.
2. Start PostgreSQL, Redis, API server, and Outbox Worker:
   ```bash
   docker compose up --build
   ```
3. Run seed data (optional):
   ```bash
   docker compose exec backend python scripts/seed_data.py
   ```

## Local Python Execution (Without Docker)
1. Install dependencies:
   ```bash
   pip install -e ".[dev]"
   ```
2. Configure `DATABASE_URL` / `DATABASE_SYNC_URL` in `.env` pointing to PostgreSQL 16+.
3. Run Alembic migrations:
   ```bash
   python -m alembic upgrade head
   ```
4. Start API and Outbox worker:
   ```bash
   uvicorn app.main:app --reload
   python -m app.workers.outbox_worker
   ```

## PostgreSQL Backup & Restore Policy
- Perform daily automated logical backups (`pg_dump -Fc kshan > kshan_$(date +%F).dump`) plus continuous WAL archiving for point-in-time recovery (PITR).
- Verify restores monthly into a staging instance and validate `stock_movements` and `payments` ledger checksums.
- Never store raw OTPs, JWTs, or payment credentials in backups outside encrypted database volumes.
