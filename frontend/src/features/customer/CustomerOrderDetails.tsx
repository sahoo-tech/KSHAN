import React from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  CheckCircle2,
  KeyRound,
  MapPin,
  RefreshCw,
  RotateCcw,
  Truck,
} from 'lucide-react';
import { logisticsApi, transactionsApi } from '@/services/api/endpoints';
import { useTransactionSync } from '@/hooks/useTransactionSync';
import { KshanButton, StatusPill } from '@/components/ui/Primitives';
import { formatDateTime, formatINR, formatQty, shortId } from '@/utils/format';

/**
 * Consumer order receipt & live delivery tracker.
 */
export const CustomerOrderDetails: React.FC<{ transactionId: string }> = ({ transactionId }) => {
  const { tx, txQuery, payment, refreshAll } = useTransactionSync(transactionId);

  const summaryQuery = useQuery({
    queryKey: ['customer-order-summary', transactionId],
    queryFn: async () => {
      const res = await transactionsApi.listCustomerOrders({ limit: 50 });
      return res.items.find((item) => item.id === transactionId) || null;
    },
    enabled: Boolean(transactionId),
  });

  const deliveryId = summaryQuery.data?.delivery_id || null;

  const deliveryTrackQuery = useQuery({
    queryKey: ['delivery-track-customer', deliveryId],
    queryFn: () => logisticsApi.track(deliveryId!),
    enabled: Boolean(deliveryId),
    refetchInterval: 20_000,
  });

  if (txQuery.isLoading) {
    return <p className="text-sm text-[#30312E]/70 p-6">Loading order details…</p>;
  }

  if (!tx) {
    return (
      <div className="p-6 bg-[#FAF8F3] border border-[#20211F]/14 space-y-3">
        <p className="text-sm text-[#8B3E1E]">Unable to load this order.</p>
        <Link to="/customer/orders">
          <KshanButton variant="secondary" size="sm">Back to Orders</KshanButton>
        </Link>
      </div>
    );
  }

  const summary = summaryQuery.data;
  const delivery = deliveryTrackQuery.data;
  const deliveryOtp = summary?.delivery_otp_preview || null;

  const stages = [
    { label: 'Basket Created', done: true },
    {
      label: 'Confirmed',
      done: ['APPROVED', 'PAYMENT_PENDING', 'PARTIALLY_PAID', 'PAID', 'COMMITTED'].includes(tx.state),
    },
    { label: 'Finalized', done: tx.state === 'COMMITTED' },
    {
      label: tx.fulfillment_type === 'DELIVERY' ? 'Delivered' : 'Completed',
      done:
        tx.fulfillment_type === 'DELIVERY'
          ? delivery?.status === 'DELIVERED' || summary?.delivery_status === 'DELIVERED'
          : tx.state === 'COMMITTED',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <StatusPill status={tx.state} />
            {(delivery?.status || summary?.delivery_status) && (
              <StatusPill status={delivery?.status || summary!.delivery_status!} />
            )}
          </div>
          <h1 className="font-display text-3xl mt-2">
            {summary?.shop_name || 'Order Receipt'}
          </h1>
          <p className="text-xs text-[#30312E]/70 mt-1">
            Order #{shortId(tx.id)}
            {summary?.created_at
              ? ` · Placed ${formatDateTime(summary.created_at)}`
              : tx.committed_at
              ? ` · Completed ${formatDateTime(tx.committed_at)}`
              : ''}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <KshanButton variant="ghost" size="sm" onClick={refreshAll}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </KshanButton>
          {tx.state === 'COMMITTED' && (
            <Link to={`/customer/returns?tx=${tx.id}`}>
              <KshanButton variant="secondary" size="sm">
                <RotateCcw className="w-3.5 h-3.5" /> Request Return
              </KshanButton>
            </Link>
          )}
          {!['COMMITTED', 'CANCELLED', 'RETURNED'].includes(tx.state) && (
            <Link to={`/customer/checkout/${tx.id}`}>
              <KshanButton variant="accent" size="sm">Complete Checkout</KshanButton>
            </Link>
          )}
        </div>
      </div>

      {/* Progress Tracker */}
      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {stages.map((s) => (
            <div
              key={s.label}
              className={`p-3 border ${
                s.done
                  ? 'bg-[#89947D]/15 border-[#89947D]/45 text-[#2F3A26]'
                  : 'bg-[#F3F0E8] border-[#20211F]/10 text-[#30312E]/55'
              }`}
            >
              <div className="flex items-center gap-1.5 text-xs font-semibold">
                <CheckCircle2 className="w-3.5 h-3.5" /> {s.label}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-7 bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-4">
          <h2 className="font-display text-xl border-b border-[#20211F]/10 pb-3">
            Receipt ({tx.items.length} item{tx.items.length === 1 ? '' : 's'})
          </h2>
          <div className="divide-y divide-[#20211F]/10">
            {tx.items.map((item) => (
              <div key={item.id} className="py-3 flex justify-between gap-3 text-sm">
                <div>
                  <div className="font-medium">{item.product_name_snapshot}</div>
                  <div className="text-xs text-[#30312E]/65">
                    {formatQty(item.quantity, item.unit_snapshot)} ×{' '}
                    {formatINR(item.unit_price, tx.currency)}
                  </div>
                </div>
                <div className="font-mono-num font-semibold">
                  {formatINR(item.line_total, tx.currency)}
                </div>
              </div>
            ))}
          </div>

          <dl className="pt-3 border-t border-[#20211F]/12 space-y-1.5 text-sm">
            <div className="flex justify-between">
              <dt className="text-[#30312E]/70">Subtotal</dt>
              <dd className="font-mono-num">{formatINR(tx.subtotal_amount, tx.currency)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-[#30312E]/70">Tax</dt>
              <dd className="font-mono-num">{formatINR(tx.tax_amount, tx.currency)}</dd>
            </div>
            {Number(tx.discount_amount) > 0 && (
              <div className="flex justify-between text-[#2F3A26]">
                <dt>Discount</dt>
                <dd className="font-mono-num">−{formatINR(tx.discount_amount, tx.currency)}</dd>
              </div>
            )}
            <div className="flex justify-between text-base font-semibold pt-2 border-t border-[#20211F]/10">
              <dt>Total</dt>
              <dd className="font-mono-num">{formatINR(tx.total_amount, tx.currency)}</dd>
            </div>
          </dl>
        </div>

        <div className="lg:col-span-5 space-y-5">
          <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 space-y-3">
            <h2 className="font-display text-xl">Payment Status</h2>
            {payment ? (
              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span>Overall Status</span>
                  <StatusPill status={payment.status} />
                </div>
                <div className="flex justify-between">
                  <span className="text-[#30312E]/70">Paid Amount</span>
                  <span className="font-mono-num font-semibold">
                    {formatINR(payment.settled_amount, payment.currency)} /{' '}
                    {formatINR(payment.total_due, payment.currency)}
                  </span>
                </div>
                {payment.components.map((c) => (
                  <div key={c.id} className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/10 flex justify-between">
                    <span>
                      {c.method === 'STORE_CREDIT' ? 'Store Credit' : c.method} ({formatINR(c.amount)})
                    </span>
                    <StatusPill status={c.status} />
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#30312E]/70">
                No payment recorded yet.
              </p>
            )}
          </div>

          {tx.fulfillment_type === 'DELIVERY' && (
            <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-xl flex items-center gap-2">
                  <Truck className="w-4 h-4 text-[#C56C45]" /> Delivery Tracking
                </h2>
                {(delivery?.status || summary?.delivery_status) && (
                  <StatusPill status={delivery?.status || summary!.delivery_status!} />
                )}
              </div>

              {tx.delivery_address && (
                <p className="text-xs text-[#30312E]/75 flex items-start gap-1.5">
                  <MapPin className="w-3.5 h-3.5 text-[#526B91] shrink-0 mt-0.5" />
                  <span>{tx.delivery_address}</span>
                </p>
              )}

              {(delivery?.estimated_arrival_at || summary?.estimated_arrival_at) && (
                <p className="text-xs text-[#30312E]/75">
                  Estimated arrival:{' '}
                  <strong>
                    {formatDateTime(delivery?.estimated_arrival_at || summary!.estimated_arrival_at!)}
                  </strong>
                </p>
              )}

              {deliveryOtp && delivery?.status !== 'DELIVERED' && (
                <div className="p-3 bg-[#C56C45]/12 border border-[#C56C45]/35 flex items-center justify-between">
                  <span className="text-xs flex items-center gap-1.5 text-[#8B3E1E] font-medium">
                    <KeyRound className="w-3.5 h-3.5" /> Handover OTP
                  </span>
                  <span className="font-mono-num text-base font-bold tracking-widest text-[#20211F]">
                    {deliveryOtp}
                  </span>
                </div>
              )}

              {!delivery && !deliveryId && (
                <p className="text-xs text-[#30312E]/65">
                  Delivery dispatch is being prepared by the shop.
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
