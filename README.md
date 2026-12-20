<p align="center">
  <img src=".github/kshan-banner.svg" alt="KSHAN — A Living Commercial District Operating System" width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/React-18.3-20211F?style=for-the-badge&logo=react&logoColor=F3F0E8" alt="React 18" />
  <img src="https://img.shields.io/badge/TypeScript-5.7-526B91?style=for-the-badge&logo=typescript&logoColor=F3F0E8" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Three.js_%2B_R3F-Architectural_3D-C56C45?style=for-the-badge&logo=threedotjs&logoColor=F3F0E8" alt="Three.js" />
  <img src="https://img.shields.io/badge/FastAPI-0.115%2B-89947D?style=for-the-badge&logo=fastapi&logoColor=20211F" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-Ledger-30312E?style=for-the-badge&logo=postgresql&logoColor=F3F0E8" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Geniffy-Persistent_Memory-526B91?style=for-the-badge" alt="Geniffy Persistent Memory" />
  <img src="https://img.shields.io/badge/PWA_%2B_IndexedDB-Offline_Ready-C56C45?style=for-the-badge" alt="PWA Offline Ready" />
</p>

# KSHAN — Living Commercial District Operating System

**KSHAN** is a mobile-first retail, transaction, procurement, and logistics operating system presented through an **interactive 3D miniature commercial district** built with Blender GLB models, React Three Fiber, GSAP ScrollTrigger, FastAPI, WebSockets, and PostgreSQL.

Neighbourhood retail currently runs on fragmented paper ledgers, WhatsApp chats, unverified UPI screenshots, and disconnected wholesale phone calls—causing stock mismatches, billing disputes, and zero supply-chain visibility. KSHAN replaces that fragmentation by uniting **Shopkeepers**, **Customers**, **Suppliers**, and **Delivery Agents** inside **one authoritative, real-time, offline-resilient platform**.

---

## Table of Contents

