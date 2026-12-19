export type UserRole =
  | 'CUSTOMER'
  | 'SHOP_OWNER'
  | 'SHOP_STAFF'
  | 'SUPPLIER'
  | 'DELIVERY_AGENT'
  | 'PLATFORM_ADMIN';

export type ShopCategory =
  | 'GROCERY_KIRANA'
  | 'CLOTHING'
  | 'ELECTRONICS'
  | 'HARDWARE'
  | 'STATIONERY'
  | 'PHARMACY'
  | 'GENERAL';

export type TransactionState =
  | 'CREATED'
  | 'ACTIVE'
  | 'VALIDATING'
  | 'APPROVED'
  | 'PAYMENT_PENDING'
  | 'PARTIALLY_PAID'
  | 'PAID'
  | 'COMMITTED'
  | 'CANCELLED'
  | 'PAYMENT_FAILED'
  | 'REFUND_PENDING'
  | 'REFUNDED'
  | 'RETURNED'
  | 'EXCHANGED'
  | 'EXCEPTION';

export type PaymentMethod = 'UPI' | 'CASH' | 'STORE_CREDIT';

export type PaymentStatus =
  | 'INITIATED'
  | 'PENDING'
  | 'PARTIALLY_PAID'
  | 'SETTLED'
  | 'FAILED'
  | 'REFUNDED';

export type ComponentStatus =
  | 'PENDING'
  | 'AUTHORIZED'
  | 'CAPTURED'
  | 'FAILED'
  | 'CANCELLED'
  | 'REFUNDED';

export type PurchaseOrderStatus =
  | 'DRAFT'
  | 'SUBMITTED'
  | 'APPROVED'
  | 'DISPATCHED'
  | 'PARTIALLY_RECEIVED'
  | 'RECEIVED'
  | 'CANCELLED';

export type ShipmentStatus =
  | 'DRAFT'
  | 'CONFIRMED'
  | 'PACKED'
  | 'DISPATCHED'
  | 'IN_TRANSIT'
  | 'ARRIVED'
  | 'RECEIVING'
  | 'PARTIALLY_RECEIVED'
  | 'RECEIVED'
  | 'DISCREPANCY'
  | 'CANCELLED';

export type DeliveryStatus =
  | 'CREATED'
  | 'PICKING'
  | 'PACKED'
  | 'READY_FOR_DISPATCH'
  | 'ASSIGNED'
  | 'ACCEPTED'
  | 'PICKED_UP'
  | 'IN_TRANSIT'
  | 'ARRIVED'
  | 'DELIVERED'
  | 'FAILED'
  | 'CANCELLED';

export type ReturnType =
  | 'FULL_RETURN'
  | 'PARTIAL_RETURN'
  | 'EXCHANGE'
  | 'SUPPLIER_RETURN';

export type ReturnStatus =
  | 'REQUESTED'
  | 'APPROVED'
  | 'PICKUP_SCHEDULED'
  | 'PICKED_UP'
  | 'INSPECTED'
  | 'COMPLETED'
  | 'REJECTED';

export type ItemCondition = 'RESELLABLE' | 'DAMAGED' | 'EXPIRED' | 'DEFECTIVE';

export type MovementType =
  | 'INTAKE'
  | 'SUPPLIER_RECEIPT'
  | 'SALE_DEDUCTION'
  | 'RESERVATION'
  | 'RELEASE'
  | 'TRANSFER'
  | 'DAMAGED'
  | 'EXPIRED'
  | 'WASTAGE'
  | 'RETURN_RESTOCK'
  | 'ADJUSTMENT'
  | 'STOCK_COUNT'
  | 'REVERSAL';

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
    request_id?: string | null;
  };
}

export interface UserRead {
  id: string;
  phone: string;
  full_name: string;
  email: string | null;
  global_role: UserRole;
  phone_verified: boolean;
  is_active: boolean;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_at: string;
  session_id: string;
  user: UserRead;
}

export interface SendOtpResponse {
  challenge_id: string;
  phone: string;
  purpose: string;
  provider: string;
  expires_at: string;
  dev_mode: boolean;
  dev_otp_preview: string | null;
}

export interface DeviceSessionRead {
  id: string;
  device_id: string;
  device_name: string;
  platform: string;
  last_seen_at: string;
  expires_at: string;
  revoked_at: string | null;
  revocation_reason: string | null;
}

export interface ShopRead {
  id: string;
  name: string;
  category: ShopCategory;
  owner_id: string;
  phone: string;
  address: string;
  city: string;
  latitude: number | null;
  longitude: number | null;
  gstin: string | null;
  currency: string;
  allow_negative_stock: boolean;
  default_credit_limit: string;
  pharmacy_license_no: string | null;
  is_active: boolean;
  settings_json: Record<string, unknown>;
}

