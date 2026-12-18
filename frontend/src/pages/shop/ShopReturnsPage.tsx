import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { RotateCcw } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { returnsApi, transactionsApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatINR, shortId } from '@/utils/format';
import type { ItemCondition, ReturnRequestRead, ReturnStatus, ReturnType, TransactionRead } from '@/types/api';

export const ShopReturnsPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeShopId } = useShopWorkspace();
  const [statusFilter, setStatusFilter] = useState<'' | ReturnStatus>('');
  const [txIdInput, setTxIdInput] = useState('');
  const [loadedTx, setLoadedTx] = useState<TransactionRead | null>(null);
  const [returnType, setReturnType] = useState<ReturnType>('PARTIAL_RETURN');
  const [reason, setReason] = useState('');
  const [selectedItemId, setSelectedItemId] = useState('');
  const [returnQty, setReturnQty] = useState('1');
  const [activeReturn, setActiveReturn] = useState<ReturnRequestRead | null>(null);
  const [condition, setCondition] = useState<ItemCondition>('RESELLABLE');
  const [settlementMode, setSettlementMode] = useState<'REFUND' | 'STORE_CREDIT' | 'EXCHANGE'>('REFUND');
  const [err, setErr] = useState<string | null>(null);

  const returnsQuery = useQuery({
    queryKey: ['shop-returns', activeShopId, statusFilter],
    queryFn: () =>
      returnsApi.listShopReturns(activeShopId!, {
        status: statusFilter || undefined,
        limit: 30,
      }),
    enabled: Boolean(activeShopId),
  });

  const committedTxsQuery = useQuery({
    queryKey: ['shop-transactions', activeShopId, 'committed-for-returns'],
    queryFn: () => transactionsApi.listByShop(activeShopId!, { state: 'COMMITTED', limit: 25 }),
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) return <NoShopNotice />;

  const shopReturns = returnsQuery.data?.items || [];
  const committedTxs = committedTxsQuery.data?.items || [];

  const handleLoadTx = async (idOverride?: string) => {
    const id = (idOverride ?? txIdInput).trim();
    if (!id) return;
    setErr(null);
    try {
      const tx = await transactionsApi.get(id);
      setLoadedTx(tx);
      setTxIdInput(tx.id);
      if (tx.items[0]) setSelectedItemId(tx.items[0].id);
    } catch (e: any) {
      setErr(e?.message || 'Unable to load transaction.');
    }
  };

  const handleCreateReturn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!loadedTx || !selectedItemId) return;
    setErr(null);
    try {
      const ret = await returnsApi.create({
        original_transaction_id: loadedTx.id,
        return_type: returnType,
        reason: reason.trim() || 'Customer return',
        items: [{ original_item_id: selectedItemId, quantity: returnQty }],
      });
      setActiveReturn(ret);
      await qc.invalidateQueries({ queryKey: ['shop-returns'] });
    } catch (e: any) {
      setErr(e?.message || 'Unable to create return request.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
          Reverse Logistics & Condition Inspection
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Returns & Exchanges</h1>
      </div>

      {err && <div className="p-3 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E]">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel className="lg:col-span-5" eyebrow="Initiate Return" title="From Committed Transaction">
          {committedTxs.length > 0 && (
            <div className="mb-3">
              <FieldLabel label="Pick Committed Order">
                <select
                  value={loadedTx?.id || ''}
                  onChange={(e) => handleLoadTx(e.target.value)}
                  className={inputClass}
                >
                  <option value="">Select transaction…</option>
                  {committedTxs.map((t) => (
                    <option key={t.id} value={t.id}>
                      #{shortId(t.id)} · {formatINR(t.total_amount, t.currency)} ({t.items.length} item)
                    </option>
                  ))}
                </select>
              </FieldLabel>
            </div>
          )}

          <div className="flex gap-2 mb-4">
            <input
              value={txIdInput}
              onChange={(e) => setTxIdInput(e.target.value)}
              placeholder="Or paste Committed Transaction UUID"
              className={`${inputClass} font-mono-num text-xs`}
            />
            <KshanButton variant="primary" size="sm" onClick={() => handleLoadTx()}>
              Load TX
            </KshanButton>
          </div>

          {loadedTx && (
            <form onSubmit={handleCreateReturn} className="space-y-3">
              <FieldLabel label="Item to Return">
                <select value={selectedItemId} onChange={(e) => setSelectedItemId(e.target.value)} className={inputClass} required>
                  {loadedTx.items.map((it) => (
                    <option key={it.id} value={it.id}>
                      {it.product_name_snapshot} (qty {it.quantity} · {formatINR(it.line_total)})
                    </option>
                  ))}
                </select>
              </FieldLabel>
              <div className="grid grid-cols-2 gap-2">
                <FieldLabel label="Return Type">
                  <select value={returnType} onChange={(e) => setReturnType(e.target.value as ReturnType)} className={inputClass}>
                    <option value="PARTIAL_RETURN">Partial Return</option>
                    <option value="FULL_RETURN">Full Return</option>
                    <option value="EXCHANGE">Exchange</option>
                  </select>
                </FieldLabel>
                <FieldLabel label="Quantity">
                  <input type="number" step="0.001" value={returnQty} onChange={(e) => setReturnQty(e.target.value)} className={inputClass} required />
                </FieldLabel>
              </div>
              <FieldLabel label="Reason">
                <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Damaged packaging or wrong size" className={inputClass} required />
              </FieldLabel>
              <KshanButton type="submit" variant="accent" className="w-full">
                <RotateCcw className="w-4 h-4" /> Create Return Request
              </KshanButton>
            </form>
          )}
        </ArchitecturalPanel>

        <ArchitecturalPanel
          className="lg:col-span-7"
          eyebrow={`Inspection & Settlement (${returnsQuery.data?.total ?? 0})`}
          title="Return Requests"
          action={
            <select
              aria-label="Filter returns"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as '' | ReturnStatus)}
              className={`${inputClass} w-auto text-xs`}
            >
              <option value="">All Statuses</option>
              <option value="REQUESTED">Requested</option>
              <option value="APPROVED">Approved</option>
              <option value="INSPECTED">Inspected</option>
              <option value="COMPLETED">Completed</option>
            </select>
          }
        >
          {shopReturns.length > 0 && (
            <div className="space-y-2 mb-4 max-h-56 overflow-y-auto">
              {shopReturns.map((rr) => (
                <button
                  key={rr.id}
                  type="button"
                  onClick={() => setActiveReturn(rr)}
                  className={`w-full text-left p-3 border flex justify-between items-center text-xs cursor-pointer ${
                    activeReturn?.id === rr.id
                      ? 'bg-[#EAE5D9] border-[#20211F]'
                      : 'bg-[#F3F0E8] border-[#20211F]/12 hover:border-[#C56C45]'
                  }`}
                >
                  <span>
                    {rr.return_type} · {rr.reason} · TX #{shortId(rr.original_transaction_id)}
                  </span>
                  <StatusPill status={rr.status} />
                </button>
              ))}
            </div>
          )}

          {!activeReturn ? (
            <p className="text-sm text-[#30312E]/70">
              Select a return request above (or create one from the left) to approve, inspect condition, and settle.
            </p>
          ) : (
            <div className="space-y-4 pt-3 border-t border-[#20211F]/12">
              <div className="flex items-center justify-between">
                <span className="font-mono-num text-xs">Return #{shortId(activeReturn.id)}</span>
                <StatusPill status={activeReturn.status} />
              </div>

              {activeReturn.status === 'REQUESTED' && (
                <KshanButton
                  variant="primary"
                  onClick={async () => {
                    const updated = await returnsApi.approve(activeReturn.id);
                    setActiveReturn(updated);
                    await qc.invalidateQueries({ queryKey: ['shop-returns'] });
                  }}
                >
                  1. Approve Return
                </KshanButton>
              )}

              {activeReturn.status === 'APPROVED' && activeReturn.items[0] && (
                <div className="space-y-3 p-3 bg-[#F3F0E8] border border-[#20211F]/14">
                  <FieldLabel label="Physical Condition Inspection">
                    <select value={condition} onChange={(e) => setCondition(e.target.value as ItemCondition)} className={inputClass}>
                      <option value="RESELLABLE">RESELLABLE (restocks available qty)</option>
                      <option value="DAMAGED">DAMAGED (isolated to damaged qty)</option>
                      <option value="EXPIRED">EXPIRED (isolated)</option>
                      <option value="DEFECTIVE">DEFECTIVE (isolated)</option>
                    </select>
                  </FieldLabel>
                  <KshanButton
                    variant="accent"
                    onClick={async () => {
                      const updated = await returnsApi.inspect(activeReturn.id, [
                        { return_item_id: activeReturn.items[0].id, condition },
                      ]);
                      setActiveReturn(updated);
                      await qc.invalidateQueries({ queryKey: ['shop-returns'] });
                    }}
                  >
                    2. Record Inspection
                  </KshanButton>
                </div>
              )}

              {activeReturn.status === 'INSPECTED' && (
                <div className="space-y-3 p-3 bg-[#F3F0E8] border border-[#20211F]/14">
                  <FieldLabel label="Settlement Mode">
                    <select value={settlementMode} onChange={(e) => setSettlementMode(e.target.value as any)} className={inputClass}>
                      <option value="REFUND">REFUND</option>
                      <option value="STORE_CREDIT">STORE CREDIT</option>
                      <option value="EXCHANGE">EXCHANGE</option>
                    </select>
                  </FieldLabel>
                  <KshanButton
                    variant="primary"
                    onClick={async () => {
                      const updated = await returnsApi.complete(activeReturn.id, settlementMode);
                      setActiveReturn(updated);
                      await qc.invalidateQueries({ queryKey: ['shop-returns'] });
                    }}
                  >
                    3. Complete Return Settlement
                  </KshanButton>
                </div>
              )}

              {activeReturn.status === 'COMPLETED' && (
                <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs font-mono-num">
                  Completed · Refund: {formatINR(activeReturn.refund_amount)} · Store Credit:{' '}
                  {formatINR(activeReturn.store_credit_issued)}
                </div>
              )}
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};
