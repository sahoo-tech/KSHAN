import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CreditCard, RefreshCw, RotateCcw } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { paymentsApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatINR, shortId } from '@/utils/format';
import type { PaymentRead, PaymentStatus } from '@/types/api';

export const ShopPaymentsPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeShopId } = useShopWorkspace();
  const [statusFilter, setStatusFilter] = useState<'' | PaymentStatus>('');
  const [paymentId, setPaymentId] = useState('');
  const [payment, setPayment] = useState<PaymentRead | null>(null);
  const [reconcileResult, setReconcileResult] = useState<Record<string, unknown> | null>(null);
  const [refundAmt, setRefundAmt] = useState('');
  const [refundReason, setRefundReason] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const paymentsQuery = useQuery({
    queryKey: ['shop-payments', activeShopId, statusFilter],
    queryFn: () =>
      paymentsApi.listByShop(activeShopId!, {
        status: statusFilter || undefined,
        limit: 30,
      }),
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) return <NoShopNotice />;

  const shopPayments = paymentsQuery.data?.items || [];

  const loadPayment = async (id: string) => {
    setErr(null);
    setMsg(null);
    try {
      const p = await paymentsApi.get(id.trim());
      setPayment(p);
      setPaymentId(p.id);
    } catch (e: any) {
      setErr(e?.message || 'Unable to load payment.');
    }
  };

  const handleReconcile = async () => {
    setErr(null);
    try {
      const res = await paymentsApi.reconcile({
        shop_id: activeShopId,
        transaction_id: payment?.transaction_id || null,
      });
      setReconcileResult(res);
    } catch (e: any) {
      setErr(e?.message || 'Reconciliation failed.');
    }
  };

  const handleRefund = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payment || !refundAmt || !refundReason) return;
    setErr(null);
    try {
      const r = await paymentsApi.refund({
        payment_id: payment.id,
        amount: refundAmt,
        reason: refundReason,
      });
      setMsg(`Refund ${r.status} (${formatINR(r.amount)}).`);
      await qc.invalidateQueries({ queryKey: ['shop-payments'] });
      await loadPayment(payment.id);
    } catch (e: any) {
      setErr(e?.message || 'Refund failed.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#20211F]/14 pb-4">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
            Authoritative Payment Ledger
          </p>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">Payments & Reconciliation</h1>
        </div>
        <KshanButton variant="secondary" onClick={handleReconcile}>
          <RefreshCw className="w-4 h-4" /> Reconcile Shop Payments
        </KshanButton>
      </div>

      {msg && <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs">{msg}</div>}
      {err && <div className="p-3 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E]">{err}</div>}

      {reconcileResult && (
        <ArchitecturalPanel eyebrow="Reconciliation Report" title="Ledger Verification">
          <pre className="font-mono-num text-xs bg-[#20211F] text-[#F3F0E8] p-3 overflow-x-auto">
            {JSON.stringify(reconcileResult, null, 2)}
          </pre>
        </ArchitecturalPanel>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel
          className="lg:col-span-5"
          eyebrow={`Shop Ledger (${paymentsQuery.data?.total ?? 0})`}
          title="Payment Records"
          action={
            <select
              aria-label="Filter payments"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as '' | PaymentStatus)}
              className={`${inputClass} w-auto text-xs`}
            >
              <option value="">All Statuses</option>
              <option value="PENDING">Pending</option>
              <option value="PARTIAL">Partial</option>
              <option value="SETTLED">Settled</option>
              <option value="REFUNDED">Refunded</option>
            </select>
          }
        >
          <div className="flex gap-2 mb-4">
            <input
              value={paymentId}
              onChange={(e) => setPaymentId(e.target.value)}
              placeholder="Lookup Payment UUID"
              className={`${inputClass} font-mono-num text-xs`}
            />
            <KshanButton variant="primary" size="sm" onClick={() => loadPayment(paymentId)}>
              Load
            </KshanButton>
          </div>
          {paymentsQuery.isLoading ? (
            <p className="text-xs text-[#30312E]/65">Loading payments…</p>
          ) : shopPayments.length === 0 ? (
            <p className="text-xs text-[#30312E]/70">No payments recorded for this filter.</p>
          ) : (
            <div className="space-y-2 max-h-[420px] overflow-y-auto">
              {shopPayments.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setPayment(p)}
                  className={`w-full text-left p-3 border flex justify-between items-center cursor-pointer ${
                    payment?.id === p.id
                      ? 'bg-[#EAE5D9] border-[#20211F]'
                      : 'bg-[#F3F0E8] border-[#20211F]/12 hover:border-[#C56C45]'
                  }`}
                >
                  <div>
                    <div className="text-xs font-semibold font-mono-num">
                      {formatINR(p.settled_amount)} / {formatINR(p.total_due)}
                    </div>
                    <div className="font-mono-num text-[11px] text-[#30312E]/65">
                      Pay #{shortId(p.id)} · TX #{shortId(p.transaction_id)}
                    </div>
                  </div>
                  <StatusPill status={p.status} />
                </button>
              ))}
            </div>
          )}
        </ArchitecturalPanel>

        <ArchitecturalPanel className="lg:col-span-7" eyebrow="Payment Components & Refunds" title="Settlement Details">
          {!payment ? (
            <p className="text-sm text-[#30312E]/70">Select a payment record on the left to inspect split components, confirm cash, or issue a refund.</p>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <StatusPill status={payment.status} />
                <span className="font-mono-num text-sm">
                  Settled {formatINR(payment.settled_amount)} / {formatINR(payment.total_due)}
                </span>
              </div>

              <div className="space-y-2">
                {payment.components.map((c) => (
                  <div key={c.id} className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 flex items-center justify-between text-xs">
                    <div>
                      <div className="font-semibold inline-flex items-center gap-1.5">
                        <CreditCard className="w-3.5 h-3.5 text-[#526B91]" />
                        {c.method} · {formatINR(c.amount)}
                      </div>
                      <div className="font-mono-num text-[11px] text-[#30312E]/70">
                        Provider: {c.provider} {c.provider_ref ? `· ${c.provider_ref}` : ''}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusPill status={c.status} />
                      {c.status === 'PENDING' && (c.method === 'CASH' || c.method === 'STORE_CREDIT') && (
                        <KshanButton
                          size="sm"
                          variant="accent"
                          onClick={async () => {
                            const updated = await paymentsApi.confirm({
                              payment_id: payment.id,
                              component_id: c.id,
                              cash_received_by_shopkeeper: c.method === 'CASH',
                              store_credit_approved_override: c.method === 'STORE_CREDIT',
                            });
                            setPayment(updated);
                            await qc.invalidateQueries({ queryKey: ['shop-payments'] });
                          }}
                        >
                          Confirm {c.method}
                        </KshanButton>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <form onSubmit={handleRefund} className="pt-4 border-t border-[#20211F]/12 space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wider">Issue Refund</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <FieldLabel label="Refund Amount">
                    <input type="number" step="0.01" value={refundAmt} onChange={(e) => setRefundAmt(e.target.value)} className={inputClass} required />
                  </FieldLabel>
                  <FieldLabel label="Reason">
                    <input value={refundReason} onChange={(e) => setRefundReason(e.target.value)} className={inputClass} placeholder="Damaged item" required />
                  </FieldLabel>
                </div>
                <KshanButton type="submit" variant="secondary">
                  <RotateCcw className="w-4 h-4" /> Submit Refund
                </KshanButton>
              </form>
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};
