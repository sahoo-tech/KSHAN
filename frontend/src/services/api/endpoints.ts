import { apiRequest, createIdempotencyKey } from './client';
import type {
  AccessibleShopsResponse,
  AttestationChallengeRead,
  CustomerOrderListResponse,
  CustomerProfileRead,
  DeliveryAgentRead,
  DeliveryOrderRead,
  DeliveryStatus,
  DeliveryTrackingRead,
  DeviceSessionRead,
  GoodsReceiptRead,
  InventoryBalanceRead,
  MovementType,
  OfflineSyncResponse,
  PackingVerificationResponse,
  PaginatedResponse,
  PaymentMethod,
  PaymentRead,
  PaymentStatus,
  ProductAliasRead,
  ProductListResponse,
  ProductRead,
  ProductResolveResponse,
  PublicProductListResponse,
  PublicProductRead,
  PublicShopListResponse,
  PublicShopRead,
  PurchaseOrderRead,
  PurchaseOrderStatus,
  RefundRead,
  ReturnRequestRead,
  ReturnStatus,
  ReturnType,
  ItemCondition,
  SendOtpResponse,
  ShipmentRead,
  ShipmentStatus,
  ShopAnalyticsSummary,
  ShopCategory,
  ShopCreatePayload,
  ShopMemberRead,
  ShopPredictionsResponse,
  ShopRead,
  StockConfidenceRead,
  StockMovementRead,
  SupplierInvoiceRead,
  SupplierMemoryBriefingResponse,
  SupplierRead,
  TokenPairResponse,
  TransactionAttestationRead,
  TransactionEventRead,
  TransactionListResponse,
  TransactionRead,
  TransactionState,
  UserRead,
  UserRole,
} from '@/types/api';

export const healthApi = {
  health: () => apiRequest<{ status: string; service: string; env: string }>('/health', { skipAuth: true }),
  ready: () => apiRequest<Record<string, unknown>>('/health/ready', { skipAuth: true }),
  integrations: () => apiRequest<Record<string, unknown>>('/health/integrations', { skipAuth: true }),
};

export const authApi = {
  register: (payload: {
    phone: string;
    full_name: string;
    email?: string | null;
    password?: string | null;
    role: UserRole;
    device_id: string;
    device_name?: string;
    platform?: string;
  }) => apiRequest<TokenPairResponse>('/api/v1/auth/register', { method: 'POST', body: payload, skipAuth: true }),

  sendOtp: (payload: { phone: string; purpose: 'login' | 'register' | 'verification' }) =>
    apiRequest<SendOtpResponse>('/api/v1/auth/send-otp', { method: 'POST', body: payload, skipAuth: true }),

  verifyOtp: (payload: {
    phone: string;
    otp_code: string;
    purpose: 'login' | 'register' | 'verification';
    device_id: string;
    device_name?: string;
    platform?: string;
  }) => apiRequest<TokenPairResponse>('/api/v1/auth/verify-otp', { method: 'POST', body: payload, skipAuth: true }),

  login: (payload: {
    phone: string;
    password: string;
    device_id: string;
    device_name?: string;
    platform?: string;
  }) => apiRequest<TokenPairResponse>('/api/v1/auth/login', { method: 'POST', body: payload, skipAuth: true }),

  logout: (allSessions = false) =>
    apiRequest<{ revoked_sessions: number }>('/api/v1/auth/logout', {
      method: 'POST',
      body: { all_sessions: allSessions },
    }),

  me: () => apiRequest<UserRead>('/api/v1/auth/me'),
  sessions: () => apiRequest<DeviceSessionRead[]>('/api/v1/auth/sessions'),
  revokeSession: (sessionId: string) =>
    apiRequest<DeviceSessionRead>(`/api/v1/auth/sessions/${sessionId}/revoke`, { method: 'POST' }),
};

