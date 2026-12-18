import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { analyticsApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, StatusPill } from '@/components/ui/Primitives';
import { formatINR } from '@/utils/format';

export const ShopAnalyticsPage: React.FC = () => {
  const { activeShopId } = useShopWorkspace();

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

  if (!activeShopId) return <NoShopNotice />;

  const s = summaryQuery.data;
  const preds = predictionsQuery.data?.predictions || [];

  const revSeries = s
    ? [
        { label: 'Daily', value: Number(s.sales.daily_revenue) },
        { label: 'Weekly', value: Number(s.sales.weekly_revenue) },
        { label: 'Monthly', value: Number(s.sales.monthly_revenue) },
      ]
    : [];
  const maxRev = Math.max(1, ...revSeries.map((r) => r.value));

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
          Operational Intelligence & Advisory Forecasting
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Analytics & Forecasting</h1>
      </div>

      {s && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <ArchitecturalPanel className="lg:col-span-6" eyebrow="Revenue Horizon" title="Sales Trajectory">
              <div className="space-y-4">
                {revSeries.map((r) => (
                  <div key={r.label} className="space-y-1">
                    <div className="flex justify-between text-xs font-mono-num">
                      <span>{r.label}</span>
                      <span>{formatINR(r.value)}</span>
                    </div>
                    <div className="h-3 bg-[#EAE5D9] border border-[#20211F]/10">
                      <div
                        className="h-full bg-[#C56C45]"
                        style={{ width: `${Math.max(4, (r.value / maxRev) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
                <div className="pt-3 border-t border-[#20211F]/10 flex justify-between text-xs font-mono-num">
                  <span>Gross Margin: {formatINR(s.gross_margin.amount)}</span>
                  <span>Turnover Ratio: {s.inventory.stock_turnover_ratio}x</span>
                </div>
              </div>
            </ArchitecturalPanel>

            <ArchitecturalPanel className="lg:col-span-6" eyebrow="Health & Risk" title="Risk & Fulfilment Ratios">
              <dl className="grid grid-cols-2 gap-4 text-sm">
                <div className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/12">
                  <dt className="text-xs text-[#30312E]/70">Delivery Success</dt>
                  <dd className="font-display text-2xl mt-1">
                    {Math.round(s.delivery_performance.success_rate * 100)}%
                  </dd>
                </div>
                <div className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/12">
                  <dt className="text-xs text-[#30312E]/70">Return Rate</dt>
                  <dd className="font-display text-2xl mt-1">
                    {(s.risk_metrics.return_rate * 100).toFixed(1)}%
                  </dd>
                </div>
                <div className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/12">
                  <dt className="text-xs text-[#30312E]/70">TX Failure Rate</dt>
                  <dd className="font-display text-2xl mt-1">
                    {(s.risk_metrics.transaction_failure_rate * 100).toFixed(1)}%
                  </dd>
                </div>
                <div className="p-3.5 bg-[#F3F0E8] border border-[#20211F]/12">
                  <dt className="text-xs text-[#30312E]/70">Pay Discrepancies</dt>
                  <dd className="font-display text-2xl mt-1">
                    {s.risk_metrics.payment_reconciliation_discrepancies}
                  </dd>
                </div>
              </dl>
            </ArchitecturalPanel>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <ArchitecturalPanel eyebrow="Product Velocity" title="Top & Slow Moving SKUs">
              <div className="space-y-2 text-xs">
                <p className="font-semibold uppercase tracking-wider text-[#89947D]">Top Selling</p>
                {s.top_selling_products.map((p) => (
                  <div key={p.product_id} className="flex justify-between p-2 bg-[#F3F0E8] border border-[#20211F]/10">
                    <span>{p.name}</span>
                    <span className="font-mono-num">{p.units_sold} sold</span>
                  </div>
                ))}
                <p className="font-semibold uppercase tracking-wider text-[#C56C45] pt-2">Slow Moving</p>
                {s.slow_moving_products.map((p) => (
                  <div key={p.product_id} className="flex justify-between p-2 bg-[#F3F0E8] border border-[#20211F]/10">
                    <span>{p.name}</span>
                    <span className="font-mono-num">{p.units_sold} sold</span>
                  </div>
                ))}
              </div>
            </ArchitecturalPanel>

            <ArchitecturalPanel eyebrow="Advisory Only (Heuristic v1)" title="Replenishment & Risk Forecasts">
              <div className="space-y-2.5">
                {preds.length === 0 ? (
                  <p className="text-sm text-[#30312E]/70">No forecast advisories triggered in the 14-day window.</p>
                ) : (
                  preds.map((pr, i) => (
                    <div key={i} className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 space-y-1 text-xs">
                      <div className="flex justify-between">
                        <StatusPill status={pr.prediction_type} />
                        <span className="font-mono-num">{Math.round(pr.confidence * 100)}% conf</span>
                      </div>
                      <div className="font-semibold">{pr.product_name || pr.delivery_id}</div>
                      <p className="text-[#30312E]/80">{pr.explanation}</p>
                      <p className="text-[#526B91] font-medium">{pr.recommendation}</p>
                    </div>
                  ))
                )}
              </div>
            </ArchitecturalPanel>
          </div>
        </>
      )}
    </div>
  );
};