export interface PublicShopRead {
  id: string;
  name: string;
  category: ShopCategory;
  address: string;
  city: string;
  latitude: number | null;
  longitude: number | null;
  currency: string;
  is_active: boolean;
}

export interface PublicShopListResponse {
  items: PublicShopRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface AccessibleShopItem {
  shop_id: string;
  name: string;
  category: ShopCategory;
  city: string;
  address: string;
  currency: string;
  is_active: boolean;
  role: UserRole;
}

export interface AccessibleShopsResponse {
  items: AccessibleShopItem[];
  total: number;
}

export interface ShopCreatePayload {
  name: string;
  category: ShopCategory;
  phone: string;
  address?: string;
  city?: string;
  latitude?: number | null;
  longitude?: number | null;
  gstin?: string | null;
  currency?: string;
  allow_negative_stock?: boolean;
  default_credit_limit?: string;
  pharmacy_license_no?: string | null;
  settings_json?: Record<string, unknown>;
}

export interface ShopMemberRead {
  id: string;
  shop_id: string;
  user_id: string;
  role: UserRole;
  is_active: boolean;
  permissions_json: Record<string, unknown>;
}

export interface CustomerProfileRead {
  id: string;
  shop_id: string;
  user_id: string | null;
  name: string;
  phone: string;
  address: string;
  credit_limit: string;
  credit_balance: string;
  store_credit_approved: boolean;
  geniffy_consent: boolean;
  notes: string | null;
}

export interface ProductAliasRead {
  id: string;
  alias_text: string;
  language: string;
  source: string;
}

export interface ProductRead {
  id: string;
  shop_id: string;
  name: string;
  description: string;
  brand: string | null;
  category: string;
  sku: string | null;
  barcode: string | null;
  qr_code: string | null;
  variant_info: Record<string, unknown>;
  unit: string;
  base_unit: string;
  unit_conversion_factor: string;
  is_loose: boolean;
  selling_price: string;
  purchase_cost: string;
  tax_rate: string;
  tax_classification: string;
  expiry_date: string | null;
  is_active: boolean;
  image_urls: string[];
  metadata_json: Record<string, unknown>;
  aliases: ProductAliasRead[];
}

export interface ProductListResponse {
  items: ProductRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface PublicProductRead {
  id: string;
  shop_id: string;
  name: string;
  description: string;
  brand: string | null;
  category: string;
  unit: string;
  base_unit: string;
  is_loose: boolean;
  selling_price: string;
  tax_rate: string;
  image_urls: string[];
  aliases: ProductAliasRead[];
  in_stock: boolean;
}

export interface PublicProductListResponse {
  items: PublicProductRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface TransactionListResponse {
  items: TransactionRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface CustomerOrderSummaryRead {
  id: string;
  shop_id: string;
  shop_name: string;
  state: TransactionState;
  fulfillment_type: 'PICKUP' | 'DELIVERY' | 'IN_STORE';
  delivery_address: string | null;
  subtotal_amount: string;
  tax_amount: string;
  discount_amount: string;
  total_amount: string;
  currency: string;
  created_at: string;
  committed_at: string | null;
  cancelled_at: string | null;
  payment_status: string | null;
  delivery_id: string | null;
  delivery_status: string | null;
  estimated_arrival_at: string | null;
  delivery_otp_preview: string | null;
  items: TransactionItemRead[];
}

export interface CustomerOrderListResponse {
  items: CustomerOrderSummaryRead[];
  total: number;
  limit: number;
  offset: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface ProductCandidate {
  product_id: string;
  name: string;
  brand: string | null;
  category: string;
  unit: string;
  selling_price: string;
  confidence: number;
  evidence: string[];
  matched_alias: string | null;
}

export interface ProductResolveResponse {
  shop_id: string;
  normalized_query: string;
  parsed_quantity: number | null;
  parsed_unit: string | null;
  resolution_status: string;
  requires_confirmation: boolean;
  auto_selected_product_id: string | null;
  confidence_threshold: number;
  model_version: string;
  candidates: ProductCandidate[];
  metadata: Record<string, unknown>;
}

export interface InventoryBalanceRead {
  id: string;
  shop_id: string;
  product_id: string;
  on_hand_qty: string;
  reserved_qty: string;
  available_qty: string;
  damaged_qty: string;
  incoming_qty: string;
  reorder_threshold: string;
  last_verified_at: string | null;
  unverified_movements_count: number;
}

export interface StockMovementRead {
  id: string;
  shop_id: string;
  product_id: string;
  quantity: string;
  unit: string;
  base_quantity: string;
  movement_type: MovementType;
  source_event: string;
  actor_id: string | null;
  reference_type: string | null;
  reference_id: string | null;
  reversal_of_id: string | null;
  confidence_flag: string;
  notes: string | null;
  created_at: string;
}

export interface StockConfidenceRead {
  product_id: string;
  shop_id: string;
  on_hand_qty: string;
  available_qty: string;
  confidence_score: number;
  confidence_category: string;
  evidence: string[];
  uncertainty_reasons: string[];
  recommended_action: string;
}

export interface TransactionItemRead {
  id: string;
  product_id: string;
  product_name_snapshot: string;
  unit_snapshot: string;
  quantity: string;
  unit_price: string;
  tax_rate: string;
  discount_amount: string;
  line_total: string;
  reserved_qty: string;
}

export interface TransactionAttestationRead {
  id: string;
  basket_version: number;
  party: 'CUSTOMER' | 'SHOPKEEPER';
  actor_id: string;
  session_id: string | null;
  device_id: string;
  confirmation_method: string;
  canonical_digest: string;
  client_signature: string | null;
  key_verified: boolean;
  server_signature: string;
  attested_at: string;
}

export interface AttestationChallengeRead {
  transaction_id: string;
  basket_version: number;
  canonical_digest: string;
  total_amount: string;
  currency: string;
}

export interface TransactionRead {
  id: string;
  shop_id: string;
  customer_id: string | null;
  customer_user_id: string | null;
  state: TransactionState;
  current_version: number;
  fulfillment_type: 'PICKUP' | 'DELIVERY' | 'IN_STORE';
  delivery_address: string | null;
  subtotal_amount: string;
  tax_amount: string;
  discount_amount: string;
  total_amount: string;
  currency: string;
  last_event_seq: number;
  expires_at: string;
  approved_at: string | null;
  approved_version: number | null;
  committed_at: string | null;
  cancelled_at: string | null;
  items: TransactionItemRead[];
  attestations: TransactionAttestationRead[];
}

export interface TransactionEventRead {
  id: string;
  transaction_id: string;
  seq_num: number;
  event_type: string;
  actor_id: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
}

export interface OfflineSyncResponse {
  transaction: TransactionRead;
  results: Array<{
    operation_id: string;
    sequence_num: number;
    status: 'APPLIED' | 'DUPLICATE' | 'CONFLICT' | string;
    detail: string;
  }>;
}

export interface PackingVerificationResponse {
  evidence_id: string;
  transaction_id: string;
  model_version: string;
  confidence: number;
  processing_status: string;
  requires_manual_confirmation: boolean;
  verification_result: {
    matched_product_ids: string[];
    missing_product_ids: string[];
    unexpected_product_ids: string[];
    disclaimer: string;
  };
}

export interface PaymentComponentRead {
  id: string;
  method: PaymentMethod;
  amount: string;
  status: ComponentStatus;
  provider: string;
  provider_ref: string | null;
  upi_intent_uri: string | null;
  evidence_json: Record<string, unknown>;
  settled_at: string | null;
}

export interface PaymentRead {
  id: string;
  shop_id: string;
  transaction_id: string;
  total_due: string;
  settled_amount: string;
  currency: string;
  status: PaymentStatus;
  reconciled_at: string | null;
  components: PaymentComponentRead[];
}

export interface RefundRead {
  id: string;
  shop_id: string;
  payment_id: string;
  payment_component_id: string | null;
  transaction_id: string;
  amount: string;
  reason: string;
  status: string;
  provider_refund_ref: string | null;
}

export interface SupplierRead {
  id: string;
  shop_id: string;
  name: string;
  phone: string;
  email: string | null;
  address: string;
  payment_terms: string;
  reliability_score: number;
  on_time_deliveries: number;
  total_deliveries: number;
  is_active: boolean;
}

export interface POItemRead {
  id: string;
  product_id: string;
  ordered_qty: string;
  received_qty: string;
  unit: string;
  unit_cost: string;
}

export interface PurchaseOrderRead {
  id: string;
  shop_id: string;
  supplier_id: string;
  version: number;
  status: PurchaseOrderStatus;
  expected_arrival_at: string | null;
  total_amount: string;
  notes: string | null;
  items: POItemRead[];
}

export interface ShipmentRead {
  id: string;
  shop_id: string;
  supplier_id: string;
  purchase_order_id: string;
  origin: string;
  destination: string;
  items_json: Array<Record<string, unknown>>;
  expected_arrival_at: string | null;
  status: ShipmentStatus;
  delivery_person_id: string | null;
  location_events_json: Array<Record<string, unknown>>;
}

export interface SupplierInvoiceRead {
  id: string;
  shop_id: string;
  supplier_id: string | null;
  purchase_order_id: string | null;
  invoice_number: string | null;
  invoice_date: string | null;
  supplier_name_extracted: string | null;
  total_amount: string | null;
  tax_amount: string | null;
  discount_amount: string | null;
  extracted_lines_json: Array<Record<string, unknown>>;
  ocr_engine: string;
  confidence: number;
  duplicate_detected: boolean;
  status: string;
}

export interface GoodsReceiptItemRead {
  id: string;
  product_id: string;
  po_qty: string;
  invoice_qty: string;
  physically_received_qty: string;
  approved_received_qty: string;
  missing_qty: string;
  extra_qty: string;
  damaged_qty: string;
  incorrect_qty: string;
  expired_qty: string;
}

export interface GoodsReceiptRead {
  id: string;
  shop_id: string;
  purchase_order_id: string;
  shipment_id: string | null;
  supplier_invoice_id: string | null;
  has_discrepancy: boolean;
  notes: string | null;
  received_at: string;
  items: GoodsReceiptItemRead[];
  geniffy_memory_status?: string | null;
  geniffy_source_id?: string | null;
  geniffy_space_name?: string | null;
}

export interface SupplierMemoryEntry {
  id: number;
  text: string;
  kind?: string;
  about?: string | null;
  said_at?: string | null;
  source_id?: string | null;
}

export interface SupplierMemoryBriefingResponse {
  shop_id: string;
  supplier_id: string;
  supplier_name: string;
  space_name: string;
  geniffy_available: boolean;
  status: string;
  has_prior_discrepancies: boolean;
  briefing: string | null;
  recommended_action: string;
  suggested_po_note: string | null;
  memories: SupplierMemoryEntry[];
}

export interface DeliveryAgentRead {
  id: string;
  user_id: string;
  shop_id: string;
  vehicle_type: string;
  capacity_kg: number;
  is_available: boolean;
  active_load: number;
  max_concurrent_orders: number;
  current_lat: number | null;
  current_lng: number | null;
}

export interface DeliveryOrderRead {
  id: string;
  shop_id: string;
  transaction_id: string;
  customer_user_id: string | null;
  assigned_agent_id: string | null;
  status: DeliveryStatus;
  delivery_address: string;
  destination_lat: number | null;
  destination_lng: number | null;
  estimated_arrival_at: string | null;
  picking_list_json: Array<{
    product_id: string;
    name: string;
    quantity: string;
    unit: string;
    picked: boolean;
  }>;
  packing_verified: boolean;
  attempts_count: number;
  failure_reason: string | null;
  otp_verified_at: string | null;
  proof_storage_key: string | null;
  completed_at: string | null;
  dev_otp_preview?: string | null;
}

export interface DeliveryTrackingRead {
  delivery_id: string;
  status: DeliveryStatus;
  estimated_arrival_at: string | null;
  latest_location: {
    latitude: number;
    longitude: number;
    accuracy_meters: number;
    recorded_at: string;
  } | null;
  otp_verified: boolean;
}

export interface ReturnItemRead {
  id: string;
  original_item_id: string;
  product_id: string;
  quantity: string;
  condition: ItemCondition | null;
  restock_approved: boolean;
  inspection_notes: string | null;
}

export interface ReturnRequestRead {
  id: string;
  shop_id: string;
  original_transaction_id: string;
  return_type: ReturnType;
  status: ReturnStatus;
  reason: string;
  refund_amount: string;
  store_credit_issued: string;
  refund_id: string | null;
  completed_at: string | null;
  items: ReturnItemRead[];
}

export interface ShopAnalyticsSummary {
  shop_id: string;
  generated_at: string;
  sales: {
    daily_revenue: string;
    weekly_revenue: string;
    monthly_revenue: string;
    committed_transactions: number;
    total_transactions: number;
  };
  gross_margin: {
    amount: string;
    margin_pct: number | null;
  };
  top_selling_products: Array<{ product_id: string; name: string; units_sold: number }>;
  slow_moving_products: Array<{ product_id: string; name: string; units_sold: number }>;
  inventory: {
    stock_turnover_ratio: number;
    reorder_requirements: Array<{
      product_id: string;
      name: string;
      available_qty: number;
      reorder_threshold: number;
    }>;
  };
  suppliers: Array<{ supplier_id: string; name: string; reliability_score: number }>;
  delivery_performance: {
    total_deliveries: number;
    delivered: number;
    failed: number;
    success_rate: number;
  };
  risk_metrics: {
    return_rate: number;
    transaction_failure_rate: number;
    payment_reconciliation_discrepancies: number;
  };
}

export interface ShopPredictionsResponse {
  shop_id: string;
  advisory_only: boolean;
  predictions: Array<{
    prediction_type: string;
    product_id?: string;
    product_name?: string;
    delivery_id?: string;
    model_version: string;
    timestamp: string;
    input_window: string;
    confidence: number;
    estimated_days_remaining?: number;
    forecast_7d_demand?: number;
    explanation: string;
    recommendation: string;
  }>;
}