export const shopsApi = {
  accessible: () => apiRequest<AccessibleShopsResponse>('/api/v1/shops/accessible'),
  discover: (params?: {
    q?: string;
    category?: ShopCategory;
    city?: string;
    sort?: 'name' | 'newest';
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set('q', params.q);
    if (params?.category) qs.set('category', params.category);
    if (params?.city) qs.set('city', params.city);
    if (params?.sort) qs.set('sort', params.sort);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PublicShopListResponse>(`/api/v1/shops/discover${qstr}`, { skipAuth: true });
  },
  discoverOne: (shopId: string) =>
    apiRequest<PublicShopRead>(`/api/v1/shops/discover/${shopId}`, { skipAuth: true }),
  discoverProducts: (
    shopId: string,
    params?: {
      q?: string;
      category?: string;
      sort?: 'name' | 'price_asc' | 'price_desc';
      limit?: number;
      offset?: number;
    }
  ) => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set('q', params.q);
    if (params?.category) qs.set('category', params.category);
    if (params?.sort) qs.set('sort', params.sort);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PublicProductListResponse>(`/api/v1/shops/discover/${shopId}/products${qstr}`, {
      skipAuth: true,
    });
  },
  discoverProduct: (shopId: string, productId: string) =>
    apiRequest<PublicProductRead>(`/api/v1/shops/discover/${shopId}/products/${productId}`, { skipAuth: true }),
  connectCustomer: (shopId: string) =>
    apiRequest<CustomerProfileRead>(`/api/v1/shops/discover/${shopId}/connect`, { method: 'POST' }),
  create: (payload: ShopCreatePayload) =>
    apiRequest<ShopRead>('/api/v1/shops', { method: 'POST', body: payload }),
  get: (shopId: string) => apiRequest<ShopRead>(`/api/v1/shops/${shopId}`),
  update: (shopId: string, payload: Partial<ShopCreatePayload> & { is_active?: boolean }) =>
    apiRequest<ShopRead>(`/api/v1/shops/${shopId}`, { method: 'PATCH', body: payload }),
  listMembers: (shopId: string) => apiRequest<ShopMemberRead[]>(`/api/v1/shops/${shopId}/members`),
  addMember: (shopId: string, payload: { user_phone: string; role: UserRole }) =>
    apiRequest<ShopMemberRead>(`/api/v1/shops/${shopId}/members`, { method: 'POST', body: payload }),
  listCustomers: (shopId: string) => apiRequest<CustomerProfileRead[]>(`/api/v1/shops/${shopId}/customers`),
  createCustomer: (
    shopId: string,
    payload: {
      name: string;
      phone: string;
      address?: string;
      credit_limit?: string;
      store_credit_approved?: boolean;
      geniffy_consent?: boolean;
      notes?: string | null;
    }
  ) => apiRequest<CustomerProfileRead>(`/api/v1/shops/${shopId}/customers`, { method: 'POST', body: payload }),
};

export const productsApi = {
  list: (
    shopId: string,
    params?: { q?: string; category?: string; active_only?: boolean; limit?: number; offset?: number }
  ) => {
    const qs = new URLSearchParams();
    if (params?.q) qs.set('q', params.q);
    if (params?.category) qs.set('category', params.category);
    if (params?.active_only !== undefined) qs.set('active_only', String(params.active_only));
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<ProductListResponse>(`/api/v1/shops/${shopId}/products${qstr}`);
  },
  create: (
    shopId: string,
    payload: {
      name: string;
      description?: string;
      brand?: string | null;
      category?: string;
      sku?: string | null;
      barcode?: string | null;
      qr_code?: string | null;
      unit?: string;
      is_loose?: boolean;
      selling_price: string;
      purchase_cost?: string;
      tax_rate?: string;
      aliases?: string[];
      initial_stock?: string;
      reorder_threshold?: string;
    }
  ) => apiRequest<ProductRead>(`/api/v1/shops/${shopId}/products`, { method: 'POST', body: payload }),
  update: (shopId: string, productId: string, payload: Record<string, unknown>) =>
    apiRequest<ProductRead>(`/api/v1/shops/${shopId}/products/${productId}`, { method: 'PATCH', body: payload }),
  addAlias: (shopId: string, productId: string, aliasText: string, language = 'en') =>
    apiRequest<ProductAliasRead>(`/api/v1/shops/${shopId}/products/${productId}/aliases`, {
      method: 'POST',
      body: { alias_text: aliasText, language, source: 'manual' },
    }),
  uploadImage: (shopId: string, productId: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiRequest<ProductRead>(`/api/v1/shops/${shopId}/products/${productId}/image`, {
      method: 'POST',
      body: fd,
      isMultipart: true,
    });
  },
  resolve: (payload: {
    shop_id: string;
    barcode?: string;
    qr_code?: string;
    sku?: string;
    query_text?: string;
    spoken_text?: string;
    limit?: number;
  }) => apiRequest<ProductResolveResponse>('/api/v1/products/resolve', { method: 'POST', body: payload }),
  recogniseImage: (shopId: string, file: File, hintText?: string) => {
    const fd = new FormData();
    fd.append('shop_id', shopId);
    if (hintText) fd.append('hint_text', hintText);
    fd.append('file', file);
    return apiRequest<ProductResolveResponse>('/api/v1/products/recognise-image', {
      method: 'POST',
      body: fd,
      isMultipart: true,
    });
  },
};

