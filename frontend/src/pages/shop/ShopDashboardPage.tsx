import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowRight,
  BrainCircuit,
  PackagePlus,
  Receipt,
  ShoppingBag,
  Truck,
} from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import {
  analyticsApi,
  geniffyApi,
  inventoryApi,
  logisticsApi,
  returnsApi,
  transactionsApi,
} from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatDateTime, formatINR, shortId } from '@/utils/format';

export const ShopDashboardPage: React.FC = () => {
  const { activeShopId, activeShop } = useShopWorkspace();
  const [memoryNote, setMemoryNote] = useState('');
  const [memoryQuery, setMemoryQuery] = useState('restock preferences');
  const [memoryOutput, setMemoryOutput] = useState<string | null>(null);
  const [memoryBusy, setMemoryBusy] = useState(false);

  const summaryQuery = useQuery({
    queryKey: ['analytics-summary', activeShopId],
    queryFn: () => analyticsApi.summary(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  const predictionsQuery = useQuery({
    queryKey: ['analytics-predictions', activeShopId],
    queryFn: () => analyticsApi.predictions(activeShopId!, 14),
    enabled: Boolean(activeShopId),
  });

  const discrepanciesQuery = useQuery({
    queryKey: ['inventory-discrepancies', activeShopId],
    queryFn: () => inventoryApi.discrepancies(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  const recentTxsQuery = useQuery({
    queryKey: ['shop-transactions', activeShopId, 'dashboard'],
    queryFn: () => transactionsApi.listByShop(activeShopId!, { limit: 6 }),
    enabled: Boolean(activeShopId),
  });

  const recentDeliveriesQuery = useQuery({
    queryKey: ['shop-deliveries', activeShopId, 'dashboard'],
    queryFn: () => logisticsApi.listShopDeliveries(activeShopId!, { limit: 5 }),
    enabled: Boolean(activeShopId),
  });

  const recentReturnsQuery = useQuery({
    queryKey: ['shop-returns', activeShopId, 'dashboard'],
    queryFn: () => returnsApi.listShopReturns(activeShopId!, { limit: 5 }),
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) {
    return (
      <NoShopNotice roleHint="Create your store or select an authorized shop to open the Shopkeeper OS." />
    );
  }

  const summary = summaryQuery.data;
  const predictions = predictionsQuery.data?.predictions || [];
  const discrepancies = discrepanciesQuery.data || [];
  const recentTxs = recentTxsQuery.data?.items || [];
  const recentDeliveries = recentDeliveriesQuery.data?.items || [];
  const openReturns = (recentReturnsQuery.data?.items || []).filter(
    (r) => r.status !== 'COMPLETED' && r.status !== 'REJECTED'
  );

  const handleSaveGeniffy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!memoryNote.trim()) return;
    setMemoryBusy(true);
    try {
      const res = await geniffyApi.saveMemory({
        shop_id: activeShopId,
        scope_type: 'WORKFLOW',
        scope_id: 'shop-daily-ops',
        title: `${activeShop?.name || 'Shop'} Operational Note`,
        text: memoryNote.trim(),
      });
      setMemoryNote('');
      setMemoryOutput(`Saved to Geniffy (${String(res.geniffy_status || 'ok')})`);
    } catch (err: any) {
      setMemoryOutput(err?.message || 'Unable to save Geniffy context.');
    } finally {
      setMemoryBusy(false);
    }
  };

  const handleResumeGeniffy = async () => {
    setMemoryBusy(true);
    try {
      const res = await geniffyApi.continueWorkflow({
        shop_id: activeShopId,
        workflow_id: 'shop-daily-ops',
        query: memoryQuery.trim() || 'shop operations',
      });
      setMemoryOutput(JSON.stringify(res, null, 2));
    } catch (err: any) {
      setMemoryOutput(err?.message || 'Unable to query Geniffy memory.');
    } finally {
      setMemoryBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Editorial Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-[#20211F]/14 pb-5">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
            Shopkeeper Operating Console
          </p>
          <h1 className="font-display text-3xl sm:text-5xl mt-1">
            {activeShop?.name || 'Shop Overview'}
          </h1>
          <p className="font-mono-num text-xs text-[#30312E]/70 mt-1">
            ID: {shortId(activeShopId)} · {activeShop?.city || 'District'}
            {openReturns.length > 0 ? ` · ${openReturns.length} open return(s)` : ''}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link to="/shop/transactions">
            <KshanButton variant="accent">
              <Receipt className="w-4 h-4" /> New Transaction
            </KshanButton>
          </Link>
          <Link to="/shop/catalog">
            <KshanButton variant="secondary">
              <PackagePlus className="w-4 h-4" /> Add Product
            </KshanButton>
          </Link>
          <Link to="/shop/procurement">
            <KshanButton variant="secondary">
              <ShoppingBag className="w-4 h-4" /> Create PO
            </KshanButton>
          </Link>
        </div>
      </div>

      {/* Primary KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5">
          <p className="font-mono-num text-[11px] uppercase tracking-wider text-[#526B91]">
            Today&apos;s Sales
          </p>
          <p className="font-display text-3xl sm:text-4xl mt-2">
            {summary ? formatINR(summary.sales.daily_revenue) : '—'}
          </p>
          <p className="text-xs text-[#30312E]/70 mt-1">
            {summary ? `${summary.sales.committed_transactions} committed` : 'Loading…'}
          </p>
        </div>

        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5">
          <p className="font-mono-num text-[11px] uppercase tracking-wider text-[#526B91]">
            Weekly Revenue
          </p>
          <p className="font-display text-3xl sm:text-4xl mt-2">
            {summary ? formatINR(summary.sales.weekly_revenue) : '—'}
          </p>
          <p className="text-xs text-[#30312E]/70 mt-1">
            Margin: {summary?.gross_margin.margin_pct != null ? `${summary.gross_margin.margin_pct}%` : 'N/A'}
          </p>
        </div>

        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5">
          <p className="font-mono-num text-[11px] uppercase tracking-wider text-[#C56C45]">
            Reorder Alerts
          </p>
          <p className="font-display text-3xl sm:text-4xl mt-2">
            {summary ? summary.inventory.reorder_requirements.length : '—'}
          </p>
          <p className="text-xs text-[#30312E]/70 mt-1">
            {discrepancies.length} unverified stock items
          </p>
        </div>

        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5">
          <p className="font-mono-num text-[11px] uppercase tracking-wider text-[#89947D]">
            Delivery Success
          </p>
          <p className="font-display text-3xl sm:text-4xl mt-2">
            {summary ? `${Math.round(summary.delivery_performance.success_rate * 100)}%` : '—'}
          </p>
          <p className="text-xs text-[#30312E]/70 mt-1">
            {summary ? `${summary.delivery_performance.delivered}/${summary.delivery_performance.total_deliveries} delivered` : 'Loading…'}
          </p>
        </div>
      </div>

      {/* Main Operations Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel
          className="lg:col-span-7"
          eyebrow="Authoritative Stock & Advisory Signals"
          title="Attention Queue"
          action={
            <Link to="/shop/inventory" className="text-xs font-semibold text-[#C56C45] flex items-center gap-1">
              Manage Inventory <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          }
        >
          <div className="space-y-3">
            {summary?.inventory.reorder_requirements.map((item) => (
              <div
                key={item.product_id}
                className="p-3.5 bg-[#F3F0E8] border border-[#C56C45]/35 flex items-center justify-between gap-3"
              >
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="w-4 h-4 text-[#C56C45] shrink-0 mt-0.5" />
                  <div>
                    <div className="text-sm font-semibold">{item.name}</div>
                    <div className="text-xs text-[#30312E]/75">
                      Available: <span className="font-mono-num">{item.available_qty}</span> · Threshold:{' '}
                      <span className="font-mono-num">{item.reorder_threshold}</span>
                    </div>
                  </div>
                </div>
                <StatusPill status="LOW_STOCK" tone="orange" />
              </div>
            ))}

            {predictions.slice(0, 4).map((pred, idx) => (
              <div key={idx} className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/12 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono-num text-[11px] uppercase tracking-wider text-[#526B91]">
                    {pred.prediction_type.replace(/_/g, ' ')}
                  </span>
                  <span className="font-mono-num text-[11px] text-[#30312E]/70">
                    conf {(pred.confidence * 100).toFixed(0)}%
                  </span>
                </div>
                {pred.product_name && <div className="text-sm font-semibold">{pred.product_name}</div>}
                <p className="text-xs text-[#30312E]/85">{pred.recommendation}</p>
              </div>
            ))}

            {(!summary || (summary.inventory.reorder_requirements.length === 0 && predictions.length === 0)) && (
              <p className="text-sm text-[#30312E]/70">
                No active stock alerts or replenishment risks detected for this shop.
              </p>
            )}
          </div>
        </ArchitecturalPanel>

        {/* Live Authoritative Shop History */}
        <ArchitecturalPanel
          className="lg:col-span-5"
          eyebrow="Authoritative Shop Ledger"
          title="Recent Baskets & Deliveries"
        >
          <div className="space-y-4">
            <div>
              <div className="flex items-center justify-between mb-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#30312E]">
                  Transactions ({recentTxsQuery.data?.total ?? 0})
                </h3>
                <Link to="/shop/transactions" className="text-xs text-[#526B91] hover:underline">
                  View All
                </Link>
              </div>
              {recentTxsQuery.isLoading ? (
                <p className="text-xs text-[#30312E]/65">Loading transactions…</p>
              ) : recentTxs.length === 0 ? (
                <p className="text-xs text-[#30312E]/65">No transactions recorded for this shop yet.</p>
              ) : (
                <div className="space-y-1.5">
                  {recentTxs.map((tx) => (
                    <Link
                      key={tx.id}
                      to={`/shop/transactions/${tx.id}`}
                      className="flex items-center justify-between p-2.5 bg-[#F3F0E8] border border-[#20211F]/12 hover:border-[#C56C45]"
                    >
                      <span className="font-mono-num text-xs">
                        {shortId(tx.id)} · {tx.fulfillment_type} · {formatINR(tx.total_amount, tx.currency)}
                      </span>
                      <StatusPill status={tx.state} />
                    </Link>
                  ))}
                </div>
              )}
            </div>

            <div className="pt-3 border-t border-[#20211F]/10">
              <div className="flex items-center justify-between mb-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#30312E]">
                  Deliveries ({recentDeliveriesQuery.data?.total ?? 0})
                </h3>
                <Link to="/shop/deliveries" className="text-xs text-[#526B91] hover:underline">
                  Logistics
                </Link>
              </div>
              {recentDeliveriesQuery.isLoading ? (
                <p className="text-xs text-[#30312E]/65">Loading deliveries…</p>
              ) : recentDeliveries.length === 0 ? (
                <p className="text-xs text-[#30312E]/65">No delivery orders dispatched yet.</p>
              ) : (
                <div className="space-y-1.5">
                  {recentDeliveries.map((d) => (
                    <Link
                      key={d.id}
                      to="/shop/deliveries"
                      className="flex items-center justify-between p-2.5 bg-[#F3F0E8] border border-[#20211F]/12 hover:border-[#526B91]"
                    >
                      <span className="inline-flex items-center gap-1.5 text-xs">
                        <Truck className="w-3.5 h-3.5 text-[#526B91]" />
                        <span className="truncate max-w-[160px]">{d.delivery_address}</span>
                        {d.estimated_arrival_at && (
                          <span className="font-mono-num text-[10px] text-[#30312E]/60">
                            · {formatDateTime(d.estimated_arrival_at)}
                          </span>
                        )}
                      </span>
                      <StatusPill status={d.status} />
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>
        </ArchitecturalPanel>
      </div>

      {/* Geniffy Operational Memory Continuity */}
      <ArchitecturalPanel
        eyebrow="Geniffy Contextual Layer (Non-Authoritative)"
        title="Cross-Session Shop Workflow Memory"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <form onSubmit={handleSaveGeniffy} className="space-y-2.5">
            <label className="block text-xs font-semibold uppercase tracking-wider text-[#30312E]">
              Save Operational Note
            </label>
            <input
              value={memoryNote}
              onChange={(e) => setMemoryNote(e.target.value)}
              placeholder="e.g. Order 50kg Basmati from Metro Wholesale before Friday 10 AM."
              className={inputClass}
            />
            <KshanButton type="submit" variant="secondary" disabled={memoryBusy}>
              <BrainCircuit className="w-4 h-4 text-[#526B91]" /> Save to Geniffy
            </KshanButton>
          </form>

          <div className="space-y-2.5">
            <label className="block text-xs font-semibold uppercase tracking-wider text-[#30312E]">
              Resume Prior Context
            </label>
            <div className="flex gap-2">
              <input
                value={memoryQuery}
                onChange={(e) => setMemoryQuery(e.target.value)}
                className={inputClass}
              />
              <KshanButton variant="primary" onClick={handleResumeGeniffy} disabled={memoryBusy}>
                Resume
              </KshanButton>
            </div>
          </div>
        </div>
        {memoryOutput && (
          <pre className="mt-4 p-3 bg-[#20211F] text-[#F3F0E8] font-mono-num text-xs overflow-x-auto max-h-48">
            {memoryOutput}
          </pre>
        )}
      </ArchitecturalPanel>
    </div>
  );
};
