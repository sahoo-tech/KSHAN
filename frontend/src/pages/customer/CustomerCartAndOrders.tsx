import React, { useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Package, RotateCcw, ShoppingBag } from 'lucide-react';
import { returnsApi, transactionsApi } from '@/services/api/endpoints';
import { CustomerCart } from '@/features/customer/CustomerCart';
import { CustomerCheckout } from '@/features/customer/CustomerCheckout';
import { CustomerOrderDetails } from '@/features/customer/CustomerOrderDetails';
import { FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatDateTime, formatINR, shortId } from '@/utils/format';

export const CustomerCartPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const txParam = searchParams.get('tx') || '';

  const ordersQuery = useQuery({
    queryKey: ['customer-orders', 'carts'],
    queryFn: () => transactionsApi.listCustomerOrders({ limit: 25 }),
  });

  const openCarts = useMemo(
    () =>
      (ordersQuery.data?.items || []).filter(
        (o) => !['COMMITTED', 'CANCELLED', 'RETURNED'].includes(o.state)
      ),
    [ordersQuery.data]
  );

  const selectedTxId = txParam || openCarts[0]?.id || '';

  if (ordersQuery.isLoading && !selectedTxId) {
    return <p className="text-sm text-[#30312E]/70 p-6">Loading your active baskets…</p>;
  }

  if (!selectedTxId) {
    return (
      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-8 text-center space-y-4">
        <ShoppingBag className="w-8 h-8 mx-auto text-[#C56C45]" />
        <h1 className="font-display text-3xl">Your basket is empty</h1>
        <p className="text-sm text-[#30312E]/75 max-w-md mx-auto">
          Browse neighbourhood shops to start a new basket, or open an existing order from your history.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <Link to="/customer/discover">
            <KshanButton variant="accent">Discover Shops</KshanButton>
          </Link>
          <Link to="/customer/orders">
            <KshanButton variant="secondary">My Orders</KshanButton>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {openCarts.length > 1 && (
        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-3.5 flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-[#30312E]/70 mr-1">Open baskets:</span>
          {openCarts.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setSearchParams({ tx: c.id })}
              className={`px-3 py-1 text-xs border cursor-pointer ${
                c.id === selectedTxId
                  ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                  : 'bg-[#F3F0E8] border-[#20211F]/14'
              }`}
            >
              {c.shop_name} ({c.items.length})
            </button>
          ))}
        </div>
      )}

      <CustomerCart transactionId={selectedTxId} />
    </div>
  );
};

export const CustomerCheckoutPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  if (!id) return null;
  return <CustomerCheckout transactionId={id} />;
};

