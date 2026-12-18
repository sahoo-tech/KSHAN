import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  CheckCircle2,
  Clock,
  CreditCard,
  ExternalLink,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { shopsApi, transactionsApi } from '@/services/api/endpoints';
import { useTransactionSync } from '@/hooks/useTransactionSync';
import {
  FieldLabel,
  KshanButton,
  StatusPill,
  inputClass,
} from '@/components/ui/Primitives';
import { formatINR } from '@/utils/format';
import type { PaymentMethod } from '@/types/api';

/**
 * Consumer-friendly Checkout page.
 * Handles customer order confirmation (backend attestation), payment initiation
 * across UPI / Cash / Store Credit / Split, and displays authoritative payment status.
 */
export const CustomerCheckout: React.FC<{ transactionId: string }> = ({ transactionId }) => {
  const {
    tx,
    txQuery,
    payment,
    deviceId,
    notice,
    setNotice,
    error,
    busy,
    refreshAll,
    runAction,
    initiatePayment,
  } = useTransactionSync(transactionId);

  const [primaryMethod, setPrimaryMethod] = useState<PaymentMethod>('UPI');
  const [splitCash, setSplitCash] = useState(false);
  const [primaryAmount, setPrimaryAmount] = useState('');
  const [cashAmount, setCashAmount] = useState('');

  const shopQuery = useQuery({
    queryKey: ['discover-shop', tx?.shop_id],
    queryFn: () => shopsApi.discoverOne(tx!.shop_id),
    enabled: Boolean(tx?.shop_id),
  });

  useEffect(() => {
    if (!tx) return;
    if (!splitCash) {
      setPrimaryAmount(tx.total_amount);
      setCashAmount('');
    }
  }, [tx, splitCash]);

  if (txQuery.isLoading) {
    return <p className="text-sm text-[#30312E]/70 p-6">Loading checkout…</p>;
  }

  if (!tx) {
    return (
      <div className="p-6 bg-[#FAF8F3] border border-[#20211F]/14 space-y-3">
        <p className="text-sm text-[#8B3E1E]">Order not found.</p>
        <Link to="/customer/orders">
          <KshanButton variant="secondary" size="sm">View My Orders</KshanButton>
        </Link>
      </div>
    );
  }

  const currentAttestations = tx.attestations.filter((a) => a.basket_version === tx.current_version);
  const customerConfirmed = currentAttestations.some((a) => a.party === 'CUSTOMER');
  const shopkeeperApproved = ['APPROVED', 'PAYMENT_PENDING', 'PARTIALLY_PAID', 'PAID', 'COMMITTED'].includes(tx.state);
  const canCustomerConfirm =
    ['APPROVED', 'PAYMENT_PENDING', 'PARTIALLY_PAID', 'PAID'].includes(tx.state) && !customerConfirmed;
  const isCommitted = tx.state === 'COMMITTED';
  const isCancelled = tx.state === 'CANCELLED';

  const handleConfirmOrder = async () => {
    await runAction(async () => {
      await transactionsApi.attest(tx.id, {
        basket_version: tx.current_version,
        party: 'CUSTOMER',
        device_id: deviceId,
        confirmation_method: 'DEVICE_TAP_SIGNED',
      });
      setNotice('Order confirmed! You can now complete payment below.');
    });
  };

  const handleStartPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    const components: Array<{ method: PaymentMethod; amount: string }> = [];
    if (Number(primaryAmount) > 0) {
      components.push({ method: primaryMethod, amount: primaryAmount });
    }
    if (splitCash && Number(cashAmount) > 0) {
      components.push({ method: 'CASH', amount: cashAmount });
    }
    if (components.length === 0) return;

    const created = await initiatePayment(components);
    if (created) {
      setNotice(
        'Payment started. Complete your UPI payment or pay cash directly to the shopkeeper — confirmation updates once verified.'
      );
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#20211F]/12 pb-4">
        <div>
          <span className="text-[11px] uppercase tracking-[0.22em] text-[#526B91] font-semibold">
            Checkout · {shopQuery.data?.name || 'Neighbourhood Shop'}
          </span>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">
            Pay {formatINR(tx.total_amount, tx.currency)}
          </h1>
        </div>
        <div className="flex items-center gap-2">
          <StatusPill status={tx.state} />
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

      {isCommitted ? (
        <div className="bg-[#FAF8F3] border border-[#89947D]/50 p-6 sm:p-8 space-y-4">
          <div className="inline-flex items-center gap-2 text-[#2F3A26] font-semibold text-sm">
            <CheckCircle2 className="w-5 h-5" /> Order Completed & Confirmed
          </div>
          <p className="text-sm text-[#30312E]/80">
            Your payment is verified and your order with {shopQuery.data?.name || 'the shop'} has been finalized.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link to={`/customer/orders/${tx.id}`}>
              <KshanButton variant="accent">View Receipt & Delivery Status</KshanButton>
            </Link>
            <Link to="/customer/orders">
              <KshanButton variant="secondary">All My Orders</KshanButton>
            </Link>
          </div>
        </div>
      ) : isCancelled ? (
        <div className="bg-[#FAF8F3] border border-[#C56C45]/40 p-6 space-y-3">
          <p className="text-sm text-[#8B3E1E] font-medium">This order was cancelled.</p>
          <Link to="/customer/discover">
            <KshanButton variant="secondary" size="sm">Explore Shops</KshanButton>
          </Link>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-7 space-y-5">
            {/* Step 1: Order Confirmation */}
            <section className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-xl">1. Order Confirmation</h2>
                {customerConfirmed ? (
                  <StatusPill status="CONFIRMED" tone="sage" />
                ) : shopkeeperApproved ? (
                  <StatusPill status="READY" tone="cobalt" />
                ) : (
                  <StatusPill status="AWAITING SHOP" tone="neutral" />
                )}
              </div>

              {!shopkeeperApproved && (
                <div className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/12 text-xs text-[#30312E]/80 flex items-start gap-2.5">
                  <Clock className="w-4 h-4 text-[#C56C45] shrink-0 mt-0.5" />
                  <div>
                    Waiting for <strong>{shopQuery.data?.name || 'the shopkeeper'}</strong> to review item availability and approve your final total. You can still adjust items in your{' '}
                    <Link to={`/customer/cart?tx=${tx.id}`} className="underline text-[#526B91]">
                      basket
                    </Link>.
                  </div>
                </div>
              )}

              {canCustomerConfirm && (
                <div className="space-y-3">
                  <p className="text-xs text-[#30312E]/80">
                    Please confirm your final order items and total ({formatINR(tx.total_amount, tx.currency)}).
                  </p>
                  <KshanButton variant="primary" onClick={handleConfirmOrder} disabled={busy}>
                    <ShieldCheck className="w-4 h-4" /> Confirm My Order
                  </KshanButton>
                </div>
              )}

              {customerConfirmed && (
                <p className="text-xs text-[#2F3A26] font-medium">
                  Your order confirmation is recorded.
                </p>
              )}
            </section>

            {/* Step 2: Payment */}
            <section className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-xl">2. Payment</h2>
                {payment && <StatusPill status={payment.status} />}
              </div>

              {!payment ? (
                <form onSubmit={handleStartPayment} className="space-y-4">
                  <div className="grid grid-cols-3 gap-2">
                    {(['UPI', 'CASH', 'STORE_CREDIT'] as PaymentMethod[]).map((method) => (
                      <button
                        key={method}
                        type="button"
                        onClick={() => setPrimaryMethod(method)}
                        className={`p-3 border text-left transition-colors cursor-pointer ${
                          primaryMethod === method
                            ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                            : 'bg-[#F3F0E8] text-[#20211F] border-[#20211F]/14 hover:bg-[#EAE5D9]'
                        }`}
                      >
                        <div className="text-xs font-semibold">
                          {method === 'UPI' ? 'UPI' : method === 'CASH' ? 'Cash' : 'Store Credit'}
                        </div>
                        <div className="text-[10px] opacity-75 mt-0.5">
                          {method === 'UPI'
                            ? 'GPay / PhonePe / Paytm'
                            : method === 'CASH'
                            ? 'Pay at counter or doorstep'
                            : 'Approved shop ledger'}
                        </div>
                      </button>
                    ))}
                  </div>

                  {primaryMethod !== 'CASH' && (
                    <label className="flex items-center gap-2 text-xs text-[#30312E]/80 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={splitCash}
                        onChange={(e) => {
                          setSplitCash(e.target.checked);
                          if (e.target.checked) {
                            const half = (Number(tx.total_amount) / 2).toFixed(2);
                            const rest = (Number(tx.total_amount) - Number(half)).toFixed(2);
                            setPrimaryAmount(half);
                            setCashAmount(rest);
                          }
                        }}
                      />
                      Split remaining amount with Cash
                    </label>
                  )}

                  {splitCash && (
                    <div className="grid grid-cols-2 gap-3">
                      <FieldLabel label={`${primaryMethod} Amount`}>
                        <input
                          value={primaryAmount}
                          onChange={(e) => setPrimaryAmount(e.target.value)}
                          className={inputClass}
                        />
                      </FieldLabel>
                      <FieldLabel label="Cash Amount">
                        <input
                          value={cashAmount}
                          onChange={(e) => setCashAmount(e.target.value)}
                          className={inputClass}
                        />
                      </FieldLabel>
                    </div>
                  )}

                  <KshanButton
                    type="submit"
                    variant="accent"
                    size="lg"
                    className="w-full"
                    disabled={busy || !shopkeeperApproved}
                  >
                    <CreditCard className="w-4 h-4" />
                    {shopkeeperApproved
                      ? `Pay ${formatINR(tx.total_amount, tx.currency)}`
                      : 'Available once shopkeeper approves bill'}
                  </KshanButton>
                </form>
              ) : (
                <div className="space-y-3">
                  <div className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/12 flex items-center justify-between text-xs">
                    <span>Paid so far</span>
                    <span className="font-mono-num font-semibold">
                      {formatINR(payment.settled_amount, payment.currency)} /{' '}
                      {formatINR(payment.total_due, payment.currency)}
                    </span>
                  </div>

                  {payment.components.map((comp) => (
                    <div
                      key={comp.id}
                      className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/14 space-y-2 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">
                          {comp.method === 'STORE_CREDIT' ? 'Store Credit' : comp.method} ·{' '}
                          {formatINR(comp.amount, payment.currency)}
                        </span>
                        <StatusPill status={comp.status} />
                      </div>
                      {comp.upi_intent_uri && comp.status === 'PENDING' && (
                        <div className="space-y-1.5">
                          <a
                            href={comp.upi_intent_uri}
                            className="inline-flex items-center gap-1.5 text-[#526B91] font-medium underline"
                          >
                            Open UPI App to Pay <ExternalLink className="w-3.5 h-3.5" />
                          </a>
                          <p className="text-[11px] text-[#30312E]/70">
                            Payment will mark as confirmed only after your UPI provider confirms settlement.
                          </p>
                        </div>
                      )}
                      {comp.method === 'CASH' && comp.status === 'PENDING' && (
                        <p className="text-[11px] text-[#30312E]/70">
                          Waiting for shopkeeper to confirm receipt of cash payment.
                        </p>
                      )}
                    </div>
                  ))}

                  <KshanButton variant="secondary" size="sm" onClick={refreshAll}>
                    <RefreshCw className="w-3.5 h-3.5" /> Check Payment Confirmation
                  </KshanButton>
                </div>
              )}
            </section>
          </div>

          {/* Right: Summary */}
          <aside className="lg:col-span-5 bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 space-y-4">
            <h2 className="font-display text-xl border-b border-[#20211F]/10 pb-3">
              Order Summary ({tx.items.length})
            </h2>
            <div className="space-y-2.5 text-sm">
              {tx.items.map((item) => (
                <div key={item.id} className="flex justify-between gap-2">
                  <span className="text-[#30312E]">
                    {item.product_name_snapshot}{' '}
                    <span className="text-xs text-[#30312E]/65">
                      × {item.quantity} {item.unit_snapshot}
                    </span>
                  </span>
                  <span className="font-mono-num shrink-0">
                    {formatINR(item.line_total, tx.currency)}
                  </span>
                </div>
              ))}
            </div>
            <dl className="pt-3 border-t border-[#20211F]/10 space-y-1.5 text-xs">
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
          </aside>
        </div>
      )}
    </div>
  );
};
