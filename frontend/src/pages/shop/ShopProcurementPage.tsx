import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BrainCircuit, CheckCircle2, FileUp, PackageCheck, Plus, Trash2, Truck } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { geniffyApi, procurementApi, productsApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatINR, shortId } from '@/utils/format';
import type {
  GoodsReceiptRead,
  PurchaseOrderRead,
  ShipmentRead,
  ShipmentStatus,
  SupplierInvoiceRead,
} from '@/types/api';

export const ShopProcurementPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeShopId } = useShopWorkspace();

  const [supplierId, setSupplierId] = useState('');
  const [productId, setProductId] = useState('');
  const [orderedQty, setOrderedQty] = useState('10');
  const [unitCost, setUnitCost] = useState('90.00');
  const [poNotes, setPoNotes] = useState('');

  const [poLookup, setPoLookup] = useState('');
  const [activePo, setActivePo] = useState<PurchaseOrderRead | null>(null);
  const [shipLookup, setShipLookup] = useState('');
  const [activeShipment, setActiveShipment] = useState<ShipmentRead | null>(null);
  const [shipStatusTarget, setShipStatusTarget] = useState<ShipmentStatus>('IN_TRANSIT');
  const [invoice, setInvoice] = useState<SupplierInvoiceRead | null>(null);
  const [grn, setGrn] = useState<GoodsReceiptRead | null>(null);

  const [grnPhysQty, setGrnPhysQty] = useState('10');
  const [grnApprovedQty, setGrnApprovedQty] = useState('10');
  const [grnDamagedQty, setGrnDamagedQty] = useState('0');
  const [grnMissingQty, setGrnMissingQty] = useState('0');

  const [notice, setNotice] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [editingMemoryId, setEditingMemoryId] = useState<number | null>(null);
  const [correctedText, setCorrectedText] = useState('');

  const suppliersQuery = useQuery({
    queryKey: ['shop-suppliers', activeShopId],
    queryFn: () => procurementApi.listSuppliers(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  const supplierMemoryQuery = useQuery({
    queryKey: ['supplier-memory-briefing', activeShopId, supplierId],
    queryFn: () => procurementApi.supplierMemoryBriefing(activeShopId!, supplierId),
    enabled: Boolean(activeShopId && supplierId),
  });

  const productsQuery = useQuery({
    queryKey: ['shop-products', activeShopId],
    queryFn: () => productsApi.list(activeShopId!, { limit: 200 }),
    enabled: Boolean(activeShopId),
  });

  const posQuery = useQuery({
    queryKey: ['shop-pos', activeShopId],
    queryFn: () => procurementApi.listShopPos(activeShopId!, { limit: 25 }),
    enabled: Boolean(activeShopId),
  });

  const shipmentsQuery = useQuery({
    queryKey: ['shop-shipments', activeShopId],
    queryFn: () => procurementApi.listShopShipments(activeShopId!, { limit: 25 }),
    enabled: Boolean(activeShopId),
  });

  const invoicesQuery = useQuery({
    queryKey: ['shop-invoices', activeShopId],
    queryFn: () => procurementApi.listShopInvoices(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) return <NoShopNotice />;

  const suppliers = suppliersQuery.data || [];
  const products = productsQuery.data?.items || [];
  const shopPos = posQuery.data?.items || [];
  const shopShipments = shipmentsQuery.data?.items || [];
  const shopInvoices = invoicesQuery.data?.items || [];

  const handleCreatePo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!supplierId || !productId) return;
    setErr(null);
    try {
      const po = await procurementApi.createPo({
        shop_id: activeShopId,
        supplier_id: supplierId,
        notes: poNotes || undefined,
        items: [{ product_id: productId, ordered_qty: orderedQty, unit_cost: unitCost }],
      });
      setActivePo(po);
      if (po.items[0]) {
        setGrnPhysQty(po.items[0].ordered_qty);
        setGrnApprovedQty(po.items[0].ordered_qty);
      }
      await qc.invalidateQueries({ queryKey: ['shop-pos'] });
      setNotice(`Purchase Order ${shortId(po.id)} created.`);
    } catch (e: any) {
      setErr(e?.message || 'Failed to create PO.');
    }
  };

  const selectPo = (po: PurchaseOrderRead) => {
    setActivePo(po);
    if (po.items[0]) {
      setGrnPhysQty(po.items[0].ordered_qty);
      setGrnApprovedQty(po.items[0].ordered_qty);
    }
    const matchingShip = shopShipments.find((s) => s.purchase_order_id === po.id);
    if (matchingShip) setActiveShipment(matchingShip);
    const matchingInv = shopInvoices.find((i) => i.purchase_order_id === po.id);
    if (matchingInv) setInvoice(matchingInv);
  };

  const loadPo = async (id: string) => {
    setErr(null);
    try {
      const po = await procurementApi.getPo(id.trim());
      selectPo(po);
    } catch (e: any) {
      setErr(e?.message || 'Unable to load PO.');
    }
  };

  const handleInvoiceUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErr(null);
    try {
      const inv = await procurementApi.ingestInvoice(
        activeShopId,
        file,
        activePo?.supplier_id || supplierId || undefined,
        activePo?.id || undefined
      );
      setInvoice(inv);
      await qc.invalidateQueries({ queryKey: ['shop-invoices'] });
      setNotice('Supplier invoice ingested for review. Stock is unchanged until confirmed GRN.');
    } catch (e: any) {
      setErr(e?.message || 'Invoice ingestion failed.');
    } finally {
      e.target.value = '';
    }
  };

  const handleCreateGrn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activePo || !activePo.items[0]) return;
    setErr(null);
    try {
      const receipt = await procurementApi.createGoodsReceipt({
        shop_id: activeShopId,
        purchase_order_id: activePo.id,
        shipment_id: activeShipment?.id || null,
        supplier_invoice_id: invoice?.id || null,
        items: [
          {
            product_id: activePo.items[0].product_id,
            physically_received_qty: grnPhysQty,
            approved_received_qty: grnApprovedQty,
            damaged_qty: grnDamagedQty,
            missing_qty: grnMissingQty,
          },
        ],
      });
      setGrn(receipt);
      const memSuffix = receipt.has_discrepancy
        ? receipt.geniffy_memory_status === 'saved'
          ? ' Discrepancy automatically saved to Geniffy supplier memory.'
          : ` Geniffy memory status: ${receipt.geniffy_memory_status || 'unavailable'}.`
        : '';
      setNotice(
        `Goods Receipt recorded (${receipt.has_discrepancy ? 'With Discrepancies' : 'Clean'}). Approved qty added to inventory.${memSuffix}`
      );
      await qc.invalidateQueries({ queryKey: ['shop-pos'] });
      await qc.invalidateQueries({ queryKey: ['supplier-memory-briefing'] });
      await loadPo(activePo.id);
    } catch (e: any) {
      setErr(e?.message || 'Failed to record goods receipt.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
          Inbound Supply & Discrepancy Guard
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Procurement & Receiving</h1>
      </div>

      {notice && <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs">{notice}</div>}
      {err && <div className="p-3 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E]">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel
          className="lg:col-span-5"
          eyebrow={`Purchase Orders (${posQuery.data?.total ?? 0})`}
          title="Draft or Open Purchase Order"
        >
          <form onSubmit={handleCreatePo} className="space-y-3">
            <FieldLabel label="Supplier">
              <select value={supplierId} onChange={(e) => setSupplierId(e.target.value)} className={inputClass} required>
                <option value="">Select supplier…</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.payment_terms})
                  </option>
                ))}
              </select>
            </FieldLabel>

            {supplierId && supplierMemoryQuery.data && (
              <div
                className={`p-3 border text-xs space-y-2 ${
                  !supplierMemoryQuery.data.geniffy_available
                    ? 'bg-[#EAE5D9] border-[#20211F]/20 text-[#30312E]'
                    : supplierMemoryQuery.data.has_prior_discrepancies
                    ? 'bg-[#C56C45]/12 border-[#C56C45]/45 text-[#20211F]'
                    : 'bg-[#89947D]/14 border-[#89947D]/40 text-[#2F3A26]'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-semibold">
                    <BrainCircuit className="w-3.5 h-3.5 text-[#526B91]" />
                    Geniffy Auto-Recall
                  </span>
                  <StatusPill
                    status={
                      !supplierMemoryQuery.data.geniffy_available
                        ? 'OFFLINE'
                        : supplierMemoryQuery.data.has_prior_discrepancies
                        ? 'DISCREPANCY'
                        : 'CLEAR'
                    }
                    tone={
                      !supplierMemoryQuery.data.geniffy_available
                        ? 'neutral'
                        : supplierMemoryQuery.data.has_prior_discrepancies
                        ? 'orange'
                        : 'sage'
                    }
                  />
                </div>
                <p className="text-[11px] leading-relaxed">
                  {supplierMemoryQuery.data.recommended_action}
                </p>

                {supplierMemoryQuery.data.suggested_po_note && (
                  <KshanButton
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => setPoNotes(supplierMemoryQuery.data!.suggested_po_note!)}
                  >
                    Apply Follow-Up Note to PO
                  </KshanButton>
                )}

                {supplierMemoryQuery.data.memories.slice(0, 2).map((mem) => (
                  <div key={mem.id} className="p-2 bg-[#FAF8F3] border border-[#20211F]/12 space-y-1.5">
                    {editingMemoryId === mem.id ? (
                      <div className="space-y-1.5">
                        <input
                          value={correctedText}
                          onChange={(e) => setCorrectedText(e.target.value)}
                          className={`${inputClass} text-[11px]`}
                        />
                        <div className="flex gap-1.5">
                          <KshanButton
                            type="button"
                            size="sm"
                            variant="primary"
                            onClick={async () => {
                              try {
                                await geniffyApi.correctMemory({
                                  shop_id: activeShopId,
                                  scope_type: 'SUPPLIER',
                                  scope_id: supplierId,
                                  memory_id: mem.id,
                                  corrected_text: correctedText.trim(),
                                });
                                setEditingMemoryId(null);
                                await qc.invalidateQueries({ queryKey: ['supplier-memory-briefing'] });
                                setNotice('Supplier memory corrected in Geniffy.');
                              } catch (e: any) {
                                setErr(e?.message || 'Unable to correct memory.');
                              }
                            }}
                          >
                            Save Fix
                          </KshanButton>
                          <KshanButton type="button" size="sm" variant="ghost" onClick={() => setEditingMemoryId(null)}>
                            Cancel
                          </KshanButton>
                        </div>
                      </div>
                    ) : (
                      <>
                        <p className="text-[11px] text-[#30312E]/85">{mem.text}</p>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingMemoryId(mem.id);
                              setCorrectedText(mem.text);
                            }}
                            className="text-[10px] font-medium text-[#526B91] underline cursor-pointer"
                          >
                            Correct
                          </button>
                          {mem.source_id && (
                            <button
                              type="button"
                              onClick={async () => {
                                try {
                                  await geniffyApi.deleteMemory(activeShopId, mem.source_id!);
                                  await qc.invalidateQueries({ queryKey: ['supplier-memory-briefing'] });
                                  setNotice('Supplier memory forgotten from Geniffy.');
                                } catch (e: any) {
                                  setErr(e?.message || 'Unable to delete memory.');
                                }
                              }}
                              className="inline-flex items-center gap-0.5 text-[10px] font-medium text-[#8B3E1E] underline cursor-pointer"
                            >
                              <Trash2 className="w-3 h-3" /> Forget
                            </button>
                          )}
                        </div>
                      </>
                    )}
                  </div>
                ))}
              </div>
            )}
            <FieldLabel label="Product">
              <select value={productId} onChange={(e) => setProductId(e.target.value)} className={inputClass} required>
                <option value="">Select product…</option>
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.unit})
                  </option>
                ))}
              </select>
            </FieldLabel>
            <div className="grid grid-cols-2 gap-2">
              <FieldLabel label="Ordered Qty">
                <input type="number" step="0.001" value={orderedQty} onChange={(e) => setOrderedQty(e.target.value)} className={inputClass} required />
              </FieldLabel>
              <FieldLabel label="Unit Cost (INR)">
                <input type="number" step="0.01" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} className={inputClass} required />
              </FieldLabel>
            </div>
            <FieldLabel label="Notes">
              <input value={poNotes} onChange={(e) => setPoNotes(e.target.value)} placeholder="Morning delivery slot" className={inputClass} />
            </FieldLabel>
            <KshanButton type="submit" variant="accent" className="w-full">
              <Plus className="w-4 h-4" /> Create Purchase Order
            </KshanButton>
          </form>

          <div className="mt-5 pt-4 border-t border-[#20211F]/12 space-y-2">
            <div className="flex gap-2">
              <input value={poLookup} onChange={(e) => setPoLookup(e.target.value)} placeholder="Lookup PO UUID" className={`${inputClass} font-mono-num text-xs`} />
              <KshanButton variant="secondary" size="sm" onClick={() => loadPo(poLookup)}>
                Load
              </KshanButton>
            </div>
            <div className="space-y-1.5 max-h-60 overflow-y-auto">
              {shopPos.map((po) => (
                <button
                  key={po.id}
                  type="button"
                  onClick={() => selectPo(po)}
                  className={`w-full text-left p-2.5 border flex justify-between items-center text-xs cursor-pointer ${
                    activePo?.id === po.id
                      ? 'bg-[#EAE5D9] border-[#20211F]'
                      : 'bg-[#F3F0E8] border-[#20211F]/12 hover:border-[#C56C45]'
                  }`}
                >
                  <span>
                    PO #{shortId(po.id)} · {formatINR(po.total_amount)}
                  </span>
                  <StatusPill status={po.status} />
                </button>
              ))}
            </div>
          </div>
        </ArchitecturalPanel>

        <div className="lg:col-span-7 space-y-6">
          <ArchitecturalPanel eyebrow="PO Lifecycle & Shipments" title="Order Dispatch & Tracking">
            {!activePo ? (
              <p className="text-sm text-[#30312E]/70">
                Create or select a Purchase Order from the left panel to approve, dispatch, track shipments, and receive stock.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <StatusPill status={activePo.status} />
                    <span className="ml-2 font-mono-num text-xs">
                      PO {shortId(activePo.id)} · v{activePo.version} · {formatINR(activePo.total_amount)}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {activePo.status === 'DRAFT' && (
                      <KshanButton
                        size="sm"
                        variant="primary"
                        onClick={async () => {
                          const updated = await procurementApi.approvePo(activePo.id);
                          setActivePo(updated);
                          await qc.invalidateQueries({ queryKey: ['shop-pos'] });
                        }}
                      >
                        Approve PO
                      </KshanButton>
                    )}
                    {activePo.status === 'APPROVED' && (
                      <KshanButton
                        size="sm"
                        variant="accent"
                        onClick={async () => {
                          const updated = await procurementApi.dispatchPo(activePo.id);
                          setActivePo(updated);
                          await qc.invalidateQueries({ queryKey: ['shop-pos'] });
                        }}
                      >
                        Mark Dispatched
                      </KshanButton>
                    )}
                    <KshanButton
                      size="sm"
                      variant="secondary"
                      onClick={async () => {
                        const sh = await procurementApi.createShipment({
                          shop_id: activeShopId,
                          supplier_id: activePo.supplier_id,
                          purchase_order_id: activePo.id,
                          origin: 'Supplier Depot',
                          destination: 'Shop Warehouse',
                        });
                        setActiveShipment(sh);
                        await qc.invalidateQueries({ queryKey: ['shop-shipments'] });
                      }}
                    >
                      <Truck className="w-3.5 h-3.5" /> Create Shipment
                    </KshanButton>
                  </div>
                </div>

                <div className="space-y-1.5">
                  {activePo.items.map((it) => (
                    <div key={it.id} className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/10 text-xs flex justify-between font-mono-num">
                      <span>Product {shortId(it.product_id)}</span>
                      <span>
                        Ordered {it.ordered_qty} {it.unit} · Received {it.received_qty} · @{formatINR(it.unit_cost)}
                      </span>
                    </div>
                  ))}
                </div>

                <div className="pt-3 border-t border-[#20211F]/12 space-y-2.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      value={shipLookup}
                      onChange={(e) => setShipLookup(e.target.value)}
                      placeholder="Lookup Shipment UUID"
                      className={`${inputClass} flex-1 font-mono-num text-xs`}
                    />
                    <KshanButton
                      size="sm"
                      variant="secondary"
                      onClick={async () => {
                        if (shipLookup.trim()) setActiveShipment(await procurementApi.getShipment(shipLookup.trim()));
                      }}
                    >
                      Load Shipment
                    </KshanButton>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {shopShipments.slice(0, 6).map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => setActiveShipment(s)}
                        className={`px-2.5 py-1 text-[11px] font-mono-num border cursor-pointer ${
                          activeShipment?.id === s.id
                            ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                            : 'bg-[#EAE5D9] border-[#20211F]/14'
                        }`}
                      >
                        {shortId(s.id)} ({s.status})
                      </button>
                    ))}
                  </div>

                  {activeShipment && (
                    <div className="p-3 bg-[#F3F0E8] border border-[#526B91]/35 space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">
                          Shipment {shortId(activeShipment.id)} ({activeShipment.origin} → {activeShipment.destination})
                        </span>
                        <StatusPill status={activeShipment.status} />
                      </div>
                      <div className="flex gap-2">
                        <select
                          value={shipStatusTarget}
                          onChange={(e) => setShipStatusTarget(e.target.value as ShipmentStatus)}
                          className={inputClass}
                        >
                          <option value="CONFIRMED">CONFIRMED</option>
                          <option value="PACKED">PACKED</option>
                          <option value="DISPATCHED">DISPATCHED</option>
                          <option value="IN_TRANSIT">IN_TRANSIT</option>
                          <option value="ARRIVED">ARRIVED</option>
                          <option value="RECEIVING">RECEIVING</option>
                        </select>
                        <KshanButton
                          size="sm"
                          variant="primary"
                          onClick={async () => {
                            const updated = await procurementApi.transitionShipment(activeShipment.id, {
                              target_status: shipStatusTarget,
                            });
                            setActiveShipment(updated);
                            await qc.invalidateQueries({ queryKey: ['shop-shipments'] });
                          }}
                        >
                          Update Status
                        </KshanButton>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </ArchitecturalPanel>

          <ArchitecturalPanel eyebrow="Invoice OCR & Goods Receipt" title="Verify & Receive Stock">
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 p-3 bg-[#F3F0E8] border border-dashed border-[#20211F]/25">
                <span className="text-xs text-[#30312E]">
                  Upload PDF/JSON/text supplier invoice. Never modifies inventory until GRN confirmation.
                </span>
                <label className="inline-flex items-center gap-1.5 px-3 py-2 bg-[#20211F] text-[#F3F0E8] text-xs cursor-pointer">
                  <FileUp className="w-3.5 h-3.5" /> Ingest Invoice
                  <input type="file" className="hidden" onChange={handleInvoiceUpload} />
                </label>
              </div>

              {shopInvoices.length > 0 && !invoice && (
                <div className="flex flex-wrap gap-1.5">
                  {shopInvoices.slice(0, 4).map((inv) => (
                    <button
                      key={inv.id}
                      type="button"
                      onClick={() => setInvoice(inv)}
                      className="px-2.5 py-1 text-[11px] font-mono-num bg-[#F3F0E8] border border-[#20211F]/14 cursor-pointer"
                    >
                      Inv #{inv.invoice_number || shortId(inv.id)} ({inv.status})
                    </button>
                  ))}
                </div>
              )}

              {invoice && (
                <div className="p-3 bg-[#F3F0E8] border border-[#20211F]/14 text-xs flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <strong>Invoice #{invoice.invoice_number || shortId(invoice.id)}</strong> · Engine: {invoice.ocr_engine} ·{' '}
                    {invoice.duplicate_detected ? 'DUPLICATE DETECTED' : `Conf ${(invoice.confidence * 100).toFixed(0)}%`}
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusPill status={invoice.status} />
                    {invoice.status !== 'CONFIRMED' && (
                      <KshanButton
                        size="sm"
                        variant="accent"
                        onClick={async () => {
                          const updated = await procurementApi.confirmInvoice(invoice.id);
                          setInvoice(updated);
                          await qc.invalidateQueries({ queryKey: ['shop-invoices'] });
                        }}
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Confirm Invoice
                      </KshanButton>
                    )}
                  </div>
                </div>
              )}

              {activePo && (
                <form onSubmit={handleCreateGrn} className="pt-3 border-t border-[#20211F]/12 space-y-3">
                  <p className="text-xs font-semibold uppercase tracking-wider">Record Goods Receipt (GRN)</p>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    <FieldLabel label="Physically Recv">
                      <input type="number" step="0.001" value={grnPhysQty} onChange={(e) => setGrnPhysQty(e.target.value)} className={inputClass} required />
                    </FieldLabel>
                    <FieldLabel label="Approved (Stock +)">
                      <input type="number" step="0.001" value={grnApprovedQty} onChange={(e) => setGrnApprovedQty(e.target.value)} className={inputClass} required />
                    </FieldLabel>
                    <FieldLabel label="Damaged">
                      <input type="number" step="0.001" value={grnDamagedQty} onChange={(e) => setGrnDamagedQty(e.target.value)} className={inputClass} />
                    </FieldLabel>
                    <FieldLabel label="Missing">
                      <input type="number" step="0.001" value={grnMissingQty} onChange={(e) => setGrnMissingQty(e.target.value)} className={inputClass} />
                    </FieldLabel>
                  </div>
                  <KshanButton type="submit" variant="primary">
                    <PackageCheck className="w-4 h-4" /> Commit Goods Receipt
                  </KshanButton>
                </form>
              )}

              {grn && (
                <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs font-mono-num space-y-1">
                  <div>
                    GRN {shortId(grn.id)} committed · Discrepancy: {String(grn.has_discrepancy)}
                  </div>
                  {grn.has_discrepancy && (
                    <div className="text-[11px] text-[#2F3A26]">
                      Geniffy Supplier Memory: <strong>{grn.geniffy_memory_status || 'unavailable'}</strong>
                      {grn.geniffy_source_id ? ` · ${grn.geniffy_source_id}` : ''}
                      {grn.geniffy_space_name ? ` (${grn.geniffy_space_name})` : ''}
                    </div>
                  )}
                </div>
              )}
            </div>
          </ArchitecturalPanel>
        </div>
      </div>
    </div>
  );
};