export const CustomerOrdersPage: React.FC = () => {
  const [stateFilter, setStateFilter] = useState<'ALL' | 'OPEN' | 'COMMITTED' | 'CANCELLED'>('ALL');
  const [offset, setOffset] = useState(0);
  const limit = 15;

  const ordersQuery = useQuery({
    queryKey: ['customer-orders', { stateFilter, offset }],
    queryFn: () =>
      transactionsApi.listCustomerOrders({
        state:
          stateFilter === 'COMMITTED'
            ? 'COMMITTED'
            : stateFilter === 'CANCELLED'
            ? 'CANCELLED'
            : undefined,
        limit,
        offset,
      }),
  });

  const allItems = ordersQuery.data?.items || [];
  const total = ordersQuery.data?.total || 0;
  const visibleItems =
    stateFilter === 'OPEN'
      ? allItems.filter((o) => !['COMMITTED', 'CANCELLED', 'RETURNED'].includes(o.state))
      : allItems;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#20211F]/12 pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.22em] text-[#526B91] font-semibold">
            Purchases & Tracking
          </p>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">My Orders</h1>
        </div>
        <div className="flex flex-wrap gap-2">
          {(['ALL', 'OPEN', 'COMMITTED', 'CANCELLED'] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => {
                setStateFilter(tab);
                setOffset(0);
              }}
              className={`px-3 py-1.5 text-xs border cursor-pointer ${
                stateFilter === tab
                  ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                  : 'bg-[#FAF8F3] border-[#20211F]/14'
              }`}
            >
              {tab === 'ALL'
                ? 'All'
                : tab === 'OPEN'
                ? 'In Progress'
                : tab === 'COMMITTED'
                ? 'Completed'
                : 'Cancelled'}
            </button>
          ))}
        </div>
      </div>

      {ordersQuery.isLoading ? (
        <p className="text-sm text-[#30312E]/65">Loading your order history…</p>
      ) : visibleItems.length === 0 ? (
        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-8 text-center space-y-3">
          <Package className="w-7 h-7 mx-auto text-[#526B91]" />
          <p className="text-sm text-[#30312E]/75">No orders found in this view yet.</p>
          <Link to="/customer/discover">
            <KshanButton variant="accent" size="sm">Browse Neighbourhood Shops</KshanButton>
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {visibleItems.map((order) => {
            const isOpen = !['COMMITTED', 'CANCELLED', 'RETURNED'].includes(order.state);
            const targetUrl = isOpen
              ? `/customer/cart?tx=${order.id}`
              : `/customer/orders/${order.id}`;

            return (
              <div
                key={order.id}
                className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 flex flex-wrap items-center justify-between gap-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusPill status={order.state} />
                    {order.delivery_status && <StatusPill status={order.delivery_status} />}
                    <span className="text-xs text-[#30312E]/65">
                      {formatDateTime(order.created_at)}
                    </span>
                  </div>
                  <h2 className="font-display text-2xl">{order.shop_name}</h2>
                  <p className="text-xs text-[#30312E]/70">
                    Order #{shortId(order.id)} · {order.items.length} item
                    {order.items.length === 1 ? '' : 's'} · {order.fulfillment_type}
                    {order.delivery_otp_preview && order.delivery_status !== 'DELIVERED'
                      ? ` · Handover OTP: ${order.delivery_otp_preview}`
                      : ''}
                  </p>
                </div>

                <div className="flex items-center gap-4">
                  <div className="text-right">
                    <div className="font-mono-num text-lg font-semibold">
                      {formatINR(order.total_amount, order.currency)}
                    </div>
                    {order.payment_status && (
                      <div className="text-[11px] text-[#30312E]/65">
                        Payment: {order.payment_status}
                      </div>
                    )}
                  </div>
                  <Link to={targetUrl}>
                    <KshanButton variant="secondary" size="sm">
                      {isOpen ? 'Open Basket' : 'View Receipt'}{' '}
                      <ArrowRight className="w-3.5 h-3.5" />
                    </KshanButton>
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {total > limit && (
        <div className="flex items-center justify-between">
          <KshanButton
            variant="secondary"
            size="sm"
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - limit))}
          >
            Previous
          </KshanButton>
          <span className="text-xs text-[#30312E]/70">
            Showing {offset + 1}–{Math.min(offset + limit, total)} of {total}
          </span>
          <KshanButton
            variant="secondary"
            size="sm"
            disabled={offset + limit >= total}
            onClick={() => setOffset(offset + limit)}
          >
            Next
          </KshanButton>
        </div>
      )}
    </div>
  );
};

export const CustomerOrderDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  if (!id) return null;
  return (
    <div className="space-y-4">
      <Link
        to="/customer/orders"
        className="inline-flex items-center gap-1.5 text-xs text-[#30312E]/70 hover:text-[#20211F]"
      >
        ← Back to My Orders
      </Link>
      <CustomerOrderDetails transactionId={id} />
    </div>
  );
};

