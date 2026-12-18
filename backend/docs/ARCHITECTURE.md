# KSHAN Backend Architecture

## Overview
KSHAN is a smartphone-native retail, transaction, and logistics operating system built as a clean modular monolith in **Python 3.11+**, **FastAPI**, **Pydantic v2**, **SQLAlchemy 2.x**, and **Alembic**, with **PostgreSQL** as the authoritative transactional store and **Geniffy** as the persistent contextual memory layer.

## Architectural Separation
Each domain module under `app/modules/` strictly separates:
- **Router (`router.py`)**: HTTP/WebSocket transport, request parsing, rate limiting, dependency injection.
- **Schemas (`schemas.py`)**: Pydantic v2 validation and serialization boundaries.
- **Service (`service.py`)**: Domain invariants, state machines, locking, idempotency, audit logging.
- **Models (`models.py`)**: SQLAlchemy 2.x relational entities, constraints, indexes.
- **Adapters (`providers.py` / `storage.py` / `routing.py`)**: Replaceable external integrations (Geniffy SDK, UPI/Razorpay, S3/local storage, OCR, embeddings, road routing).

## Core Subsystems

### 1. Multi-Tenant Authentication & Isolation
- Phone-based registration & OTP (`OtpProvider` abstraction; explicit dev-only sandbox mode).
- JWT Access + Refresh tokens with **refresh-token rotation & reuse family revocation**.
- Multi-shop role mapping (`ShopMembership`) supporting `CUSTOMER`, `SHOP_OWNER`, `SHOP_STAFF`, `SUPPLIER`, `DELIVERY_AGENT`, and `PLATFORM_ADMIN`.
- Every shop/transaction/delivery query enforces object-level tenant authorization (`verify_shop_roles` / `_verify_tx_actor`).

### 2. Catalog, Resolution & Event-Based Inventory
- Supports unbarcoded goods, loose fractional quantities (`Numeric(14, 3)`), custom shop units, and local aliases.
- Multi-input resolution (`POST /api/v1/products/resolve`, `/recognise-image`): deterministic barcode/QR/SKU/alias matching first, then CPU-first character n-gram / optional ONNX similarity & OpenCV visual signatures.
- Enforces `AVAILABLE STOCK = ON_HAND - RESERVED` via row-level `FOR UPDATE` locking and immutable `StockMovement` ledger entries.
- `StockConfidenceService` scores inventory reliability based on physical verification age, unverified movements, adjustments, and camera uncertainty.

### 3. Core Transaction Integrity Engine
- Explicit 16-state lifecycle (`CREATED` through `COMMITTED`, `CANCELLED`, `RETURNED`, `EXCHANGED`, `EXCEPTION`) guarded by `VALID_TRANSITIONS`.
- Versioned basket (`TransactionVersion`) with optimistic concurrency (`expected_version` -> `409 Conflict`).
- Two-party attestation (`TransactionAttestation`) computing a canonical SHA-256 digest + HMAC-SHA256 signature bound to the exact approved `basket_version`.
- Split payments (`UPI`, `CASH`, `STORE_CREDIT`), signed webhook verification with replay protection, and atomic commit converting reservations into `SALE_DEDUCTION` exactly once while emitting `OutboxEvent` records.
- Authenticated WebSocket (`WS /api/v1/ws/transactions/{id}`) with monotonic `seq_num` missed-event replay + offline operation sync (`POST /transactions/{id}/sync-offline`).

### 4. Inbound, Outbound & Reverse Logistics
- Suppliers, versioned Purchase Orders, 11-state Shipments, Supplier Invoice OCR/JSON ingestion (with duplicate detection and explicit human confirmation—never updates stock on upload), and Goods Receiving (only `approved_received_qty` updates stock).
- Outbound fulfillment: picking lists, packing verification with camera evidence + manual fallback, road-tortuosity routing (`TortuosityRoadRoutingAdapter`), agent assignment & rejection, active-delivery-only GPS tracking, multi-stop 2-opt route optimization, and customer OTP handover confirmation.
- Reverse logistics: quantity-capped returns, condition inspection (`RESELLABLE` vs `DAMAGED`/`EXPIRED`/`DEFECTIVE`), and non-resellable stock isolation.

### 5. Geniffy Persistent Memory (`app/modules/geniffy/`)
- Integrates the official `geniffy` Python SDK (`AsyncGeniffy`) with tenant-scoped spaces (`kshan_<scope>_<shop>_<id>`), secret/OTP scrubbing, consent checks, and resilient fallback when Geniffy is unavailable.
- PostgreSQL remains the financial and inventory source of truth; Geniffy provides cross-session operational memory and workflow continuity.
