import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FileUp, Package, ShoppingBag, Truck } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { procurementApi } from '@/services/api/endpoints';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatINR, shortId } from '@/utils/format';
import type { PurchaseOrderRead, ShipmentRead, ShipmentStatus, SupplierInvoiceRead } from '@/types/api';

export const SupplierDashboardPage: React.FC = () => {
  const { activeShopId, activeShop } = useShopWorkspace();

  const posQuery = useQuery({
    queryKey: ['supplier-pos', 'dashboard'],
    queryFn: () => procurementApi.listSupplierPos({ limit: 30 }),
  });
  const shipsQuery = useQuery({
    queryKey: ['supplier-shipments', 'dashboard'],
    queryFn: () => procurementApi.listSupplierShipments({ limit: 30 }),
  });
  const invsQuery = useQuery({
    queryKey: ['supplier-invoices', 'dashboard'],
    queryFn: () => procurementApi.listSupplierInvoices(),
  });

  const pos = posQuery.data?.items || [];
  const ships = shipsQuery.data?.items || [];
  const invs = invsQuery.data?.items || [];

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
          Wholesale Distribution Workspace
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">
          Supplier Console {activeShop ? `· ${activeShop.name}` : activeShopId ? `· ${shortId(activeShopId)}` : ''}
        </h1>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Link to="/supplier/orders" className="p-5 bg-[#FAF8F3] border border-[#20211F]/14 hover:border-[#C56C45]">
          <ShoppingBag className="w-5 h-5 text-[#C56C45] mb-2" />
          <div className="font-display text-3xl">{posQuery.data?.total ?? pos.length}</div>
          <div className="text-xs text-[#30312E]/75">Purchase Orders</div>
        </Link>
        <Link to="/supplier/shipments" className="p-5 bg-[#FAF8F3] border border-[#20211F]/14 hover:border-[#526B91]">
          <Truck className="w-5 h-5 text-[#526B91] mb-2" />
          <div className="font-display text-3xl">{shipsQuery.data?.total ?? ships.length}</div>
          <div className="text-xs text-[#30312E]/75">Shipments</div>
        </Link>
        <Link to="/supplier/invoices" className="p-5 bg-[#FAF8F3] border border-[#20211F]/14 hover:border-[#89947D]">
          <FileUp className="w-5 h-5 text-[#89947D] mb-2" />
          <div className="font-display text-3xl">{invsQuery.data?.total ?? invs.length}</div>
          <div className="text-xs text-[#30312E]/75">Submitted Invoices</div>
        </Link>
        <Link to="/supplier/payments" className="p-5 bg-[#FAF8F3] border border-[#20211F]/14 hover:border-[#20211F]">
          <Package className="w-5 h-5 text-[#20211F] mb-2" />
          <div className="font-display text-3xl">
            {formatINR(
              invs.reduce((acc, i) => acc + Number(i.total_amount || 0), 0).toFixed(2)
            )}
          </div>
          <div className="text-xs text-[#30312E]/75">Invoiced Volume</div>
        </Link>
      </div>

      <ArchitecturalPanel eyebrow="Assigned Orders" title="Recent Purchase Orders">
        {posQuery.isLoading ? (
          <p className="text-xs text-[#30312E]/65">Loading purchase orders…</p>
        ) : pos.length === 0 ? (
          <p className="text-sm text-[#30312E]/70">
            No purchase orders assigned to your supplier account yet.
          </p>
        ) : (
          <div className="space-y-2">
            {pos.slice(0, 6).map((po) => (
              <Link
                key={po.id}
                to="/supplier/orders"
                className="flex items-center justify-between p-3 bg-[#F3F0E8] border border-[#20211F]/12 hover:border-[#C56C45] text-xs"
              >
                <span className="font-mono-num">
                  PO #{shortId(po.id)} · {po.items.length} line(s) · {formatINR(po.total_amount)}
                </span>
                <StatusPill status={po.status} />
              </Link>
            ))}
          </div>
        )}
      </ArchitecturalPanel>
    </div>
  );
};