1. [What Makes KSHAN Unique](#what-makes-kshan-unique)
2. [System Architecture](#system-architecture)
3. [The 4-Role Ecosystem](#the-4-role-ecosystem)
4. [Geniffy Core Features](#geniffy-core-features)
5. [Shared Basket & Two-Party Commit Lifecycle](#shared-basket--two-party-commit-lifecycle)
6. [Design Language & 3D Digital Twin](#design-language--3d-digital-twin)
7. [Repository Structure](#repository-structure)
8. [Quick Start (Local Setup & Demo Data)](#quick-start-local-setup--demo-data)
9. [Verification & Test Suite](#verification--test-suite)
10. [Deployment Guide](#deployment-guide)

---

## What Makes KSHAN Unique

- **Unified 4-Role Operating System:** Customers, Shopkeepers, Suppliers, and Delivery Riders operate on a single FastAPI + PostgreSQL source of truth while experiencing role-tailored interfaces.
- **Real-Time Shared Baskets with Two-Party Attestation:** Customers and shopkeepers collaborate on live versioned baskets over authenticated WebSockets (`last_seq` replay) and both parties attest the canonical basket digest using independent **Ed25519 device keys** (`device_public_key`, distinct `device_id`) before stock is deducted atomically.
- **Persistent Supplier Memory (Geniffy):** Goods Receipt (GRN) discrepancies are automatically saved into shop-isolated Geniffy supplier spaces and auto-recalled on the next Draft Purchase Order so remembered issues actively shape follow-up PO notes—with inline **Correct**, **Forget**, and explicit offline degradation while PostgreSQL stays authoritative.
- **Authoritative Payments & Ledger Discipline:** Payments (`UPI`, `CASH`, `STORE_CREDIT`, and split payments) are never marked settled from unverified client callbacks or screenshots; inventory balances (`AVAILABLE = ON_HAND − RESERVED`) only increment upon verified Goods Receipts (GRNs) and deduct once upon atomic commit.
- **Built for Everyday Android Devices & Imperfect Networks:** Hinglish/local product alias resolution (e.g., `"do kilo chawal"`), IndexedDB offline transaction operation queueing (`/sync-offline`), progressive 3D rendering, and a responsive 2D SVG architectural fallback when WebGL is disabled.

---

## System Architecture

```mermaid
flowchart TB
  subgraph Client["Frontend PWA (React 18 · TypeScript · Vite)"]
    L["3D Commercial District Landing<br/>Three.js / R3F + Blender GLB + GSAP"]
    C["Customer Experience<br/>Warm Ivory Top/Bottom UX"]
    S["Shopkeeper Console<br/>Charcoal Operational Rail"]
    P["Supplier & Delivery Terminals<br/>POs · Shipments · Rider OTP"]
    IDB["IndexedDB (kshanDb) + Workbox SW<br/>Offline Queue · Entity Cache"]
  end

  subgraph Edge["API & Real-Time Layer (FastAPI)"]
    REST["Versioned REST API (/api/v1/*)<br/>JWT + Device Sessions + Idempotency-Key"]
    WS["Authenticated WebSockets<br/>/api/v1/ws/transactions/:id (seq replay)"]
  end

  subgraph Core["Domain Modules & Data"]
    PG[("PostgreSQL / SQLAlchemy Async<br/>Shops · Products · Inventory · Ledger")]
    OUT["Transactional Outbox & Audit Log"]
    FS["Local / S3 Storage<br/>Invoices · Packing · Delivery Proofs"]
    GNF["Geniffy Persistent Memory<br/>Shop-Isolated Supplier Discrepancy Recall"]
  end

  L --> C & S & P
  C & S & P <--> IDB
  C & S & P -->|HTTPS| REST
  C & S <-->|Live Basket Events| WS
  REST & WS --> PG
  PG --> OUT
  REST --> FS
  REST <-->|GRN Auto-Save / PO Auto-Recall| GNF
```

---

## The 4-Role Ecosystem

Every user logs into one unified application with automatic workspace resolution (`/api/v1/shops/accessible`) and strict server-side role enforcement, while seeing an experience crafted specifically for their workflow:

| Role | Entry Routes | Core Capabilities | Visual Direction |
| :--- | :--- | :--- | :--- |
| **Customer** | `/customer`, `/customer/discover`, `/customer/shops/:id`, `/customer/shops/:id/products/:productId`, `/customer/cart`, `/customer/checkout/:id`, `/customer/orders/:id`, `/customer/returns` | Zero-UUID shop discovery, category/city search, storefront & product details, live shared cart, consumer checkout (`UPI` / `CASH` / `STORE_CREDIT` / split), order tracking + handover OTP preview, eligible-order returns | **Warm Ivory** top/bottom nav; hides internal hashes, sequence IDs, and POS clutter |
| **Shopkeeper** | `/shop`, `/shop/catalog`, `/shop/inventory`, `/shop/transactions/:id`, `/shop/payments`, `/shop/procurement`, `/shop/suppliers`, `/shop/logistics`, `/shop/returns`, `/shop/analytics`, `/shop/settings` | Multi-shop console, low-stock alerts, **Geniffy daily workflow memory/continuation**, **auto-recalled GRN discrepancy alerts on Draft POs** (`Apply Follow-Up Note`, `Correct`, `Forget`), Hinglish/image product resolution, event-sourced stock counts, full transaction workbench (Ed25519 attestations, packing proof, split payment capture, commit), procurement GRNs, route optimization, analytics, **per-customer `geniffy_consent` & live Geniffy status panel** | **Charcoal Architectural Console** built for dense, fast operational control |
| **Supplier** | `/supplier`, `/supplier/orders`, `/supplier/shipments`, `/supplier/invoices`, `/supplier/payments` | Purchase order queue (`Accept` / `Dispatch`), 11-state shipment transitions, PDF/JSON/text invoice ingestion (human-confirmed OCR), invoice settlement tracking | Clean operational rail auto-linked to assigned partner shops |
| **Delivery Agent** | `/delivery`, `/delivery/tasks/:id`, `/delivery/routes`, `/delivery/history` | Active assigned deliveries with item picking lists, consent-based GPS location updates, delivery proof photo capture, **6-digit customer OTP handover confirmation**, completed history | Mobile-first field terminal optimized for one-handed delivery updates |

---

## Geniffy Core Features

PostgreSQL remains the authoritative system of record for inventory, orders, and payments (no competing vector/memory database). **Geniffy** (`AsyncGeniffy` Python SDK) is KSHAN's sole persistent memory layer:

- **What:** Gives every shop, supplier, consented customer, and workflow persistent, searchable, editable long-term memory across refreshes, logouts, browsers, and restarts.
- **How:** Scrubs secrets/OTPs → saves real operational events into isolated `AsyncGeniffy` spaces → stores only metadata pointers in PostgreSQL (`geniffy_memory_refs`) → auto-recalls briefings (`search_full` + `briefing`) before the next PO or resumed workflow.
- **Why:** SQL holds exact numbers (stock/payments), while Geniffy carries unstructured operational history and follow-up context across sessions so shopkeepers don't start from scratch every day.

```mermaid
flowchart LR
  GRN["Session 1: Commit GRN<br/>with Discrepancy (missing / damaged)"] --> Save["Auto-Save to Geniffy<br/>kshan_supplier_&lt;shop[:8]&gt;_&lt;supplier_id&gt;"]
  Save --> NextPO["Session 2 (Fresh Browser / Incognito)<br/>Select Same Supplier on Draft PO"]
  NextPO --> Recall["Auto-Recall Briefing<br/>GET /shops/:id/suppliers/:id/memory-briefing"]
  Recall --> Action["Apply Follow-Up Note to PO<br/>Inline Correct · Forget"]
```

1. **Automatic GRN Discrepancy Memory (`procurement`)**
   - When a shopkeeper commits a **Goods Receipt (GRN)** with missing, damaged, extra, incorrect, or expired items, KSHAN automatically saves a structured summary to Geniffy (`memories.add`) — no manual note-taking needed.
   - Returns and displays live `geniffy_memory_status` (`saved` / `awaiting_credentials` / `unavailable`), `geniffy_source_id`, and `geniffy_space_name`.
2. **Automatic Pre-PO Supplier Recall & Next-Action Change**
   - Selecting a supplier while drafting the next **Purchase Order** automatically calls `GET /api/v1/shops/{shop_id}/suppliers/{supplier_id}/memory-briefing` (`search_full` + `briefing`).
   - Displays the **Geniffy Auto-Recall** banner (`DISCREPANCY` / `CLEAR` / `OFFLINE`) with a `recommended_action` and a one-click **Apply Follow-Up Note to PO** button that prefills the PO notes across fresh sessions/browsers.
3. **Inline Memory Control (`Correct` & `Forget`)**
   - **Correct:** Edit any inaccurate recalled memory inline (`POST /api/v1/geniffy/memory/correct` → `memories.correct`).
   - **Forget:** Delete a memory source directly from the banner (`DELETE /api/v1/geniffy/memory/{source_id}?shop_id=...` → `sources.delete`).
4. **Cross-Session Daily Shop Workflow Memory (`/shop`)**
   - Save operational notes (`WORKFLOW`, `shop-daily-ops`) and resume work across sessions using `POST /api/v1/geniffy/workflows/continue` right from the dashboard.
5. **Semantic Search, Briefings & Q&A API**
   - `POST /api/v1/geniffy/memory/retrieve` supports `search_full()`, `briefing()`, and optional `ask()` over a shop's isolated memory space.
6. **Strict Shop & Entity Space Isolation**
   - `build_space_name()` creates separate deterministic spaces (`kshan_<scope_type>_<shop_id[:8]>_<scope_id>`) for `SHOP`, `CUSTOMER`, `SUPPLIER`, and `WORKFLOW` scopes — so two shops using the same supplier never see each other's memory.
7. **PostgreSQL Reference Pointer Table**
   - `GeniffyMemoryRef` (`geniffy_memory_refs`) tracks metadata pointers (`space_name`, `external_id`, `source_id`, `geniffy_status`, `consent_verified`, `labels_json`) in PostgreSQL while Geniffy stores the actual semantic memory. Zero competing vector databases.
8. **Privacy, Consent & Secret Scrubbing**
   - Per-customer **`geniffy_consent` opt-in defaults to `False`** and is controlled in `/shop/settings`.
   - `validate_memory_safety()` blocks API keys (`gnf_live_*`), JWTs, `otp`/`pin`/`cvv`/`password`/`upi_pin`/`secret_key`, and `Bearer` tokens before anything leaves the server.
   - `geniffy_api_key` is redacted from backend logs.
9. **Live Status Panel & Explicit Offline Degradation**
   - `GET /api/v1/geniffy/status` (shown in `/shop/settings`) checks `client.me()` and `client.usage()` without leaking the API key.
   - If `GENIFFY_API_KEY` is missing, invalid, or unreachable, KSHAN returns `geniffy_available: false` and shows an explicit `OFFLINE` banner while PostgreSQL keeps stock and payments running safely.
10. **Built With Geniffy (MCP During Development)**
    - During development for Studio1 Buildathon, our coding agent (**Antigravity**) was connected directly to **Geniffy over MCP**, recording persistent project context across sessions (verified via `geniffy.profile`: 13 stored memories including *Studio1 Hackathon*, *KSHAN Phase 1 Repository Audit & Architecture Decisions*, and *KSHAN Implementation Milestones & Technical Decisions*).
    - Key architectural decisions recalled over MCP included keeping PostgreSQL authoritative for stock/payments, isolating Geniffy memory spaces per tenant, and never storing secrets, OTPs, or financial ledgers in Geniffy.

---

## Shared Basket & Two-Party Commit Lifecycle

```mermaid
sequenceDiagram
  autonumber
  actor Customer
  participant App as KSHAN Web / WS
  participant API as FastAPI Transaction Engine
  participant DB as PostgreSQL Ledger
  actor Shopkeeper

  Customer->>API: Browse /api/v1/shops/discover & Add Item
  API->>DB: Reserve inventory & create basket v1
  API-->>App: Broadcast WS seq #1 (ITEM_ADDED)

  Shopkeeper->>API: Review basket, apply discount & Approve v1
  API->>DB: Compute canonical SHA-256 basket digest
  API-->>App: Broadcast WS seq #2 (APPROVED)

  Customer->>API: Sign canonical digest (/attest party=CUSTOMER, Ed25519 key)
  Shopkeeper->>API: Sign canonical digest (/attest party=SHOPKEEPER, distinct device)
  Customer->>API: Initiate Payment (UPI / Cash / Store Credit / Split)
  API->>DB: Record Payment (status=PENDING until confirmed)

  Shopkeeper->>API: Confirm Cash / Authoritative UPI Webhook Settled
  Shopkeeper->>API: Commit Transaction (Idempotency-Key + expected_version)
  API->>DB: Deduct reserved stock once & set state=COMMITTED
  API-->>Customer: Authoritative Receipt + Handover OTP (if Delivery)
```

---

## Design Language & 3D Digital Twin

KSHAN rejects generic dark-neon SaaS dashboards in favor of an **architectural exhibition maquette** palette:

| Token | Hex | Role |
| :--- | :--- | :--- |
| Warm Ivory | `#F3F0E8` | Primary architectural paper & customer surface |
| Charcoal | `#20211F` | Shopkeeper console rail, structural typography, borders |
| Deep Graphite | `#30312E` | Secondary editorial copy & road geometry |
| Muted Cobalt | `#526B91` | Supply routes, verification cues, analytical focus |
| Oxidised Orange | `#C56C45` | Storefront accents, primary CTAs, stock/exception highlights |
| Muted Sage | `#89947D` | Confirmed settlements, verified attestations, healthy stock |
| Warm Grey | `#B9B5AB` | Hairline rules, structural dividers |

- **Typography:** `Fraunces` (editorial display headlines) · `Plus Jakarta Sans` (operational UI) · `JetBrains Mono` (ledgers, quantities, digests).
- **3D Scene (`frontend/src/scenes/` & `frontend/blender/`):** 12 custom architectural GLB assets generated via `blender/build_district_assets.py`, warm studio lighting, soft shadows, animated delivery vehicles along supply/delivery splines, GSAP ScrollTrigger camera choreography across 6 narrative sections, and an automatic 2D SVG architectural plan fallback (`DistrictFallbackView.tsx`).

---

## Repository Structure

```text
Geniffy project/
├── .github/
│   └── kshan-banner.svg               # Animated SVG architectural banner
├── backend/
│   ├── app/
│   │   ├── core/                      # Config, async SQLAlchemy DB, JWT security, RBAC permissions, outbox/errors
│   │   ├── migrations/                # Alembic migrations (e9bf55551e59 -> ce3f74d14e93)
│   │   ├── modules/
│   │   │   ├── auth/                  # Register, login, OTP, rotating refresh device sessions
│   │   │   ├── shops/                 # Accessible workspace resolver, public shop discovery, storefronts, members
│   │   │   ├── products/              # Catalog CRUD, Hinglish aliases, TF-IDF resolution & image hooks
│   │   │   ├── inventory/             # Event-sourced balances, stock movements, discrepancies, counts
│   │   │   ├── transactions/          # Versioned shared baskets, two-party attestations, WebSocket sync, offline replay
│   │   │   ├── payments/              # Split payments (UPI/CASH/STORE_CREDIT), webhooks, reconciliation, refunds
│   │   │   ├── procurement/           # Suppliers, POs, 11-state shipments, invoice OCR, Goods Receipts (GRNs)
│   │   │   ├── logistics/             # Delivery orders, rider assignments, GPS telemetry, 2-opt routes, OTP handover
│   │   │   ├── returns/               # Customer returns, physical condition inspection, restock/refund settlement
│   │   │   ├── analytics/             # Revenue, margin, reorder queues, demand predictions
│   │   │   └── geniffy/               # AsyncGeniffy adapter, secret scrubbing, consent checks, routes, GeniffyMemoryRef model
│   │   └── tests/                     # Pytest integration suite (18 tests)
│   ├── scripts/
│   │   ├── seed_data.py               # Idempotent multi-shop, multi-role demo data seeder
│   │   ├── demo_all_scenarios.py      # Reproducible end-to-end API demo runner
│   │   └── backup_and_verify.py
│   ├── Dockerfile
│   └── docker-compose.yml
└── frontend/
    ├── blender/                       # Blender 4.3 Python script generating district GLB models
    ├── e2e/                           # Playwright multi-device desktop & mobile E2E specs
    ├── public/models/                 # Optimized .glb assets for React Three Fiber
    ├── src/
    │   ├── app/                       # Router guards & role-separated AppShell layouts
    │   ├── components/                # Architectural primitives, offline indicators, NoShopNotice
    │   ├── features/
    │   │   ├── customer/              # CustomerCart, CustomerCheckout, CustomerOrderDetails
    │   │   └── transactions/          # ShopkeeperTransactionWorkbench
    │   ├── hooks/                     # useShopWorkspace, useTransactionSync, useNetworkStatus
    │   ├── pages/                     # Landing, Auth (with Demo Quick-Fill), Customer, Shop, Supplier, Delivery
    │   ├── scenes/                    # 3D district canvas, camera choreography, SVG fallback
    │   └── services/                  # Typed REST client, WS client, IndexedDB offline store (kshanDb)
    ├── playwright.config.ts
    └── vite.config.ts
```

---

## Quick Start (Local Setup & Demo Data)

### Prerequisites
- **Python 3.11+**
- **Node.js 20+** and `npm`
- **PostgreSQL** *(or SQLite for isolated tests)*

### 1. Backend Setup
```powershell
cd backend
cp .env.example .env
pip install -e ".[dev]"

# Apply database migrations
python -m alembic upgrade head

# (Recommended) Seed rich multi-shop, multi-role demo data
python scripts/seed_data.py

# Start FastAPI server on port 8000
python -m uvicorn app.main:app --reload --port 8000
```
API docs are available at `http://127.0.0.1:8000/docs`.

### 2. Frontend Setup
```powershell
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open **`http://localhost:3000`** (`vite.config.ts` proxies `/api` and `/health` to `http://127.0.0.1:8000`).

### 3. Seeded Demo Accounts
Click any of the **Seeded Demo Accounts** buttons on `/auth/login` (or sign in manually) after running `seed_data.py`:

| Role | Phone | Password | Included Demo Data |
| :--- | :--- | :--- | :--- |
| **Shopkeeper** | `+919900000001` | `KshanOwner123!` | Owns **5 Bengaluru shops** (Kirana, Hardware, Stationery, Clothing, Electronics), low-stock alerts, active shared cart, committed & historical orders, POs, return request |
| **Customer** | `+919900000002` | `KshanCust123!` | Discovers all 5 shops without UUIDs, active open cart (`₹395`), committed delivery receipt (OTP `123456`), completed pickup order, open return request |
| **Delivery Agent** | `+919900000003` | `KshanRider123!` | Assigned active delivery (`42 Indiranagar`, OTP `123456`) + completed historical delivery (`DELIVERED`) |
| **Supplier** | `+919900000099` | `KshanSupp123!` | `Metro Cash & Carry` linked to `DRAFT` / `APPROVED` / `DISPATCHED` POs & `PACKED` / `IN_TRANSIT` shipments |

*(Note: When testing `otp_dev_mode=true`, the dev OTP code is `123456`.)*

---

## Verification & Test Suite

- **Backend Integration Tests (`backend/`):**
  ```powershell
  python -m pytest -q
  ```
- **Geniffy Memory Persistence Proof (`backend/`):**
  ```powershell
  python -m pytest app/tests/test_geniffy_persistence.py -v
  ```
  *(Verifies auto-save on GRN discrepancy, fresh-session auto-recall, shop isolation, `Correct`, `Forget`, and offline degradation via an in-memory HTTP transport; also executes a live `status()` check when `GENIFFY_API_KEY` is set.)*
- **Frontend Unit Tests (`frontend/`):**
  ```powershell
  npx vitest run
  ```
- **Frontend Typecheck & Production PWA Build (`frontend/`):**
  ```powershell
  npm run build
  ```
- **Playwright End-to-End Tests (`frontend/`):**
  ```powershell
  npm run test:e2e
  ```

---

## Deployment Guide

Keep `frontend/` and `backend/` on the same `main` branch (monorepo) and deploy each service using its directory root:

1. **Backend + PostgreSQL (Render / Railway / Docker):**
   - Set **Root Directory** to `backend`.
   - Start Command: `python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Configure `APP_ENV=production`, `DATABASE_URL` (`postgresql+asyncpg://...`), `DATABASE_SYNC_URL`, strong `JWT_SECRET_KEY` & `ATTESTATION_HMAC_SECRET`, `GENIFFY_API_KEY` *(plus optional `GENIFFY_BASE_URL`, `GENIFFY_REGION`, `GENIFFY_TIMEOUT_SECONDS`, `GENIFFY_ENABLED`)*, and `CORS_ORIGINS=["https://your-frontend.vercel.app"]`.
2. **Frontend PWA (Vercel / Netlify):**
   - Set **Root Directory** to `frontend`.
   - Build Command: `npm run build` · Output Directory: `dist`.
   - Set `VITE_API_BASE_URL=https://your-backend.onrender.com` and add a SPA fallback rewrite (`/* -> /index.html`).
