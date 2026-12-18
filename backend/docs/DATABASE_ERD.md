# KSHAN Relational Database Schema & ER Diagram

```mermaid
erDiagram
    users ||--o{ device_sessions : "has"
    users ||--o{ shops : "owns"
    shops ||--o{ shop_memberships : "has"
    users ||--o{ shop_memberships : "belongs_to"
    shops ||--o{ customer_profiles : "registers"
    shops ||--o{ products : "stocks"
    products ||--o{ product_aliases : "named_by"
    products ||--|| inventory_balances : "tracks"
    products ||--o{ stock_movements : "ledger"

    shops ||--o{ transactions : "processes"
    transactions ||--o{ transaction_items : "contains"
    transactions ||--o{ transaction_versions : "versions"
    transactions ||--o{ transaction_attestations : "attested_by"
    transactions ||--o{ transaction_events : "emits"
    transactions ||--o{ transaction_participants : "joins"
    transactions ||--o{ offline_operation_logs : "reconciles"
    transactions ||--o{ camera_evidences : "verifies"

    transactions ||--o{ payments : "settled_by"
    payments ||--o{ payment_components : "splits"
    payments ||--o{ refunds : "reverses"

    shops ||--o{ suppliers : "sources_from"
    suppliers ||--o{ purchase_orders : "fulfills"
    purchase_orders ||--o{ purchase_order_items : "lines"
    purchase_orders ||--o{ shipments : "ships_via"
    purchase_orders ||--o{ goods_receipts : "received_via"
    goods_receipts ||--o{ goods_receipt_items : "inspects"
    shops ||--o{ supplier_invoices : "ingests"

    transactions ||--o{ delivery_orders : "delivers"
    delivery_agents ||--o{ delivery_orders : "assigned_to"
    delivery_orders ||--o{ delivery_location_logs : "active_gps"

    transactions ||--o{ return_requests : "reverses"
    return_requests ||--o{ return_items : "inspects"

    shops ||--o{ geniffy_memory_refs : "pointers"
    shops ||--o{ outbox_events : "queues"
    shops ||--o{ audit_logs : "audits"
```

## Migration Verification
Run Alembic migrations against an empty PostgreSQL database:
```bash
alembic upgrade head
```
Initial revision: `app/migrations/versions/e9bf55551e59_initial_kshan_schema.py`.