export const SupplierOrdersPage: React.FC = () => {
  const qc = useQueryClient();
  const [poId, setPoId] = useState('');
  const [selectedPo, setSelectedPo] = useState<PurchaseOrderRead | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const posQuery = useQuery({
    queryKey: ['supplier-pos'],
    queryFn: () => procurementApi.listSupplierPos({ limit: 40 }),
  });

  const pos = posQuery.data?.items || [];
  const activePo = selectedPo || pos[0] || null;

  const loadPo = async (id: string) => {
    setErr(null);
    try {
      const data = await procurementApi.getPo(id.trim());
      setSelectedPo(data);
      setPoId(data.id);
    } catch (e: any) {
      setErr(e?.message || 'Unable to load purchase order.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">Purchase Orders</p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Order Acceptance & Dispatch</h1>
      </div>

      {err && <p className="text-xs text-[#9E3F33]">{err}</p>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel className="lg:col-span-5" eyebrow={`Assigned POs (${posQuery.data?.total ?? 0})`} title="Order Queue">
          <div className="flex gap-2 mb-4">
            <input
              value={poId}
              onChange={(e) => setPoId(e.target.value)}
              placeholder="Lookup PO UUID"
              className={`${inputClass} font-mono-num text-xs`}
            />
            <KshanButton variant="primary" size="sm" onClick={() => loadPo(poId)}>
              Load
            </KshanButton>
          </div>
          {pos.length === 0 ? (
            <p className="text-xs text-[#30312E]/70">No purchase orders assigned yet.</p>
          ) : (
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {pos.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedPo(item)}
                  className={`w-full text-left p-3 border flex items-center justify-between text-xs cursor-pointer ${
                    activePo?.id === item.id
                      ? 'bg-[#EAE5D9] border-[#20211F]'
                      : 'bg-[#F3F0E8] border-[#20211F]/12 hover:border-[#C56C45]'
                  }`}
                >
                  <span className="font-mono-num">
                    PO #{shortId(item.id)} · {formatINR(item.total_amount)}
                  </span>
                  <StatusPill status={item.status} />
                </button>
              ))}
            </div>
          )}
        </ArchitecturalPanel>

        <ArchitecturalPanel className="lg:col-span-7" eyebrow="Action Panel" title="PO Details">
          {!activePo ? (
            <p className="text-sm text-[#30312E]/70">Select a Purchase Order to accept or mark dispatched.</p>
          ) : (
            <div className="p-4 bg-[#F3F0E8] border border-[#20211F]/16 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusPill status={activePo.status} />
                  <span className="font-mono-num text-xs">
                    PO #{shortId(activePo.id)} · Total {formatINR(activePo.total_amount)}
                  </span>
                </div>
                <div className="flex gap-2">
                  {activePo.status === 'DRAFT' && (
                    <KshanButton
                      size="sm"
                      variant="primary"
                      onClick={async () => {
                        const updated = await procurementApi.approvePo(activePo.id);
                        setSelectedPo(updated);
                        await qc.invalidateQueries({ queryKey: ['supplier-pos'] });
                      }}
                    >
                      Accept / Approve
                    </KshanButton>
                  )}
                  {activePo.status === 'APPROVED' && (
                    <KshanButton
                      size="sm"
                      variant="accent"
                      onClick={async () => {
                        const updated = await procurementApi.dispatchPo(activePo.id);
                        setSelectedPo(updated);
                        await qc.invalidateQueries({ queryKey: ['supplier-pos'] });
                      }}
                    >
                      Mark Dispatched
                    </KshanButton>
                  )}
                </div>
              </div>
              {activePo.items.map((it) => (
                <div key={it.id} className="text-xs font-mono-num flex justify-between p-2.5 bg-[#FAF8F3] border border-[#20211F]/10">
                  <span>Product {shortId(it.product_id)}</span>
                  <span>
                    Ordered: {it.ordered_qty} {it.unit} · Received: {it.received_qty} · @{formatINR(it.unit_cost)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};

export const SupplierShipmentsPage: React.FC = () => {
  const qc = useQueryClient();
  const [shipmentId, setShipmentId] = useState('');
  const [selectedShipment, setSelectedShipment] = useState<ShipmentRead | null>(null);
  const [targetStatus, setTargetStatus] = useState<ShipmentStatus>('IN_TRANSIT');
  const [note, setNote] = useState('');
  const [err, setErr] = useState<string | null>(null);

  const shipsQuery = useQuery({
    queryKey: ['supplier-shipments'],
    queryFn: () => procurementApi.listSupplierShipments({ limit: 40 }),
  });

  const ships = shipsQuery.data?.items || [];
  const shipment = selectedShipment || ships[0] || null;

  const loadShipment = async () => {
    if (!shipmentId.trim()) return;
    setErr(null);
    try {
      setSelectedShipment(await procurementApi.getShipment(shipmentId.trim()));
    } catch (e: any) {
      setErr(e?.message || 'Unable to load shipment.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">11-State Freight</p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Shipments</h1>
      </div>

      {err && <p className="text-xs text-[#9E3F33]">{err}</p>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel className="lg:col-span-5" eyebrow={`Freight (${ships.length})`} title="Your Shipments">
          <div className="flex gap-2 mb-4">
            <input
              value={shipmentId}
              onChange={(e) => setShipmentId(e.target.value)}
              placeholder="Lookup Shipment UUID"
              className={`${inputClass} font-mono-num text-xs`}
            />
            <KshanButton variant="primary" size="sm" onClick={loadShipment}>
              Load
            </KshanButton>
          </div>
          {ships.length === 0 ? (
            <p className="text-xs text-[#30312E]/70">No shipments linked to your account yet.</p>
          ) : (
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {ships.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setSelectedShipment(s)}
                  className={`w-full text-left p-3 border flex items-center justify-between text-xs cursor-pointer ${
                    shipment?.id === s.id
                      ? 'bg-[#EAE5D9] border-[#20211F]'
                      : 'bg-[#F3F0E8] border-[#20211F]/12 hover:border-[#C56C45]'
                  }`}
                >
                  <span>
                    {s.origin} → {s.destination} (#{shortId(s.id)})
                  </span>
                  <StatusPill status={s.status} />
                </button>
              ))}
            </div>
          )}
        </ArchitecturalPanel>

        <ArchitecturalPanel className="lg:col-span-7" eyebrow="Transit Control" title="Manage Shipment">
          {!shipment ? (
            <p className="text-sm text-[#30312E]/70">Select a shipment to update its dispatch or arrival status.</p>
          ) : (
            <div className="p-4 bg-[#F3F0E8] border border-[#20211F]/14 space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">
                  {shipment.origin} → {shipment.destination}
                </span>
                <StatusPill status={shipment.status} />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <select
                  value={targetStatus}
                  onChange={(e) => setTargetStatus(e.target.value as ShipmentStatus)}
                  className={inputClass}
                >
                  <option value="CONFIRMED">CONFIRMED</option>
                  <option value="PACKED">PACKED</option>
                  <option value="DISPATCHED">DISPATCHED</option>
                  <option value="IN_TRANSIT">IN_TRANSIT</option>
                  <option value="ARRIVED">ARRIVED</option>
                  <option value="DISCREPANCY">DISCREPANCY</option>
                </select>
                <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Checkpoint note" className={inputClass} />
                <KshanButton
                  variant="accent"
                  onClick={async () => {
                    const updated = await procurementApi.transitionShipment(shipment.id, {
                      target_status: targetStatus,
                      note: note || undefined,
                    });
                    setSelectedShipment(updated);
                    await qc.invalidateQueries({ queryKey: ['supplier-shipments'] });
                  }}
                >
                  Transition
                </KshanButton>
              </div>
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};

export const SupplierInvoicesPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeShopId } = useShopWorkspace();
  const [poId, setPoId] = useState('');
  const [uploadedInvoice, setUploadedInvoice] = useState<SupplierInvoiceRead | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const posQuery = useQuery({
    queryKey: ['supplier-pos'],
    queryFn: () => procurementApi.listSupplierPos({ limit: 30 }),
  });

  const invsQuery = useQuery({
    queryKey: ['supplier-invoices'],
    queryFn: () => procurementApi.listSupplierInvoices(),
  });

  const pos = posQuery.data?.items || [];
  const invoices = invsQuery.data?.items || [];
  const selectedPo = pos.find((p) => p.id === poId) || pos[0];
  const targetShopId = selectedPo?.shop_id || activeShopId;

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !targetShopId) {
      if (!targetShopId) setErr('Select a purchase order or connect a shop first.');
      return;
    }
    setErr(null);
    try {
      const inv = await procurementApi.ingestInvoice(
        targetShopId,
        file,
        selectedPo?.supplier_id || undefined,
        (poId || selectedPo?.id) || undefined
      );
      setUploadedInvoice(inv);
      await qc.invalidateQueries({ queryKey: ['supplier-invoices'] });
    } catch (e: any) {
      setErr(e?.message || 'Invoice upload failed.');
    } finally {
      e.target.value = '';
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">Document Ingestion</p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Supplier Invoices</h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel className="lg:col-span-5" eyebrow="Upload Invoice" title="PDF, JSON, or Text Invoice">
          <div className="space-y-3">
            {pos.length > 0 && (
              <FieldLabel label="Purchase Order">
                <select
                  value={poId || selectedPo?.id || ''}
                  onChange={(e) => setPoId(e.target.value)}
                  className={inputClass}
                >
                  {pos.map((p) => (
                    <option key={p.id} value={p.id}>
                      PO #{shortId(p.id)} · {formatINR(p.total_amount)} ({p.status})
                    </option>
                  ))}
                </select>
              </FieldLabel>
            )}
            <label className="inline-flex items-center gap-2 px-4 py-2.5 bg-[#20211F] text-[#F3F0E8] text-sm cursor-pointer">
              <FileUp className="w-4 h-4" /> Select Invoice File
              <input type="file" className="hidden" onChange={handleUpload} />
            </label>
            {err && <p className="text-xs text-[#9E3F33]">{err}</p>}
            {uploadedInvoice && (
              <div className="p-4 bg-[#F3F0E8] border border-[#20211F]/14 text-xs space-y-1">
                <div className="flex justify-between">
                  <strong>Invoice #{uploadedInvoice.invoice_number || shortId(uploadedInvoice.id)}</strong>
                  <StatusPill status={uploadedInvoice.status} />
                </div>
                <div>Total: {uploadedInvoice.total_amount ? formatINR(uploadedInvoice.total_amount) : 'Pending review'}</div>
                <div>Engine: {uploadedInvoice.ocr_engine} · Duplicate: {String(uploadedInvoice.duplicate_detected)}</div>
              </div>
            )}
          </div>
        </ArchitecturalPanel>

        <ArchitecturalPanel className="lg:col-span-7" eyebrow={`History (${invoices.length})`} title="Submitted Invoices">
          {invoices.length === 0 ? (
            <p className="text-xs text-[#30312E]/70">No invoices submitted yet.</p>
          ) : (
            <div className="space-y-2">
              {invoices.map((inv) => (
                <div key={inv.id} className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 flex items-center justify-between text-xs">
                  <div>
                    <div className="font-semibold">
                      #{inv.invoice_number || shortId(inv.id)} ·{' '}
                      {inv.total_amount ? formatINR(inv.total_amount) : 'Pending review'}
                    </div>
                    <div className="font-mono-num text-[11px] text-[#30312E]/65">
                      {inv.purchase_order_id ? `PO #${shortId(inv.purchase_order_id)}` : 'Standalone'} · {inv.ocr_engine}
                    </div>
                  </div>
                  <StatusPill status={inv.status} />
                </div>
              ))}
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};

export const SupplierPaymentsPage: React.FC = () => {
  const posQuery = useQuery({
    queryKey: ['supplier-pos'],
    queryFn: () => procurementApi.listSupplierPos({ limit: 50 }),
  });
  const invsQuery = useQuery({
    queryKey: ['supplier-invoices'],
    queryFn: () => procurementApi.listSupplierInvoices(),
  });

  const pos = posQuery.data?.items || [];
  const invoices = invsQuery.data?.items || [];

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">Settlement Terms</p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Supplier Payment & Invoice Status</h1>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <ArchitecturalPanel eyebrow="Purchase Orders" title="Order Settlement Tracker">
          {pos.length === 0 ? (
            <p className="text-xs text-[#30312E]/70">No purchase orders recorded.</p>
          ) : (
            <div className="space-y-2">
              {pos.map((po) => (
                <div key={po.id} className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 flex items-center justify-between text-xs">
                  <span className="font-mono-num">
                    PO #{shortId(po.id)} · {formatINR(po.total_amount)}
                  </span>
                  <StatusPill status={po.status} />
                </div>
              ))}
            </div>
          )}
        </ArchitecturalPanel>

        <ArchitecturalPanel eyebrow="Invoices" title="Verified Invoices">
          {invoices.length === 0 ? (
            <p className="text-xs text-[#30312E]/70">No supplier invoices found.</p>
          ) : (
            <div className="space-y-2">
              {invoices.map((inv) => (
                <div key={inv.id} className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 flex items-center justify-between text-xs">
                  <span className="font-mono-num">
                    #{inv.invoice_number || shortId(inv.id)} ·{' '}
                    {inv.total_amount ? formatINR(inv.total_amount) : 'Amount pending'}
                  </span>
                  <StatusPill status={inv.status} />
                </div>
              ))}
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};