export const CustomerReturnsPage: React.FC = () => {
  const qc = useQueryClient();
  const [searchParams] = useSearchParams();
  const initialTxId = searchParams.get('tx') || '';

  const [selectedTxId, setSelectedTxId] = useState(initialTxId);
  const [selectedItemId, setSelectedItemId] = useState('');
  const [qty, setQty] = useState('1');
  const [returnType, setReturnType] = useState<'PARTIAL_RETURN' | 'FULL_RETURN' | 'EXCHANGE'>('PARTIAL_RETURN');
  const [reason, setReason] = useState('');
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const eligibleOrdersQuery = useQuery({
    queryKey: ['customer-orders', 'eligible-returns'],
    queryFn: () => transactionsApi.listCustomerOrders({ state: 'COMMITTED', limit: 30 }),
  });

  const returnsQuery = useQuery({
    queryKey: ['customer-returns'],
    queryFn: () => returnsApi.listCustomerReturns({ limit: 30 }),
  });

  const eligibleOrders = eligibleOrdersQuery.data?.items || [];
  const chosenOrder =
    eligibleOrders.find((o) => o.id === selectedTxId) || eligibleOrders[0] || null;
  const effectiveTxId = chosenOrder?.id || selectedTxId;
  const orderItems = chosenOrder?.items || [];
  const effectiveItemId =
    orderItems.find((i) => i.id === selectedItemId)?.id || orderItems[0]?.id || '';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!effectiveTxId || !effectiveItemId) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      const created = await returnsApi.create({
        original_transaction_id: effectiveTxId,
        return_type: returnType,
        reason: reason.trim() || 'Requested by customer',
        items: [
          {
            original_item_id: effectiveItemId,
            quantity: qty,
          },
        ],
      });
      await qc.invalidateQueries({ queryKey: ['customer-returns'] });
      setNotice(`Return request #${shortId(created.id)} submitted (${created.status}).`);
      setReason('');
    } catch (err: any) {
      setError(err?.message || 'Unable to submit return request.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/12 pb-4">
        <p className="text-[11px] uppercase tracking-[0.22em] text-[#526B91] font-semibold">
          Post-Purchase Care
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Returns & Refunds</h1>
      </div>

      {notice && (
        <div className="p-3.5 bg-[#89947D]/18 border border-[#89947D]/45 text-xs text-[#2F3A26] font-medium">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="p-3.5 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E] font-medium">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <section className="lg:col-span-5 bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-4">
          <h2 className="font-display text-xl">Request a Return</h2>
          {eligibleOrders.length === 0 ? (
            <p className="text-xs text-[#30312E]/70">
              Returns are available once you have a completed order.
            </p>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-3">
              <FieldLabel label="Completed Order">
                <select
                  aria-label="Eligible Order"
                  value={effectiveTxId}
                  onChange={(e) => {
                    setSelectedTxId(e.target.value);
                    setSelectedItemId('');
                  }}
                  className={inputClass}
                >
                  {eligibleOrders.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.shop_name} — {formatINR(o.total_amount)} (#{shortId(o.id)})
                    </option>
                  ))}
                </select>
              </FieldLabel>

              <FieldLabel label="Item to Return">
                <select
                  aria-label="Return Item"
                  value={effectiveItemId}
                  onChange={(e) => setSelectedItemId(e.target.value)}
                  className={inputClass}
                >
                  {orderItems.map((it) => (
                    <option key={it.id} value={it.id}>
                      {it.product_name_snapshot} (ordered {it.quantity} {it.unit_snapshot})
                    </option>
                  ))}
                </select>
              </FieldLabel>

              <div className="grid grid-cols-2 gap-3">
                <FieldLabel label="Quantity">
                  <input
                    type="number"
                    step="0.5"
                    min="0.5"
                    value={qty}
                    onChange={(e) => setQty(e.target.value)}
                    className={inputClass}
                    required
                  />
                </FieldLabel>
                <FieldLabel label="Preference">
                  <select
                    value={returnType}
                    onChange={(e) =>
                      setReturnType(e.target.value as 'PARTIAL_RETURN' | 'FULL_RETURN' | 'EXCHANGE')
                    }
                    className={inputClass}
                  >
                    <option value="PARTIAL_RETURN">Partial Return (Refund)</option>
                    <option value="FULL_RETURN">Full Return (Refund)</option>
                    <option value="EXCHANGE">Exchange</option>
                  </select>
                </FieldLabel>
              </div>

              <FieldLabel label="Reason">
                <input
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Tell the shopkeeper what happened…"
                  className={inputClass}
                  required
                />
              </FieldLabel>

              <KshanButton type="submit" variant="primary" className="w-full" disabled={busy}>
                <RotateCcw className="w-4 h-4" /> Submit Return Request
              </KshanButton>
            </form>
          )}
        </section>

        <section className="lg:col-span-7 bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-4">
          <h2 className="font-display text-xl">Your Return Requests</h2>
          {returnsQuery.isLoading ? (
            <p className="text-xs text-[#30312E]/65">Loading return history…</p>
          ) : (returnsQuery.data?.items || []).length === 0 ? (
            <p className="text-xs text-[#30312E]/70">No return requests submitted yet.</p>
          ) : (
            <div className="space-y-3">
              {returnsQuery.data!.items.map((ret) => (
                <div key={ret.id} className="p-4 bg-[#F3F0E8] border border-[#20211F]/12 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm">
                      {ret.return_type} · {formatINR(ret.refund_amount)}
                    </span>
                    <StatusPill status={ret.status} />
                  </div>
                  <p className="text-xs text-[#30312E]/75">{ret.reason}</p>
                  <div className="flex items-center justify-between text-[11px] text-[#30312E]/60">
                    <span>Order #{shortId(ret.original_transaction_id)}</span>
                    <Link to={`/customer/orders/${ret.original_transaction_id}`} className="underline text-[#526B91]">
                      View Order
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
};
