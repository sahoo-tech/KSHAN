# KSHAN Backend — Implementation & Verification Report

## Status Classification

### 1. Fully Implemented and Tested (Verified via Automated Pytest & Demo Execution)
- **Authentication & Multi-Tenancy** (`app/modules/auth/`, `app/modules/shops/`, `app/core/permissions.py`): phone registration, OTP challenge/verification, bcrypt password login, JWT access + refresh token rotation with reuse family revocation, device session management, strict shop-scoped RBAC & cross-tenant isolation, audit logging.
- **Product Catalog & Unit Engine** (`app/modules/products/`): flexible products, loose/fractional quantities, unit conversions (`kg`/`g`, `l`/`ml`, `m`/`cm`, `dozen`/`piece`), shop-local aliases.
- **Product Resolution Intelligence** (`app/modules/product_resolution/`): deterministic barcode/QR/SKU/alias matching, Hinglish/English spoken description quantity+unit extraction, CPU-first char n-gram cosine similarity, OpenCV HSV+pHash visual signatures, ambiguity/confirmation gating (`requires_confirmation=True`).
- **Event-Based Inventory Engine** (`app/modules/inventory/`): `available = on_hand - reserved` invariant, atomic SQL conditional updates + per-product async locks, immutable `stock_movements` ledger, physical stock counts, `StockConfidenceService`.
- **Core Transaction Integrity Engine** (`app/modules/transactions/`): 16-state lifecycle & central `VALID_TRANSITIONS`, versioned basket with optimistic concurrency (`409 Conflict`), two-party canonical SHA-256 + HMAC attestation, idempotency keys, atomic commit (exactly-once stock deduction + outbox events), WebSocket broadcast & `last_seq` missed-event replay, offline operation sync/reconciliation.
- **Physical-to-Digital Verification** (`app/modules/attestations/`): camera packing verification comparing observations against basket items with manual confirmation fallback.
- **Procurement, Shipments & Goods Receiving** (`app/modules/procurement/`): suppliers, versioned POs, 11-state shipments, invoice ingestion (electronic JSON + `pdfplumber` PDF + duplicate detection; never updates stock on upload), goods receipt discrepancy tracking (`approved_received_qty` only updates stock).
- **Outbound Logistics & Reverse Logistics** (`app/modules/logistics/`, `app/modules/returns/`): road-tortuosity routing, assignment engine & rejection, active-delivery-only GPS tracking with participant privacy, 2-opt multi-stop route optimization, OTP handover confirmation, condition-inspected returns (`RESELLABLE` vs `DAMAGED`/`EXPIRED`).
- **Analytics, Forecasting & Outbox Worker** (`app/modules/analytics/`, `app/modules/forecasting/`, `app/workers/outbox_worker.py`): real revenue/margin/turnover/reliability/discrepancy aggregations, advisory predictions with `model_version` & confidence, exponential backoff + dead-letter outbox worker.
- **Alembic Migrations**: initial migration `e9bf55551e59_initial_kshan_schema.py` generated and verified cleanly (`alembic upgrade head`).

### 2. Implemented & Tested with Sandbox / Transport Doubles
- **Sandbox OTP (`DevOtpProvider`)**: deterministic development OTP flow tested end-to-end.
- **Sandbox UPI Payments (`SandboxUPIProvider`)**: HMAC-SHA256 signed webhook verification, split payments (`UPI + CASH + STORE_CREDIT`), duplicate callback idempotency, partial refunds tested end-to-end.
- **Geniffy Persistent Memory (`app/modules/geniffy/`)**:
  - **Built With Geniffy (Live MCP)**: verified live against the connected Geniffy MCP server (`source:adf9ab4efc0f4846ab7a73b3704510bc`, `source:fd9bdcbfb5814fe288ee839557fb21d2`, retrieved via `geniffy:search` and `geniffy:briefing`).
  - **Built On Geniffy (Backend SDK `geniffy==0.8.0`)**: implemented with `AsyncGeniffy` over `https://api.geniffy.com/v1`; verified cross-session persistence, workflow continuation, secret scrubbing, consent checks, timeouts, `401` handling, and graceful degradation using `httpx.MockTransport` because `GENIFFY_API_KEY` is not yet configured in the local `.env`.

### 3. Implemented Interfaces Awaiting External Credentials / Runtime Services
- **Razorpay Live Adapter (`RazorpayProvider`)**: requires `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`.
- **Production SMS Gateway (`SmsGatewayOtpProvider`)**: requires production SMS/WhatsApp provider credentials and `OTP_DEV_MODE=false`.
- **S3 Object Storage (`S3StorageAdapter`)**: implemented via `boto3`; local tests ran against `LocalStorageAdapter`.
- **Live PostgreSQL & Redis Daemons**: Docker Desktop engine was not running on the host (`//./pipe/docker_engine` unavailable); Alembic migrations and all 12 async tests were verified locally against SQLite (`sqlite+aiosqlite` / `sqlite:///`) while PostgreSQL 16 + Redis 7 services are wired in `docker-compose.yml`.
- **Tesseract OCR Binary**: `tesseract` executable is not installed on the Windows host (`pytesseract` binary fallback returns `ocr_unavailable_manual_review` cleanly; `Dockerfile` installs `tesseract-ocr`).

## Test Summary
- Command: `python -m pytest -v`
- Result: **12 passed, 0 failed** in 50.30s.
- Demo script: `python scripts/demo_all_scenarios.py` exited `0` covering Demos 1–5.