export const inventoryApi = {
  list: (shopId: string) => apiRequest<InventoryBalanceRead[]>(`/api/v1/shops/${shopId}/inventory`),
  discrepancies: (shopId: string) => apiRequest<InventoryBalanceRead[]>(`/api/v1/inventory/discrepancies?shop_id=${shopId}`),
  confidence: (shopId: string, productId: string) =>
    apiRequest<StockConfidenceRead>(`/api/v1/inventory/${productId}/confidence?shop_id=${shopId}`),
  movements: (shopId: string, productId: string, limit = 50) =>
    apiRequest<StockMovementRead[]>(`/api/v1/inventory/${productId}/movements?shop_id=${shopId}&limit=${limit}`),
  receive: (payload: {
    shop_id: string;
    product_id: string;
    quantity: string;
    unit?: string;
    notes?: string;
    physically_verified?: boolean;
  }) => apiRequest<InventoryBalanceRead>('/api/v1/inventory/receive', { method: 'POST', body: payload }),
  adjust: (payload: {
    shop_id: string;
    product_id: string;
    quantity_delta: string;
    movement_type: MovementType;
    reason: string;
  }) => apiRequest<InventoryBalanceRead>('/api/v1/inventory/adjust', { method: 'POST', body: payload }),
  count: (payload: {
    shop_id: string;
    product_id: string;
    counted_quantity: string;
    notes?: string;
    camera_uncertainty?: boolean;
  }) => apiRequest<InventoryBalanceRead>('/api/v1/inventory/count', { method: 'POST', body: payload }),
};

