# KSHAN API Usage Examples

Interactive OpenAPI documentation is available at `/docs` (Swagger UI) and `/openapi.json` once the server is running.

## 1. Authentication (OTP + JWT)
```bash
# Send OTP (dev sandbox mode returns dev_otp_preview)
curl -X POST http://localhost:8000/api/v1/auth/send-otp \
  -H "Content-Type: application/json" \
  -d '{"phone": "+919900000001", "purpose": "login"}'

# Verify OTP & obtain access/refresh tokens
curl -X POST http://localhost:8000/api/v1/auth/verify-otp \
  -H "Content-Type: application/json" \
  -d '{"phone": "+919900000001", "otp_code": "123456", "purpose": "login", "device_id": "shopkeeper-phone"}'
```

## 2. Product Resolution (Spoken / Barcode / Image)
```bash
curl -X POST http://localhost:8000/api/v1/products/resolve \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"shop_id": "<SHOP_UUID>", "spoken_text": "do kilo basmati chawal dena"}'
```

## 3. Versioned Transaction + Two-Party Attestation + Split Payment + Commit
```bash
# Create transaction
curl -X POST http://localhost:8000/api/v1/transactions \
  -H "Authorization: Bearer $CUST_TOKEN" \
  -H "Idempotency-Key: tx-create-001" \
  -H "Content-Type: application/json" \
  -d '{"shop_id": "<SHOP_UUID>", "items": [{"product_id": "<PROD_UUID>", "quantity": "2.000"}]}'

# Approve (Shopkeeper) & Attest (Customer + Shopkeeper)
curl -X POST http://localhost:8000/api/v1/transactions/<TX_UUID>/approve \
  -H "Authorization: Bearer $OWNER_TOKEN" -H "Content-Type: application/json" -d '{"expected_version": 1}'

curl -X POST http://localhost:8000/api/v1/transactions/<TX_UUID>/attest \
  -H "Authorization: Bearer $CUST_TOKEN" -H "Content-Type: application/json" \
  -d '{"basket_version": 1, "party": "CUSTOMER", "device_id": "cust-phone"}'

curl -X POST http://localhost:8000/api/v1/transactions/<TX_UUID>/attest \
  -H "Authorization: Bearer $OWNER_TOKEN" -H "Content-Type: application/json" \
  -d '{"basket_version": 1, "party": "SHOPKEEPER", "device_id": "owner-phone"}'

# Commit
curl -X POST http://localhost:8000/api/v1/transactions/<TX_UUID>/commit \
  -H "Authorization: Bearer $OWNER_TOKEN" -H "Idempotency-Key: tx-commit-001" \
  -H "Content-Type: application/json" -d '{"expected_version": 1}'
```

## 4. Geniffy Persistent Memory (Cross-Session Continuity)
```bash
# Session 1: Save operational workflow context
curl -X POST http://localhost:8000/api/v1/geniffy/memory \
  -H "Authorization: Bearer $OWNER_TOKEN" -H "Content-Type: application/json" \
  -d '{
    "shop_id": "<SHOP_UUID>",
    "scope_type": "WORKFLOW",
    "scope_id": "friday-restock",
    "title": "Friday Basmati Restock",
    "text": "Order 50kg Basmati from Metro Wholesale before Friday 10 AM."
  }'

# Session 2: Independent retrieval and workflow continuation
curl -X POST http://localhost:8000/api/v1/geniffy/workflows/continue \
  -H "Authorization: Bearer $OWNER_TOKEN" -H "Content-Type: application/json" \
  -d '{
    "shop_id": "<SHOP_UUID>",
    "workflow_id": "friday-restock",
    "query": "Basmati restock Metro Wholesale"
  }'
```
