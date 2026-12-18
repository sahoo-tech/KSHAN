import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  MapPin,
  RefreshCw,
  ShoppingBag,
  Trash2,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { shopsApi, transactionsApi } from '@/services/api/endpoints';
import { useTransactionSync } from '@/hooks/useTransactionSync';
import { KshanButton, StatusPill } from '@/components/ui/Primitives';
import { formatINR, formatQty } from '@/utils/format';

/**
 * Consumer-facing shopping basket view.
 * Intentionally hides technical ledger digests, sequence numbers, and shopkeeper
 * back-office controls while preserving live backend synchronization & offline queueing.
 */
export const CustomerCart: React.FC<{ transactionId: string }> = ({ transactionId }) => {
  const {
    tx,
    txQuery,
    online,
    wsState,
    offlineOps,
    notice,
    error,
    busy,
    refreshAll,
    runAction,
    updateItemQty,
    syncOfflineQueue,
  } = useTransactionSync(transactionId);

  const shopQuery = useQuery({
    queryKey: ['discover-shop', tx?.shop_id],
    queryFn: () => shopsApi.discoverOne(tx!.shop_id),
    enabled: Boolean(tx?.shop_id),
  });

  if (txQuery.isLoading) {
    return (
      <div className="p-8 bg-[#FAF8F3] border border-[#20211F]/12 text-sm text-[#30312E]/70">
        Loading your basket…
      </div>
    );
  }

  if (!tx) {
    return (
      <div className="p-8 bg-[#FAF8F3] border border-[#20211F]/12 space-y-3">
        <h2 className="font-display text-2xl">Basket unavailable</h2>
        <p className="text-sm text-[#8B3E1E]">
          {(txQuery.error as any)?.message || 'We could not load this basket.'}
        </p>
        <Link to="/customer/discover">
          <KshanButton variant="secondary" size="sm">Browse Neighbourhood Shops</KshanButton>
        </Link>
      </div>
    );
  }

  const canEdit = ['CREATED', 'ACTIVE', 'VALIDATING'].includes(tx.state);
  const currentAttestations = tx.attestations.filter((a) => a.basket_version === tx.current_version);
  const customerConfirmed = currentAttestations.some((a) => a.party === 'CUSTOMER');
  const canCustomerConfirm =
    ['APPROVED', 'PAYMENT_PENDING', 'PARTIALLY_PAID', 'PAID'].includes(tx.state) && !customerConfirmed;
  const shopName = shopQuery.data?.name || 'Neighbourhood Shop';

  return (
    <div className="space-y-6">
      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill status={tx.state} />
            <span className="inline-flex items-center gap-1 text-[11px] px-2.5 py-0.5 bg-[#F3F0E8] border border-[#20211F]/12 text-[#30312E]/80">
              {online && wsState === 'CONNECTED' ? (
                <>
                  <Wifi className="w-3 h-3 text-[#4F6842]" /> Live synced with shop
                </>
              ) : (
                <>
                  <WifiOff className="w-3 h-3 text-[#8B3E1E]" /> {online ? 'Connecting…' : 'Offline mode'}
                </>
              )}
            </span>
          </div>
          <h1 className="font-display text-3xl mt-2">{shopName}</h1>
          <p className="text-xs text-[#30312E]/70 mt-1 flex flex-wrap items-center gap-2">
            <span>{tx.fulfillment_type === 'DELIVERY' ? 'Home Delivery' : tx.fulfillment_type === 'PICKUP' ? 'Store Pickup' : 'In-Store Basket'}</span>
            {tx.delivery_address && (
              <span className="inline-flex items-center gap-1">
                · <MapPin className="w-3 h-3 text-[#C56C45]" /> {tx.delivery_address}
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link to={`/customer/shops/${tx.shop_id}`}>
            <KshanButton variant="secondary" size="sm">
              <ShoppingBag className="w-3.5 h-3.5" /> Add More Items
            </KshanButton>
          </Link>
          <KshanButton variant="ghost" size="sm" onClick={refreshAll}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </KshanButton>
        </div>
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

      {offlineOps.some((o) => o.sync_state !== 'SYNCED') && (
        <div className="p-4 bg-[#FAF8F3] border border-[#C56C45]/40 flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs text-[#30312E]">
            You have {offlineOps.filter((o) => o.sync_state !== 'SYNCED').length} offline basket change(s) ready to sync.
          </p>
          {online && (
            <KshanButton variant="accent" size="sm" onClick={syncOfflineQueue} disabled={busy}>
              Sync Basket Changes
            </KshanButton>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-7 bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between border-b border-[#20211F]/10 pb-3">
            <h2 className="font-display text-xl">Items ({tx.items.length})</h2>
            <span className="text-xs text-[#30312E]/65">
              {canEdit ? 'Adjust quantities or ask the shopkeeper to help add items' : 'Order locked for checkout'}
            </span>
          </div>

          {tx.items.length === 0 ? (
            <div className="py-8 text-center space-y-3">
              <p className="text-sm text-[#30312E]/70">Your basket is currently empty.</p>
              <Link to={`/customer/shops/${tx.shop_id}`}>
                <KshanButton variant="primary" size="sm">Browse {shopName}</KshanButton>
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-[#20211F]/10">
              {tx.items.map((item) => (
                <div key={item.id} className="py-3.5 flex items-center justify-between gap-4">
                  <div className="min-w-0">
                    <div className="font-medium text-sm text-[#20211F]">
                      {item.product_name_snapshot}
                    </div>
                    <div className="text-xs text-[#30312E]/65 mt-0.5">
                      {formatINR(item.unit_price, tx.currency)} per {item.unit_snapshot}
                    </div>
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    {canEdit ? (
                      <div className="inline-flex items-center border border-[#20211F]/20 bg-[#F3F0E8]">
                        <button
                          type="button"
                          aria-label={`Decrease ${item.product_name_snapshot}`}
                          className="px-2.5 py-1 text-sm cursor-pointer disabled:opacity-40"
                          onClick={() => updateItemQty(item.id, Math.max(0.5, Number(item.quantity) - 1))}
                          disabled={busy}
                        >
                          −
                        </button>
                        <span className="px-3 font-mono-num text-xs">
                          {formatQty(item.quantity, item.unit_snapshot)}
                        </span>
                        <button
                          type="button"
                          aria-label={`Increase ${item.product_name_snapshot}`}
                          className="px-2.5 py-1 text-sm cursor-pointer disabled:opacity-40"
                          onClick={() => updateItemQty(item.id, Number(item.quantity) + 1)}
                          disabled={busy}
                        >
                          +
                        </button>
                      </div>
                    ) : (
                      <span className="font-mono-num text-xs text-[#30312E]/75">
                        × {formatQty(item.quantity, item.unit_snapshot)}
                      </span>
                    )}

                    <div className="font-mono-num text-sm font-semibold min-w-[78px] text-right">
                      {formatINR(item.line_total, tx.currency)}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-5 bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-5">
          <h2 className="font-display text-xl border-b border-[#20211F]/10 pb-3">Bill Summary</h2>

          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-[#30312E]/70">Items Subtotal</dt>
              <dd className="font-mono-num">{formatINR(tx.subtotal_amount, tx.currency)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#30312E]/70">Taxes</dt>
              <dd className="font-mono-num">{formatINR(tx.tax_amount, tx.currency)}</dd>
            </div>
            {Number(tx.discount_amount) > 0 && (
              <div className="flex justify-between text-[#2F3A26]">
                <dt>Shop Discount</dt>
                <dd className="font-mono-num">−{formatINR(tx.discount_amount, tx.currency)}</dd>
              </div>
            )}
            <div className="flex justify-between text-base font-semibold pt-3 border-t border-[#20211F]/12">
              <dt>Total Payable</dt>
              <dd className="font-mono-num">{formatINR(tx.total_amount, tx.currency)}</dd>
            </div>
          </dl>

          {canCustomerConfirm && (
            <div className="p-3.5 bg-[#526B91]/10 border border-[#526B91]/30 space-y-2">
              <p className="text-xs text-[#20211F]">
                The shopkeeper approved this bill. Tap below to confirm your order and proceed to payment.
              </p>
            </div>
          )}

          {tx.items.length > 0 && !['COMMITTED', 'CANCELLED', 'RETURNED'].includes(tx.state) && (
            <div className="space-y-2.5">
              <Link to={`/customer/checkout/${tx.id}`} className="block">
                <KshanButton variant="accent" size="lg" className="w-full justify-between">
                  <span>
                    {customerConfirmed ? 'Continue to Payment' : 'Proceed to Checkout'}
                  </span>
                  <ArrowRight className="w-4 h-4" />
                </KshanButton>
              </Link>

              <button
                type="button"
                onClick={() =>
                  runAction(async () => {
                    await transactionsApi.cancel(tx.id, {
                      expected_version: tx.current_version,
                      reason: 'Cancelled by customer',
                    });
                  })
                }
                disabled={busy}
                className="w-full inline-flex items-center justify-center gap-1.5 py-2 text-xs text-[#8B3E1E] hover:underline cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" /> Cancel Basket
              </button>
            </div>
          )}

          {tx.state === 'COMMITTED' && (
            <Link to={`/customer/orders/${tx.id}`} className="block">
              <KshanButton variant="primary" className="w-full">
                <CheckCircle2 className="w-4 h-4" /> View Order & Delivery Receipt
              </KshanButton>
            </Link>
          )}
        </div>
      </div>
    </div>
  );
};