export const transactionsApi = {
  listByShop: (
    shopId: string,
    params?: {
      state?: TransactionState;
      fulfillment_type?: string;
      sort?: 'newest' | 'oldest' | 'total_desc';
      limit?: number;
      offset?: number;
    }
  ) => {
    const qs = new URLSearchParams();
    if (params?.state) qs.set('state', params.state);
    if (params?.fulfillment_type) qs.set('fulfillment_type', params.fulfillment_type);
    if (params?.sort) qs.set('sort', params.sort);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<TransactionListResponse>(`/api/v1/shops/${shopId}/transactions${qstr}`);
  },
  listCustomerOrders: (params?: {
    shop_id?: string;
    state?: TransactionState;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.shop_id) qs.set('shop_id', params.shop_id);
    if (params?.state) qs.set('state', params.state);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<CustomerOrderListResponse>(`/api/v1/customer/orders${qstr}`);
  },
  create: (
    payload: {
      shop_id: string;
      customer_id?: string | null;
      customer_phone?: string | null;
      fulfillment_type?: 'PICKUP' | 'DELIVERY' | 'IN_STORE';
      delivery_address?: string | null;
      device_id: string;
      party_role: 'CUSTOMER' | 'SHOPKEEPER';
      items: Array<{ product_id: string; quantity: string; discount_amount?: string }>;
    },
    idempotencyKey = createIdempotencyKey('tx-create')
  ) =>
    apiRequest<TransactionRead>('/api/v1/transactions', {
      method: 'POST',
      body: payload,
      idempotencyKey,
    }),
  get: (txId: string) => apiRequest<TransactionRead>(`/api/v1/transactions/${txId}`),
  join: (txId: string, payload: { device_id: string; party_role: 'CUSTOMER' | 'SHOPKEEPER' }) =>
    apiRequest<TransactionRead>(`/api/v1/transactions/${txId}/join`, { method: 'POST', body: payload }),
  addItem: (
    txId: string,
    payload: {
      expected_version: number;
      product_id: string;
      quantity: string;
      discount_amount?: string;
      device_id: string;
      reason?: string;
    },
    idempotencyKey = createIdempotencyKey('tx-add')
  ) =>
    apiRequest<TransactionRead>(`/api/v1/transactions/${txId}/items`, {
      method: 'POST',
      body: payload,
      idempotencyKey,
    }),
  updateItem: (
    txId: string,
    itemId: string,
    payload: {
      expected_version: number;
      quantity: string;
      discount_amount?: string;
      device_id: string;
      reason?: string;
    }
  ) =>
    apiRequest<TransactionRead>(`/api/v1/transactions/${txId}/items/${itemId}`, {
      method: 'PATCH',
      body: payload,
    }),
  approve: (txId: string, payload: { expected_version: number; device_id: string; discount_amount?: string }) =>
    apiRequest<TransactionRead>(`/api/v1/transactions/${txId}/approve`, { method: 'POST', body: payload }),
  attestationChallenge: (txId: string) =>
    apiRequest<AttestationChallengeRead>(`/api/v1/transactions/${txId}/attestation-challenge`),
  attest: (
    txId: string,
    payload: {
      basket_version: number;
      party: 'CUSTOMER' | 'SHOPKEEPER';
      device_id: string;
      confirmation_method?: string;
    }
  ) => apiRequest<TransactionAttestationRead>(`/api/v1/transactions/${txId}/attest`, { method: 'POST', body: payload }),
  commit: (
    txId: string,
    payload: { expected_version: number; device_id: string },
    idempotencyKey = createIdempotencyKey('tx-commit')
  ) =>
    apiRequest<TransactionRead>(`/api/v1/transactions/${txId}/commit`, {
      method: 'POST',
      body: payload,
      idempotencyKey,
    }),
  cancel: (txId: string, payload: { expected_version?: number; reason: string }) =>
    apiRequest<TransactionRead>(`/api/v1/transactions/${txId}/cancel`, { method: 'POST', body: payload }),
  events: (txId: string, sinceSeq = 0) =>
    apiRequest<TransactionEventRead[]>(`/api/v1/transactions/${txId}/events?since_seq=${sinceSeq}`),
  syncOffline: (
    txId: string,
    payload: {
      device_id: string;
      operations: Array<{
        operation_id: string;
        sequence_num: number;
        op_type: 'ADD_ITEM' | 'UPDATE_ITEM' | 'APPROVE' | 'ATTEST';
        expected_version: number;
        payload: Record<string, unknown>;
      }>;
    }
  ) => apiRequest<OfflineSyncResponse>(`/api/v1/transactions/${txId}/sync-offline`, { method: 'POST', body: payload }),
  verifyPacking: (
    txId: string,
    file: File,
    opts?: { observedProductIdsCsv?: string; deviceId?: string; manualConfirmed?: boolean }
  ) => {
    const fd = new FormData();
    fd.append('file', file);
    if (opts?.observedProductIdsCsv) fd.append('observed_product_ids_csv', opts.observedProductIdsCsv);
    fd.append('device_id', opts?.deviceId || 'smartphone');
    fd.append('manual_confirmed', String(Boolean(opts?.manualConfirmed)));
    return apiRequest<PackingVerificationResponse>(`/api/v1/transactions/${txId}/verify-packing`, {
      method: 'POST',
      body: fd,
      isMultipart: true,
    });
  },
};

