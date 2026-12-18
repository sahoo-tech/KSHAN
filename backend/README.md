# KSHAN — Smartphone-Native Intelligent Retail, Transaction & Logistics OS

Production-oriented FastAPI + PostgreSQL + Geniffy backend for neighbourhood retail.

## Quick Start
```bash
cd backend
cp .env.example .env
pip install -e ".[dev]"
python -m pytest -v
python scripts/demo_all_scenarios.py
```

## Documentation
- [Architecture](docs/ARCHITECTURE.md)
- [Database ERD](docs/DATABASE_ERD.md)
- [API Usage Examples](docs/API_USAGE.md)
- [Deployment & Backups](docs/DEPLOYMENT_AND_BACKUP.md)
- OpenAPI UI: `http://localhost:8000/docs`
