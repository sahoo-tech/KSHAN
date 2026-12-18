import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Camera,
  CheckCircle2,
  CreditCard,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Truck,
  Wifi,
  WifiOff,
  XCircle,
} from 'lucide-react';
import {
  logisticsApi,
  paymentsApi,
  productsApi,
  transactionsApi,
} from '@/services/api/endpoints';
import { kshanDb } from '@/services/storage/kshanDb';
import { useTransactionSync } from '@/hooks/useTransactionSync';
import {
  ArchitecturalPanel,
  FieldLabel,
  KshanButton,
  StatusPill,
  inputClass,
} from '@/components/ui/Primitives';
import { formatDateTime, formatINR, formatQty, shortId } from '@/utils/format';
import type {
  AttestationChallengeRead,
  PackingVerificationResponse,
  PaymentMethod,
  PaymentRead,
} from '@/types/api';

/**
 * Operational Shopkeeper transaction workbench.
 * Retains full visibility into basket versions, event sequences, cryptographic digests,
 * split payment capture/confirmation, packing verification, commit, and dispatch.
 */
export const ShopkeeperTransactionWorkbench: React.FC<{
  transactionId: string;
}> = ({ transactionId }) => {
  const {
    tx,
    txQuery,
    payment,
    deviceId,
    online,
    wsState,
    liveEvents,
    offlineOps,
    notice,
    setNotice,
    error,
    setError,
    busy,
    refreshAll,
    runAction,
    addItem,
    updateItemQty,
    syncOfflineQueue,
    initiatePayment,
  } = useTransactionSync(transactionId);

  const [selectedProductId, setSelectedProductId] = useState('');
  const [itemQty, setItemQty] = useState('1');
  const [spokenResolve, setSpokenResolve] = useState('');
  const [discountInput, setDiscountInput] = useState('0');
  const [challenge, setChallenge] = useState<AttestationChallengeRead | null>(null);
  const [packingResult, setPackingResult] = useState<PackingVerificationResponse | null>(null);

  const [localPaymentOverride, setLocalPaymentOverride] = useState<PaymentRead | null>(null);
  const activePayment = localPaymentOverride || payment;

  const [payMethodA, setPayMethodA] = useState<PaymentMethod>('UPI');
  const [payAmtA, setPayAmtA] = useState('');
  const [payMethodB, setPayMethodB] = useState<PaymentMethod>('CASH');
  const [payAmtB, setPayAmtB] = useState('');
  const [paymentIdLookup, setPaymentIdLookup] = useState('');

  const [deliveryAddr, setDeliveryAddr] = useState('');
  const [createdDeliveryId, setCreatedDeliveryId] = useState<string | null>(null);
  const [devOtpPreview, setDevOtpPreview] = useState<string | null>(null);

  const productsQuery = useQuery({
    queryKey: ['shop-products', tx?.shop_id],
    queryFn: () => productsApi.list(tx!.shop_id, { limit: 200 }),
    enabled: Boolean(tx?.shop_id),
  });

  const eventsQuery = useQuery({
    queryKey: ['transaction-events', transactionId],
    queryFn: () => transactionsApi.events(transactionId, 0),
    enabled: Boolean(tx),
  });

  useEffect(() => {
    if (tx && (!payAmtA || Number(payAmtA) === 0)) {
      setPayAmtA(tx.total_amount);
    }
    if (tx?.delivery_address && !deliveryAddr) {
      setDeliveryAddr(tx.delivery_address);
    }
  }, [tx, payAmtA, deliveryAddr]);

  const handleQuickResolveAdd = async () => {
    if (!tx || !spokenResolve.trim()) return;
    setError(null);
    try {
      const res = await productsApi.resolve({
        shop_id: tx.shop_id,
        spoken_text: spokenResolve.trim(),
      });
      if (res.candidates.length === 0) {
        setError('No matching product found for spoken/text query.');
        return;
      }
      const top = res.candidates[0];
      setSelectedProductId(top.product_id);
      if (res.parsed_quantity) setItemQty(String(res.parsed_quantity));
      setNotice(
        `Matched "${top.name}" (${Math.round(top.confidence * 100)}% conf)${
          res.requires_confirmation ? ' — confirm quantity and tap Add Item.' : '.'
        }`
      );
    } catch (err: any) {
      setError(err?.message || 'Resolution failed.');
    }
  };

  const handleAddItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tx || !selectedProductId || !itemQty) return;
    await addItem(selectedProductId, itemQty);
  };

  const handleApprove = async () => {
    if (!tx) return;
    await runAction(async () => {
      await transactionsApi.approve(tx.id, {
        expected_version: tx.current_version,
        device_id: deviceId,
        discount_amount: discountInput && Number(discountInput) > 0 ? discountInput : undefined,
      });
      const ch = await transactionsApi.attestationChallenge(tx.id);
      setChallenge(ch);
      setNotice('Basket approved. Ready for two-party attestation.');
    });
  };

  const handleAttest = async () => {
    if (!tx) return;
    await runAction(async () => {
      await transactionsApi.attest(tx.id, {
        basket_version: tx.current_version,
        party: 'SHOPKEEPER',
        device_id: deviceId,
        confirmation_method: 'DEVICE_TAP_SIGNED',
      });
      setNotice(`Shopkeeper attestation recorded for basket v${tx.current_version}.`);
    });
  };

  const handleInitiatePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tx) return;
    const components: Array<{ method: PaymentMethod; amount: string }> = [];
    if (Number(payAmtA) > 0) components.push({ method: payMethodA, amount: payAmtA });
    if (Number(payAmtB) > 0) components.push({ method: payMethodB, amount: payAmtB });
    if (components.length === 0) return;

    const pay = await initiatePayment(components);
    if (pay) {
      setLocalPaymentOverride(pay);
      setNotice('Payment initiated. Confirm cash/credit or await authoritative UPI webhook.');
    }
  };

  const handleConfirmCashComponent = async (componentId: string, method: PaymentMethod) => {
    if (!activePayment) return;
    await runAction(async () => {
      const updated = await paymentsApi.confirm({
        payment_id: activePayment.id,
        component_id: componentId,
        cash_received_by_shopkeeper: method === 'CASH',
        store_credit_approved_override: method === 'STORE_CREDIT',
      });
      setLocalPaymentOverride(updated);
      setNotice(`${method} component confirmed by backend.`);
    });
  };

  const handleCommit = async () => {
    if (!tx) return;
    await runAction(async () => {
      await transactionsApi.commit(tx.id, {
        expected_version: tx.current_version,
        device_id: deviceId,
      });
      setNotice('Transaction COMMITTED! Inventory deducted exactly once.');
    });
  };

  const handleVerifyPacking = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !tx) return;
    await runAction(async () => {
      const res = await transactionsApi.verifyPacking(tx.id, file, {
        deviceId,
        manualConfirmed: true,
      });
      setPackingResult(res);
      setNotice(`Packing evidence logged (${res.processing_status}).`);
    });
    e.target.value = '';
  };

  const handleCreateDelivery = async () => {
    if (!tx || !deliveryAddr.trim()) return;
    await runAction(async () => {
      const deliv = await logisticsApi.createDelivery({
        transaction_id: tx.id,
        delivery_address: deliveryAddr.trim(),
        destination_lat: 12.978,
        destination_lng: 77.64,
      });
      setCreatedDeliveryId(deliv.id);
      setDevOtpPreview(deliv.dev_otp_preview || null);
      await kshanDb.indexEntity({
        kind: 'delivery',
        id: deliv.id,
        shopId: tx.shop_id,
        label: deliv.delivery_address,
        status: deliv.status,
      });
      setNotice(`Delivery order created (${shortId(deliv.id)}).`);
    });
  };

  if (txQuery.isLoading) {
    return <p className="text-sm text-[#30312E]/70">Loading transaction {shortId(transactionId)}…</p>;
  }

  if (!tx) {
    return (
      <ArchitecturalPanel eyebrow="Transaction Error" title="Unable to load transaction">
        <p className="text-sm text-[#9E3F33]">
          {(txQuery.error as any)?.message || 'Not found or unauthorized.'}
        </p>
      </ArchitecturalPanel>
    );
  }

  const products = productsQuery.data?.items || [];
  const canEditBasket = ['CREATED', 'ACTIVE', 'VALIDATING'].includes(tx.state);
  const canApprove = ['CREATED', 'ACTIVE', 'VALIDATING'].includes(tx.state);
  const canAttest = ['APPROVED', 'PAYMENT_PENDING', 'PARTIALLY_PAID', 'PAID'].includes(tx.state);
  const currentAttestations = tx.attestations.filter((a) => a.basket_version === tx.current_version);
  const hasCustomerAttest = currentAttestations.some((a) => a.party === 'CUSTOMER');
  const hasShopkeeperAttest = currentAttestations.some((a) => a.party === 'SHOPKEEPER');
  const canCommit =
    ['APPROVED', 'PARTIALLY_PAID', 'PAID'].includes(tx.state) &&
    hasCustomerAttest &&
    hasShopkeeperAttest;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#20211F]/14 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill status={tx.state} />
            <span className="font-mono-num text-xs px-2 py-0.5 bg-[#EAE5D9] border border-[#20211F]/14">
              v{tx.current_version}
            </span>
            <span className="font-mono-num text-xs px-2 py-0.5 bg-[#FAF8F3] border border-[#20211F]/14">
              seq #{tx.last_event_seq}
            </span>
            <span
              className={`inline-flex items-center gap-1 font-mono-num text-[11px] px-2 py-0.5 border ${
                wsState === 'CONNECTED'
                  ? 'bg-[#89947D]/18 border-[#89947D]/45 text-[#2F3A26]'
                  : 'bg-[#C56C45]/12 border-[#C56C45]/35 text-[#8B3E1E]'
              }`}
            >
              {online ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
              WS: {wsState}
            </span>
          </div>
          <h1 className="font-display text-3xl sm:text-4xl mt-2">
            Transaction Workbench · {formatINR(tx.total_amount, tx.currency)}
          </h1>
          <p className="font-mono-num text-xs text-[#30312E]/70 mt-1">
            TX: {tx.id} · {tx.fulfillment_type}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <KshanButton variant="secondary" size="sm" onClick={refreshAll}>
            <RefreshCw className="w-3.5 h-3.5" /> Refresh State
          </KshanButton>
        </div>
      </div>

      {notice && (
        <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs text-[#2F3A26] font-medium">
          {notice}
        </div>
      )}
      {error && (
        <div role="alert" className="p-3 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E] font-medium">
          {error}
        </div>
      )}

      {offlineOps.length > 0 && (
        <ArchitecturalPanel eyebrow="IndexedDB Offline Queue" title="Pending Local Operations">
          <div className="space-y-2">
            {offlineOps.map((op) => (
              <div key={op.operation_id} className="flex items-center justify-between text-xs p-2.5 bg-[#F3F0E8] border border-[#20211F]/12">
                <span className="font-mono-num">
                  #{op.sequence_num} {op.op_type} ({op.operation_id})
                </span>
                <StatusPill status={op.sync_state} />
              </div>
            ))}
            {online && offlineOps.some((o) => o.sync_state !== 'SYNCED') && (
              <KshanButton variant="accent" size="sm" onClick={syncOfflineQueue} disabled={busy}>
                Sync Queued Operations to Backend
              </KshanButton>
            )}
          </div>
        </ArchitecturalPanel>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-6">
          <ArchitecturalPanel eyebrow="Line Items" title={`Basket (${tx.items.length})`}>
            {tx.items.length === 0 ? (
              <p className="text-sm text-[#30312E]/70">No items in basket yet. Add products below.</p>
            ) : (
              <div className="space-y-2.5">
                {tx.items.map((item) => (
                  <div
                    key={item.id}
                    className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/14 flex items-center justify-between gap-3"
                  >
                    <div>
                      <div className="text-sm font-semibold">{item.product_name_snapshot}</div>
                      <div className="font-mono-num text-xs text-[#30312E]/75">
                        {formatINR(item.unit_price, tx.currency)} / {item.unit_snapshot} · Reserved:{' '}
                        {formatQty(item.reserved_qty)}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {canEditBasket && (
                        <div className="inline-flex items-center border border-[#20211F]/20 bg-[#FAF8F3]">
                          <button
                            type="button"
                            className="px-2.5 py-1 text-sm cursor-pointer"
                            onClick={() => updateItemQty(item.id, Math.max(0.5, Number(item.quantity) - 1))}
                            disabled={busy}
                          >
                            −
                          </button>
                          <span className="px-2.5 font-mono-num text-xs">
                            {formatQty(item.quantity, item.unit_snapshot)}
                          </span>
                          <button
                            type="button"
                            className="px-2.5 py-1 text-sm cursor-pointer"
                            onClick={() => updateItemQty(item.id, Number(item.quantity) + 1)}
                            disabled={busy}
                          >
                            +
                          </button>
                        </div>
                      )}
                      <div className="font-mono-num text-sm font-semibold min-w-[78px] text-right">
                        {formatINR(item.line_total, tx.currency)}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <dl className="mt-4 pt-4 border-t border-[#20211F]/12 space-y-1.5 text-sm">
              <div className="flex justify-between">
                <dt className="text-[#30312E]/75">Subtotal</dt>
                <dd className="font-mono-num">{formatINR(tx.subtotal_amount, tx.currency)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#30312E]/75">Tax</dt>
                <dd className="font-mono-num">{formatINR(tx.tax_amount, tx.currency)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-[#30312E]/75">Discount</dt>
                <dd className="font-mono-num">−{formatINR(tx.discount_amount, tx.currency)}</dd>
              </div>
              <div className="flex justify-between text-base font-semibold pt-1.5 border-t border-[#20211F]/10">
                <dt>Authoritative Total</dt>
                <dd className="font-mono-num">{formatINR(tx.total_amount, tx.currency)}</dd>
              </div>
            </dl>
          </ArchitecturalPanel>

          {canEditBasket && (
            <ArchitecturalPanel eyebrow="Add to Shared Basket" title="Smart Resolve or Catalog Pick">
              <div className="flex gap-2 mb-4">
                <input
                  value={spokenResolve}
                  onChange={(e) => setSpokenResolve(e.target.value)}
                  placeholder='Spoken or text match (e.g. "do kilo chawal")'
                  className={inputClass}
                />
                <KshanButton variant="secondary" onClick={handleQuickResolveAdd}>
                  <Sparkles className="w-4 h-4 text-[#C56C45]" /> Resolve
                </KshanButton>
              </div>

              <form onSubmit={handleAddItem} className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
                <div className="sm:col-span-6">
                  <FieldLabel label="Product">
                    <select
                      aria-label="Basket Product"
                      value={selectedProductId}
                      onChange={(e) => setSelectedProductId(e.target.value)}
                      className={inputClass}
                      required
                    >
                      <option value="">Select product…</option>
                      {products.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} — {formatINR(p.selling_price)}/{p.unit}
                        </option>
                      ))}
                    </select>
                  </FieldLabel>
                </div>
                <div className="sm:col-span-3">
                  <FieldLabel label="Qty">
                    <input
                      type="number"
                      step="0.001"
                      value={itemQty}
                      onChange={(e) => setItemQty(e.target.value)}
                      className={inputClass}
                      required
                    />
                  </FieldLabel>
                </div>
                <div className="sm:col-span-3">
                  <KshanButton type="submit" variant="primary" className="w-full" disabled={busy}>
                    <Plus className="w-4 h-4" /> Add Item
                  </KshanButton>
                </div>
              </form>
            </ArchitecturalPanel>
          )}
        </div>

        <div className="lg:col-span-5 space-y-6">
          <ArchitecturalPanel eyebrow="Verification" title="Approval & Two-Party Attestation">
            <div className="space-y-4">
              {canApprove && (
                <div className="flex items-end gap-2">
                  <div className="flex-1">
                    <FieldLabel label="Basket Discount (INR)">
                      <input
                        type="number"
                        step="0.01"
                        value={discountInput}
                        onChange={(e) => setDiscountInput(e.target.value)}
                        className={inputClass}
                      />
                    </FieldLabel>
                  </div>
                  <KshanButton variant="accent" onClick={handleApprove} disabled={busy}>
                    Approve v{tx.current_version}
                  </KshanButton>
                </div>
              )}

              {challenge && (
                <div className="p-3 bg-[#F3F0E8] border border-[#20211F]/14 font-mono-num text-[11px] break-all">
                  Digest (v{challenge.basket_version}): {challenge.canonical_digest}
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                {canAttest && (
                  <KshanButton variant="primary" size="sm" onClick={handleAttest} disabled={busy}>
                    <ShieldCheck className="w-4 h-4" /> Attest as SHOPKEEPER
                  </KshanButton>
                )}
                <label className="inline-flex items-center gap-1.5 px-3 py-2 text-xs bg-[#FAF8F3] border border-[#20211F]/20 cursor-pointer">
                  <Camera className="w-3.5 h-3.5 text-[#526B91]" /> Verify Packing Photo
                  <input type="file" accept="image/*" className="hidden" onChange={handleVerifyPacking} />
                </label>
              </div>

              {packingResult && (
                <div className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/12 text-xs">
                  Packing: <strong>{packingResult.processing_status}</strong> (conf{' '}
                  {(packingResult.confidence * 100).toFixed(0)}%)
                </div>
              )}

              {tx.attestations.length > 0 && (
                <div className="space-y-1.5 pt-2 border-t border-[#20211F]/10">
                  {tx.attestations.map((att) => (
                    <div key={att.id} className="flex items-center justify-between text-xs p-2 bg-[#89947D]/14 border border-[#89947D]/35">
                      <span className="font-semibold">
                        {att.party} Attested (v{att.basket_version})
                      </span>
                      <span className="font-mono-num text-[10px]">
                        {att.canonical_digest.slice(0, 12)}…
                      </span>
                    </div>
                  ))}
                </div>
              )}

              <div className="pt-2 border-t border-[#20211F]/10 text-[11px] space-y-1">
                <div className="flex justify-between">
                  <span>Customer Attestation (v{tx.current_version})</span>
                  <span className="font-mono-num">{hasCustomerAttest ? 'VERIFIED' : 'PENDING'}</span>
                </div>
                <div className="flex justify-between">
                  <span>Shopkeeper Attestation (v{tx.current_version})</span>
                  <span className="font-mono-num">{hasShopkeeperAttest ? 'VERIFIED' : 'PENDING'}</span>
                </div>
                {!hasCustomerAttest && (
                  <p className="text-[#526B91] pt-1">
                    Customer share link:{' '}
                    <span className="font-mono-num select-all">/customer/checkout/{tx.id}</span>
                  </p>
                )}
              </div>
            </div>
          </ArchitecturalPanel>

          <ArchitecturalPanel eyebrow="Authoritative Payment" title="Split Payment & Capture">
            {!activePayment ? (
              <form onSubmit={handleInitiatePayment} className="space-y-3">
                <div className="grid grid-cols-2 gap-2">
                  <select
                    aria-label="Payment Method 1"
                    value={payMethodA}
                    onChange={(e) => setPayMethodA(e.target.value as PaymentMethod)}
                    className={inputClass}
                  >
                    <option value="UPI">UPI</option>
                    <option value="CASH">CASH</option>
                    <option value="STORE_CREDIT">STORE CREDIT</option>
                  </select>
                  <input
                    aria-label="Payment Amount 1"
                    value={payAmtA}
                    onChange={(e) => setPayAmtA(e.target.value)}
                    placeholder="Amount"
                    className={inputClass}
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <select
                    value={payMethodB}
                    onChange={(e) => setPayMethodB(e.target.value as PaymentMethod)}
                    className={inputClass}
                  >
                    <option value="CASH">CASH</option>
                    <option value="UPI">UPI</option>
                    <option value="STORE_CREDIT">STORE CREDIT</option>
                  </select>
                  <input
                    value={payAmtB}
                    onChange={(e) => setPayAmtB(e.target.value)}
                    placeholder="Split 2 (opt)"
                    className={inputClass}
                  />
                </div>
                <KshanButton type="submit" variant="primary" className="w-full" disabled={busy}>
                  <CreditCard className="w-4 h-4" /> Initiate Payment
                </KshanButton>

                <div className="pt-2 border-t border-[#20211F]/10 flex gap-2">
                  <input
                    value={paymentIdLookup}
                    onChange={(e) => setPaymentIdLookup(e.target.value)}
                    placeholder="Or load Payment UUID"
                    className={`${inputClass} text-xs font-mono-num`}
                  />
                  <KshanButton
                    size="sm"
                    variant="secondary"
                    onClick={async () => {
                      if (!paymentIdLookup.trim()) return;
                      try {
                        setLocalPaymentOverride(await paymentsApi.get(paymentIdLookup.trim()));
                      } catch (err: any) {
                        setError(err?.message || 'Payment not found');
                      }
                    }}
                  >
                    Load
                  </KshanButton>
                </div>
              </form>
            ) : (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <StatusPill status={activePayment.status} />
                  <span className="font-mono-num text-xs">
                    Settled {formatINR(activePayment.settled_amount)} /{' '}
                    {formatINR(activePayment.total_due)}
                  </span>
                </div>
                {activePayment.components.map((comp) => (
                  <div key={comp.id} className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">
                        {comp.method} · {formatINR(comp.amount)}
                      </span>
                      <StatusPill status={comp.status} />
                    </div>
                    {comp.upi_intent_uri && (
                      <p className="font-mono-num text-[10px] break-all text-[#526B91]">
                        {comp.upi_intent_uri}
                      </p>
                    )}
                    {comp.status === 'PENDING' &&
                      (comp.method === 'CASH' || comp.method === 'STORE_CREDIT') && (
                        <KshanButton
                          size="sm"
                          variant="accent"
                          onClick={() => handleConfirmCashComponent(comp.id, comp.method)}
                          disabled={busy}
                        >
                          Confirm {comp.method} Received
                        </KshanButton>
                      )}
                  </div>
                ))}
                <KshanButton size="sm" variant="secondary" onClick={refreshAll}>
                  Refresh Payment Status
                </KshanButton>
              </div>
            )}
          </ArchitecturalPanel>

          <ArchitecturalPanel eyebrow="Atomic Commit" title="Finalization & Fulfillment">
            <div className="space-y-3">
              {canCommit && (
                <KshanButton variant="accent" size="lg" className="w-full" onClick={handleCommit} disabled={busy}>
                  <CheckCircle2 className="w-4 h-4" /> Commit Transaction
                </KshanButton>
              )}

              {!['COMMITTED', 'CANCELLED', 'RETURNED'].includes(tx.state) && (
                <KshanButton
                  variant="danger"
                  size="sm"
                  className="w-full"
                  onClick={() =>
                    runAction(async () => {
                      await transactionsApi.cancel(tx.id, {
                        expected_version: tx.current_version,
                        reason: 'Cancelled by shopkeeper',
                      });
                    })
                  }
                  disabled={busy}
                >
                  <XCircle className="w-4 h-4" /> Cancel Transaction
                </KshanButton>
              )}

              {tx.state === 'COMMITTED' && (
                <div className="pt-3 border-t border-[#20211F]/12 space-y-2.5">
                  <FieldLabel label="Dispatch Delivery Address">
                    <input
                      value={deliveryAddr}
                      onChange={(e) => setDeliveryAddr(e.target.value)}
                      placeholder="42 Indiranagar, Bengaluru"
                      className={inputClass}
                    />
                  </FieldLabel>
                  <KshanButton variant="primary" className="w-full" onClick={handleCreateDelivery} disabled={busy}>
                    <Truck className="w-4 h-4" /> Create Delivery Order
                  </KshanButton>
                  {createdDeliveryId && (
                    <div className="p-2.5 bg-[#89947D]/18 border border-[#89947D]/45 text-xs font-mono-num">
                      Delivery ID: {createdDeliveryId}
                      {devOtpPreview && <div>Customer Handover OTP: {devOtpPreview}</div>}
                    </div>
                  )}
                </div>
              )}
            </div>
          </ArchitecturalPanel>

          <ArchitecturalPanel eyebrow="Audit Ledger" title="Transaction Events">
            <div className="space-y-1.5 max-h-56 overflow-y-auto">
              {[...liveEvents, ...(eventsQuery.data || [])].slice(0, 15).map((ev, i) => (
                <div key={`${ev.seq_num}-${i}`} className="p-2 bg-[#F3F0E8] border border-[#20211F]/10 text-xs flex justify-between gap-2">
                  <span className="font-mono-num">
                    #{ev.seq_num} {ev.event_type}
                  </span>
                  <span className="font-mono-num text-[10px] text-[#30312E]/65">
                    {formatDateTime(ev.created_at)}
                  </span>
                </div>
              ))}
            </div>
          </ArchitecturalPanel>
        </div>
      </div>
    </div>
  );
};
