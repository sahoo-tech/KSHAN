import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, AlertCircle, CheckSquare, PackageCheck } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { inventoryApi, productsApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatDateTime, formatQty } from '@/utils/format';
import type { MovementType } from '@/types/api';

export const ShopInventoryPage: React.FC = () => {
  const { activeShopId } = useShopWorkspace();
  const qc = useQueryClient();

  const [selectedProductId, setSelectedProductId] = useState<string>('');
  const [opMode, setOpMode] = useState<'receive' | 'adjust' | 'count'>('receive');
  const [qtyInput, setQtyInput] = useState('');
  const [reason, setReason] = useState('');
  const [adjustType, setAdjustType] = useState<MovementType>('ADJUSTMENT');
  const [feedback, setFeedback] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const productsQuery = useQuery({
    queryKey: ['shop-products', activeShopId],
    queryFn: () => productsApi.list(activeShopId!, { limit: 200 }),
    enabled: Boolean(activeShopId),
  });

  const inventoryQuery = useQuery({
    queryKey: ['shop-inventory', activeShopId],
    queryFn: () => inventoryApi.list(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  const movementsQuery = useQuery({
    queryKey: ['inventory-movements', activeShopId, selectedProductId],
    queryFn: () => inventoryApi.movements(activeShopId!, selectedProductId, 25),
    enabled: Boolean(activeShopId && selectedProductId),
  });

  const confidenceQuery = useQuery({
    queryKey: ['inventory-confidence', activeShopId, selectedProductId],
    queryFn: () => inventoryApi.confidence(activeShopId!, selectedProductId),
    enabled: Boolean(activeShopId && selectedProductId),
  });

  if (!activeShopId) {
    return <NoShopNotice />;
  }

  const products = productsQuery.data?.items || [];
  const productMap = new Map(products.map((p) => [p.id, p]));
  const balances = inventoryQuery.data || [];

  const handleStockOp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProductId || !qtyInput) return;
    setBusy(true);
    setFeedback(null);
    try {
      if (opMode === 'receive') {
        await inventoryApi.receive({
          shop_id: activeShopId,
          product_id: selectedProductId,
          quantity: qtyInput,
          notes: reason || 'Manual shopkeeper intake',
        });
        setFeedback('Stock intake recorded in immutable ledger.');
      } else if (opMode === 'adjust') {
        await inventoryApi.adjust({
          shop_id: activeShopId,
          product_id: selectedProductId,
          quantity_delta: qtyInput,
          movement_type: adjustType,
          reason: reason || 'Manual adjustment',
        });
        setFeedback('Stock adjustment recorded.');
      } else {
        await inventoryApi.count({
          shop_id: activeShopId,
          product_id: selectedProductId,
          counted_quantity: qtyInput,
          notes: reason || 'Physical cycle count',
        });
        setFeedback('Physical stock count verified.');
      }
      setQtyInput('');
      setReason('');
      await qc.invalidateQueries({ queryKey: ['shop-inventory', activeShopId] });
      await qc.invalidateQueries({ queryKey: ['inventory-movements', activeShopId, selectedProductId] });
      await qc.invalidateQueries({ queryKey: ['inventory-confidence', activeShopId, selectedProductId] });
    } catch (err: any) {
      setFeedback(err?.message || 'Inventory operation failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
          Event-Sourced Inventory Ledger
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Stock & Confidence</h1>
      </div>

      {/* Authoritative Balance Table */}
      <ArchitecturalPanel
        eyebrow="AVAILABLE = ON_HAND − RESERVED"
        title="Live Inventory Balances"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="border-b border-[#20211F]/16 text-[11px] font-mono-num uppercase tracking-wider text-[#30312E]/70">
                <th className="py-2.5 pr-4">Product</th>
                <th className="py-2.5 px-3">On Hand</th>
                <th className="py-2.5 px-3">Reserved</th>
                <th className="py-2.5 px-3">Available</th>
                <th className="py-2.5 px-3">Damaged</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 pl-3 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody>
              {balances.map((b) => {
                const p = productMap.get(b.product_id);
                const isLow = Number(b.available_qty) <= Number(b.reorder_threshold);
                return (
                  <tr
                    key={b.id}
                    className={`border-b border-[#20211F]/8 ${
                      selectedProductId === b.product_id ? 'bg-[#EAE5D9]/65' : ''
                    }`}
                  >
                    <td className="py-3 pr-4">
                      <div className="font-semibold">{p?.name || b.product_id.slice(0, 8)}</div>
                      <div className="font-mono-num text-[11px] text-[#30312E]/65">
                        Reorder ≤ {formatQty(b.reorder_threshold, p?.unit)}
                      </div>
                    </td>
                    <td className="py-3 px-3 font-mono-num">{formatQty(b.on_hand_qty, p?.unit)}</td>
                    <td className="py-3 px-3 font-mono-num text-[#526B91]">{formatQty(b.reserved_qty, p?.unit)}</td>
                    <td className="py-3 px-3 font-mono-num font-semibold">{formatQty(b.available_qty, p?.unit)}</td>
                    <td className="py-3 px-3 font-mono-num text-[#C56C45]">{formatQty(b.damaged_qty)}</td>
                    <td className="py-3 px-3">
                      <StatusPill status={isLow ? 'LOW_STOCK' : 'HEALTHY'} tone={isLow ? 'orange' : 'sage'} />
                    </td>
                    <td className="py-3 pl-3 text-right">
                      <KshanButton
                        size="sm"
                        variant={selectedProductId === b.product_id ? 'primary' : 'secondary'}
                        onClick={() => setSelectedProductId(b.product_id)}
                      >
                        Ledger
                      </KshanButton>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </ArchitecturalPanel>

      {/* Stock Action + Confidence & Movement Ledger */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel
          className="lg:col-span-5"
          eyebrow="Ledger Operations"
          title="Receive, Adjust, or Count"
        >
          <form onSubmit={handleStockOp} className="space-y-4">
            <FieldLabel label="Product">
              <select
                value={selectedProductId}
                onChange={(e) => setSelectedProductId(e.target.value)}
                className={inputClass}
                required
              >
                <option value="">Select product…</option>
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.unit})
                  </option>
                ))}
              </select>
            </FieldLabel>

            <div className="grid grid-cols-3 gap-1.5">
              {(['receive', 'adjust', 'count'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setOpMode(m)}
                  className={`py-2 text-xs font-mono-num uppercase border cursor-pointer ${
                    opMode === m ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]' : 'bg-[#F3F0E8] border-[#20211F]/16'
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>

            {opMode === 'adjust' && (
              <FieldLabel label="Adjustment Type">
                <select
                  value={adjustType}
                  onChange={(e) => setAdjustType(e.target.value as MovementType)}
                  className={inputClass}
                >
                  <option value="ADJUSTMENT">ADJUSTMENT</option>
                  <option value="DAMAGED">DAMAGED</option>
                  <option value="EXPIRED">EXPIRED</option>
                  <option value="WASTAGE">WASTAGE</option>
                </select>
              </FieldLabel>
            )}

            <FieldLabel
              label={
                opMode === 'receive'
                  ? 'Received Quantity (+)'
                  : opMode === 'adjust'
                  ? 'Quantity Delta (e.g. -2 or +5)'
                  : 'Physical Counted Quantity'
              }
            >
              <input
                type="number"
                step="0.001"
                value={qtyInput}
                onChange={(e) => setQtyInput(e.target.value)}
                className={inputClass}
                required
              />
            </FieldLabel>

            <FieldLabel label="Reason / Notes">
              <input
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Audit note or damaged batch reason"
                className={inputClass}
              />
            </FieldLabel>

            {feedback && (
              <p className="text-xs font-medium text-[#2F4566] bg-[#526B91]/12 p-2.5 border border-[#526B91]/30">
                {feedback}
              </p>
            )}

            <KshanButton type="submit" variant="accent" className="w-full" disabled={busy}>
              <PackageCheck className="w-4 h-4" /> {busy ? 'Recording…' : 'Commit Stock Event'}
            </KshanButton>
          </form>
        </ArchitecturalPanel>

        <ArchitecturalPanel
          className="lg:col-span-7"
          eyebrow="Verification & Audit Trail"
          title="Stock Confidence & Movements"
        >
          {!selectedProductId ? (
            <p className="text-sm text-[#30312E]/75">
              Select a product row above to inspect its reliability score and immutable stock movements.
            </p>
          ) : (
            <div className="space-y-4">
              {confidenceQuery.data && (
                <div className="p-4 bg-[#F3F0E8] border border-[#20211F]/14 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider">
                      <CheckSquare className="w-4 h-4 text-[#89947D]" /> Stock Confidence
                    </span>
                    <StatusPill status={confidenceQuery.data.confidence_category} />
                  </div>
                  <div className="font-display text-2xl">
                    {Math.round(confidenceQuery.data.confidence_score * 100)}% Reliable
                  </div>
                  <p className="text-xs text-[#30312E]/80">{confidenceQuery.data.recommended_action}</p>
                  {confidenceQuery.data.uncertainty_reasons.length > 0 && (
                    <div className="text-xs text-[#8B3E1E] flex items-start gap-1.5">
                      <AlertCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      <span>{confidenceQuery.data.uncertainty_reasons.join('; ')}</span>
                    </div>
                  )}
                </div>
              )}

              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#30312E] flex items-center gap-1.5">
                  <Activity className="w-3.5 h-3.5 text-[#526B91]" /> Recent Movements
                </h3>
                {(movementsQuery.data || []).map((mv) => (
                  <div
                    key={mv.id}
                    className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/10 flex items-center justify-between gap-2 text-xs"
                  >
                    <div>
                      <span className="font-mono-num font-semibold">{mv.movement_type}</span>
                      <span className="text-[#30312E]/70 ml-2">{mv.source_event}</span>
                      {mv.notes && <div className="text-[11px] text-[#30312E]/65">{mv.notes}</div>}
                    </div>
                    <div className="text-right">
                      <div className="font-mono-num font-semibold">
                        {Number(mv.quantity) > 0 ? `+${mv.quantity}` : mv.quantity} {mv.unit}
                      </div>
                      <div className="font-mono-num text-[10px] text-[#30312E]/60">
                        {formatDateTime(mv.created_at)}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};