export const paymentsApi = {
  getForTransaction: (txId: string) =>
    apiRequest<PaymentRead>(`/api/v1/transactions/${txId}/payment`),
  listByShop: (shopId: string, params?: { status?: PaymentStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<PaymentRead>>(`/api/v1/shops/${shopId}/payments${qstr}`);
  },
  initiate: (
    payload: {
      transaction_id: string;
      components: Array<{ method: PaymentMethod; amount: string; provider?: string }>;
    },
    idempotencyKey = createIdempotencyKey('pay-init')
  ) => apiRequest<PaymentRead>('/api/v1/payments/initiate', { method: 'POST', body: payload, idempotencyKey }),
  confirm: (payload: {
    payment_id: string;
    component_id: string;
    provider_ref?: string | null;
    cash_received_by_shopkeeper?: boolean;
    store_credit_approved_override?: boolean;
  }) => apiRequest<PaymentRead>('/api/v1/payments/confirm', { method: 'POST', body: payload }),
  get: (paymentId: string) => apiRequest<PaymentRead>(`/api/v1/payments/${paymentId}`),
  reconcile: (payload: { shop_id: string; transaction_id?: string | null }) =>
    apiRequest<Record<string, unknown>>('/api/v1/payments/reconcile', { method: 'POST', body: payload }),
  refund: (
    payload: { payment_id: string; payment_component_id?: string | null; amount: string; reason: string },
    idempotencyKey = createIdempotencyKey('refund')
  ) => apiRequest<RefundRead>('/api/v1/refunds', { method: 'POST', body: payload, idempotencyKey }),
};

export const procurementApi = {
  listShopPos: (shopId: string, params?: { status?: PurchaseOrderStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<PurchaseOrderRead>>(`/api/v1/shops/${shopId}/purchase-orders${qstr}`);
  },
  listSupplierPos: (params?: { status?: PurchaseOrderStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<PurchaseOrderRead>>(`/api/v1/supplier/purchase-orders${qstr}`);
  },
  listShopShipments: (shopId: string, params?: { status?: ShipmentStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<ShipmentRead>>(`/api/v1/shops/${shopId}/shipments${qstr}`);
  },
  listSupplierShipments: (params?: { status?: ShipmentStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<ShipmentRead>>(`/api/v1/supplier/shipments${qstr}`);
  },
  listShopInvoices: (shopId: string) =>
    apiRequest<PaginatedResponse<SupplierInvoiceRead>>(`/api/v1/shops/${shopId}/invoices`),
  listSupplierInvoices: () =>
    apiRequest<PaginatedResponse<SupplierInvoiceRead>>('/api/v1/supplier/invoices'),
  listSuppliers: (shopId: string) => apiRequest<SupplierRead[]>(`/api/v1/shops/${shopId}/suppliers`),
  supplierMemoryBriefing: (shopId: string, supplierId: string) =>
    apiRequest<SupplierMemoryBriefingResponse>(
      `/api/v1/shops/${shopId}/suppliers/${supplierId}/memory-briefing`
    ),
  createSupplier: (payload: {
    shop_id: string;
    name: string;
    phone: string;
    email?: string | null;
    address?: string;
    payment_terms?: string;
  }) => apiRequest<SupplierRead>('/api/v1/suppliers', { method: 'POST', body: payload }),
  createPo: (payload: {
    shop_id: string;
    supplier_id: string;
    notes?: string;
    items: Array<{ product_id: string; ordered_qty: string; unit?: string; unit_cost: string }>;
  }) => apiRequest<PurchaseOrderRead>('/api/v1/purchase-orders', { method: 'POST', body: payload }),
  getPo: (poId: string) => apiRequest<PurchaseOrderRead>(`/api/v1/purchase-orders/${poId}`),
  approvePo: (poId: string) => apiRequest<PurchaseOrderRead>(`/api/v1/purchase-orders/${poId}/approve`, { method: 'POST' }),
  dispatchPo: (poId: string) => apiRequest<PurchaseOrderRead>(`/api/v1/purchase-orders/${poId}/dispatch`, { method: 'POST' }),
  createShipment: (payload: {
    shop_id: string;
    supplier_id: string;
    purchase_order_id: string;
    origin: string;
    destination: string;
  }) => apiRequest<ShipmentRead>('/api/v1/shipments', { method: 'POST', body: payload }),
  getShipment: (shipmentId: string) => apiRequest<ShipmentRead>(`/api/v1/shipments/${shipmentId}`),
  transitionShipment: (
    shipmentId: string,
    payload: { target_status: ShipmentStatus; latitude?: number; longitude?: number; note?: string }
  ) => apiRequest<ShipmentRead>(`/api/v1/shipments/${shipmentId}/transition`, { method: 'POST', body: payload }),
  ingestInvoice: (shopId: string, file: File, supplierId?: string, poId?: string) => {
    const fd = new FormData();
    fd.append('shop_id', shopId);
    if (supplierId) fd.append('supplier_id', supplierId);
    if (poId) fd.append('purchase_order_id', poId);
    fd.append('file', file);
    return apiRequest<SupplierInvoiceRead>('/api/v1/invoices/ingest', {
      method: 'POST',
      body: fd,
      isMultipart: true,
    });
  },
  confirmInvoice: (invoiceId: string) =>
    apiRequest<SupplierInvoiceRead>(`/api/v1/invoices/${invoiceId}/confirm`, { method: 'POST' }),
  createGoodsReceipt: (payload: {
    shop_id: string;
    purchase_order_id: string;
    shipment_id?: string | null;
    supplier_invoice_id?: string | null;
    notes?: string;
    items: Array<{
      product_id: string;
      invoice_qty?: string;
      physically_received_qty: string;
      approved_received_qty: string;
      missing_qty?: string;
      extra_qty?: string;
      damaged_qty?: string;
      incorrect_qty?: string;
      expired_qty?: string;
    }>;
  }) => apiRequest<GoodsReceiptRead>('/api/v1/goods-receipts', { method: 'POST', body: payload }),
};

export const logisticsApi = {
  listShopDeliveries: (shopId: string, params?: { status?: DeliveryStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<DeliveryOrderRead>>(`/api/v1/shops/${shopId}/deliveries${qstr}`);
  },
  listShopAgents: (shopId: string) =>
    apiRequest<DeliveryAgentRead[]>(`/api/v1/shops/${shopId}/delivery-agents`),
  listMyAssignments: (params?: { scope?: 'all' | 'active' | 'history'; status?: DeliveryStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.scope) qs.set('scope', params.scope);
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<DeliveryOrderRead>>(`/api/v1/delivery/assignments${qstr}`);
  },
  registerAgent: (payload: {
    shop_id: string;
    user_phone?: string;
    vehicle_type?: string;
    capacity_kg?: number;
    current_lat?: number;
    current_lng?: number;
  }) => apiRequest<DeliveryAgentRead>('/api/v1/delivery-agents', { method: 'POST', body: payload }),
  createDelivery: (payload: {
    transaction_id: string;
    delivery_address: string;
    destination_lat?: number | null;
    destination_lng?: number | null;
    weight_kg?: number;
  }) => apiRequest<DeliveryOrderRead>('/api/v1/deliveries', { method: 'POST', body: payload }),
  markPicking: (deliveryId: string) =>
    apiRequest<DeliveryOrderRead>(`/api/v1/deliveries/${deliveryId}/picking`, { method: 'POST' }),
  markPacked: (deliveryId: string, packingVerified = true) =>
    apiRequest<DeliveryOrderRead>(`/api/v1/deliveries/${deliveryId}/pack?packing_verified=${packingVerified}`, {
      method: 'POST',
    }),
  assign: (deliveryId: string, agentId?: string | null) =>
    apiRequest<DeliveryOrderRead>(`/api/v1/deliveries/${deliveryId}/assign`, {
      method: 'POST',
      body: { agent_id: agentId ?? null },
    }),
  accept: (deliveryId: string) =>
    apiRequest<DeliveryOrderRead>(`/api/v1/deliveries/${deliveryId}/accept`, { method: 'POST' }),
  reject: (deliveryId: string, reason?: string) =>
    apiRequest<DeliveryOrderRead>(
      `/api/v1/deliveries/${deliveryId}/reject${reason ? `?reason=${encodeURIComponent(reason)}` : ''}`,
      { method: 'POST' }
    ),
  updateLocation: (
    deliveryId: string,
    payload: { device_id: string; latitude: number; longitude: number; accuracy_meters?: number }
  ) => apiRequest<Record<string, unknown>>(`/api/v1/deliveries/${deliveryId}/location`, { method: 'POST', body: payload }),
  track: (deliveryId: string) => apiRequest<DeliveryTrackingRead>(`/api/v1/deliveries/${deliveryId}/track`),
  uploadProof: (deliveryId: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiRequest<DeliveryOrderRead>(`/api/v1/deliveries/${deliveryId}/proof`, {
      method: 'POST',
      body: fd,
      isMultipart: true,
    });
  },
  complete: (deliveryId: string, otpCode: string) =>
    apiRequest<DeliveryOrderRead>(`/api/v1/deliveries/${deliveryId}/complete`, {
      method: 'POST',
      body: { otp_code: otpCode },
    }),
  reportException: (deliveryId: string, reason: string) =>
    apiRequest<DeliveryOrderRead>(`/api/v1/deliveries/${deliveryId}/exception`, {
      method: 'POST',
      body: { reason },
    }),
  optimizeRoute: (shopId: string, deliveryIds: string[]) =>
    apiRequest<{ algorithm: string; ordered_stops: Array<{ stop_index: number; delivery_id: string; lat: number; lng: number }> }>(
      '/api/v1/deliveries/optimize-route',
      { method: 'POST', body: { shop_id: shopId, delivery_ids: deliveryIds } }
    ),
};

export const returnsApi = {
  listShopReturns: (shopId: string, params?: { status?: ReturnStatus; limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<ReturnRequestRead>>(`/api/v1/shops/${shopId}/returns${qstr}`);
  },
  listCustomerReturns: (params?: { limit?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.limit) qs.set('limit', String(params.limit));
    if (params?.offset) qs.set('offset', String(params.offset));
    const qstr = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<PaginatedResponse<ReturnRequestRead>>(`/api/v1/customer/returns${qstr}`);
  },
  create: (payload: {
    original_transaction_id: string;
    return_type: ReturnType;
    reason: string;
    items: Array<{ original_item_id: string; quantity: string }>;
  }) => apiRequest<ReturnRequestRead>('/api/v1/returns', { method: 'POST', body: payload }),
  approve: (returnId: string) =>
    apiRequest<ReturnRequestRead>(`/api/v1/returns/${returnId}/approve`, { method: 'POST' }),
  inspect: (
    returnId: string,
    items: Array<{ return_item_id: string; condition: ItemCondition; inspection_notes?: string }>
  ) => apiRequest<ReturnRequestRead>(`/api/v1/returns/${returnId}/inspect`, { method: 'POST', body: { items } }),
  complete: (returnId: string, settlementMode: 'REFUND' | 'STORE_CREDIT' | 'EXCHANGE' = 'REFUND') =>
    apiRequest<ReturnRequestRead>(`/api/v1/returns/${returnId}/complete`, {
      method: 'POST',
      body: { settlement_mode: settlementMode },
    }),
};

export const analyticsApi = {
  summary: (shopId: string) => apiRequest<ShopAnalyticsSummary>(`/api/v1/analytics/shops/${shopId}/summary`),
  predictions: (shopId: string, windowDays = 14) =>
    apiRequest<ShopPredictionsResponse>(`/api/v1/analytics/shops/${shopId}/predictions?window_days=${windowDays}`),
};

export const geniffyApi = {
  status: () => apiRequest<Record<string, unknown>>('/api/v1/geniffy/status'),
  saveMemory: (payload: {
    shop_id: string;
    scope_type: 'SHOP' | 'CUSTOMER' | 'SUPPLIER' | 'WORKFLOW';
    scope_id: string;
    title: string;
    text: string;
    consent_granted?: boolean;
  }) => apiRequest<Record<string, unknown>>('/api/v1/geniffy/memory', { method: 'POST', body: payload }),
  retrieveMemory: (payload: {
    shop_id: string;
    scope_type: 'SHOP' | 'CUSTOMER' | 'SUPPLIER' | 'WORKFLOW';
    scope_id: string;
    query: string;
    question?: string;
    limit?: number;
  }) => apiRequest<Record<string, unknown>>('/api/v1/geniffy/memory/retrieve', { method: 'POST', body: payload }),
  continueWorkflow: (payload: {
    shop_id: string;
    workflow_id: string;
    query: string;
    notes?: string;
  }) => apiRequest<Record<string, unknown>>('/api/v1/geniffy/workflows/continue', { method: 'POST', body: payload }),
  correctMemory: (payload: {
    shop_id: string;
    scope_type: 'SHOP' | 'CUSTOMER' | 'SUPPLIER' | 'WORKFLOW';
    scope_id: string;
    memory_id: number;
    corrected_text: string;
  }) => apiRequest<Record<string, unknown>>('/api/v1/geniffy/memory/correct', { method: 'POST', body: payload }),
  deleteMemory: (shopId: string, sourceId: string) =>
    apiRequest<{ deleted_source_id: string; status: string }>(
      `/api/v1/geniffy/memory/${encodeURIComponent(sourceId)}?shop_id=${encodeURIComponent(shopId)}`,
      { method: 'DELETE' }
    ),
};
