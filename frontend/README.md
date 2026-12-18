# KSHAN Frontend — A Living Commercial District

Architectural 3D retail operating system uniting Shopkeepers, Customers, Suppliers, and Delivery Partners over the existing KSHAN FastAPI backend.

## Architecture Overview

- **Design System**: Warm Ivory (`#F3F0E8`), Charcoal (`#20211F`), Deep Graphite (`#30312E`), Muted Cobalt (`#526B91`), Oxidised Orange (`#C56C45`), Muted Sage (`#89947D`), Warm Grey (`#B9B5AB`). Editorial `Fraunces` display typography paired with `Plus Jakarta Sans` UI text and `JetBrains Mono` numerical ledgers.
- **3D Commercial District (`src/scenes/`, `blender/`)**:
  - 12 architectural maquette GLB assets generated via Blender 4.3 (`blender/build_district_assets.py`) in `public/models/`.
  - React Three Fiber + Three.js scene with warm studio lighting, soft shadows, animated delivery vehicles & supply/delivery curves, and GSAP + ScrollTrigger camera choreography across 6 narrative stages.
  - Adaptive DPR/shadow scaling for smartphones and an interactive 2D SVG architectural plan fallback when WebGL is unavailable.
- **Backend Integration (`src/services/api/`, `src/services/websocket/`)**:
  - Central typed API client with Bearer JWT injection, single-flight refresh token rotation, `Idempotency-Key` headers, and structured error mapping.
  - Authenticated WebSocket client (`WS /api/v1/ws/transactions/{id}`) with `last_seq` missed-event replay and exponential backoff reconnection.
  - Role-separated transaction interfaces (`ShopkeeperTransactionWorkbench`, `CustomerCart`, `CustomerCheckout`, `CustomerOrderDetails`) backed by `useTransactionSync`, automatic workspace resolution (`/api/v1/shops/accessible`), public shop discovery (`/api/v1/shops/discover`), and paginated history endpoints across Shopkeeper, Customer, Supplier, and Delivery Agent views.
- **Offline & PWA (`src/services/storage/kshanDb.ts`, `vite.config.ts`)**:
  - IndexedDB caching for shops, permitted product catalogues, local workspace UUID index, and idempotent offline transaction operation queue (`/transactions/{id}/sync-offline`).

## Setup & Development

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Start the KSHAN FastAPI backend on port `8000` (see `../backend/README.md`).
4. Start the frontend dev server on port `3000`:
   ```bash
   npm run dev
   ```

## Regenerating Blender 3D Assets

With Blender 4.3 installed:
```powershell
& "C:\Program Files\Blender Foundation\Blender 4.3\blender.exe" --background --python blender/build_district_assets.py
```

## Verification Commands

- Typecheck & production build: `npm run build`
- Unit & component tests (Vitest): `npm test`
- End-to-end tests (Playwright): `npm run test:e2e`
