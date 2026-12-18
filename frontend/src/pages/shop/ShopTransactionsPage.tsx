import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, Plus, Receipt } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { productsApi, transactionsApi } from '@/services/api/endpoints';
import { kshanDb } from '@/services/storage/kshanDb';
import { useAuthStore } from '@/stores/authStore';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import {
  ArchitecturalPanel,
  EmptyState,
  FieldLabel,
  KshanButton,
  StatusPill,
  inputClass,
} from '@/components/ui/Primitives';
import { formatDateTime, formatINR, shortId } from '@/utils/format';
import type { TransactionState } from '@/types/api';

export const ShopTransactionsPage: React.FC = () => {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { activeShopId } = useShopWorkspace();
  const deviceId = useAuthStore((s) => s.deviceId);

  const [stateFilter, setStateFilter] = useState<'' | TransactionState>('');
  const [offset, setOffset] = useState(0);
  const limit = 15;

  const [lookupId, setLookupId] = useState('');
  const [fulfillment, setFulfillment] = useState<'IN_STORE' | 'PICKUP' | 'DELIVERY'>('IN_STORE');
  const [customerPhone, setCustomerPhone] = useState('');
  const [deliveryAddress, setDeliveryAddress] = useState('');
  const [firstProductId, setFirstProductId] = useState('');
  const [firstQty, setFirstQty] = useState('1');
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const productsQuery = useQuery({
    queryKey: ['shop-products', activeShopId],
    queryFn: () => productsApi.list(activeShopId!, { limit: 100 }),
    enabled: Boolean(activeShopId),
  });

  const txsQuery = useQuery({
    queryKey: ['shop-transactions', activeShopId, { stateFilter, offset }],
    queryFn: () =>
      transactionsApi.listByShop(activeShopId!, {
        state: stateFilter || undefined,
        limit,
        offset,
      }),
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) return <NoShopNotice />;

  const products = productsQuery.data?.items || [];
  const txs = txsQuery.data?.items || [];
  const total = txsQuery.data?.total || 0;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setCreating(true);
    try {
      const tx = await transactionsApi.create({
        shop_id: activeShopId,
        customer_phone: customerPhone.trim() || null,
        fulfillment_type: fulfillment,
        delivery_address: fulfillment === 'DELIVERY' ? deliveryAddress.trim() || null : null,
        device_id: deviceId,
        party_role: 'SHOPKEEPER',
        items: firstProductId ? [{ product_id: firstProductId, quantity: firstQty || '1' }] : [],
      });
      await kshanDb.indexEntity({
        kind: 'transaction',
        id: tx.id,
        shopId: tx.shop_id,
        label: `${tx.fulfillment_type} · ${formatINR(tx.total_amount, tx.currency)}`,
        status: tx.state,
      });
      await qc.invalidateQueries({ queryKey: ['shop-transactions'] });
      navigate(`/shop/transactions/${tx.id}`);
    } catch (err: any) {
      setError(err?.message || 'Unable to create transaction.');
    } finally {
      setCreating(false);
    }
  };

  const handleOpenById = (e: React.FormEvent) => {
    e.preventDefault();
    if (!lookupId.trim()) return;
    navigate(`/shop/transactions/${lookupId.trim()}`);
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
          Core Transaction Integrity Engine
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">POS & Shared Baskets</h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel className="lg:col-span-5" eyebrow="Start Transaction" title="New Counter or Delivery Basket">
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <FieldLabel label="Fulfillment">
                <select value={fulfillment} onChange={(e) => setFulfillment(e.target.value as any)} className={inputClass}>
                  <option value="IN_STORE">In-Store Counter</option>
                  <option value="PICKUP">Store Pickup</option>
                  <option value="DELIVERY">Home Delivery</option>
                </select>
              </FieldLabel>
              <FieldLabel label="Customer Phone" hint="Optional">
                <input
                  value={customerPhone}
                  onChange={(e) => setCustomerPhone(e.target.value)}
                  placeholder="+919900000002"
                  className={inputClass}
                />
              </FieldLabel>
            </div>

            {fulfillment === 'DELIVERY' && (
              <FieldLabel label="Delivery Address">
                <input
                  value={deliveryAddress}
                  onChange={(e) => setDeliveryAddress(e.target.value)}
                  placeholder="42 Indiranagar, Bengaluru"
                  className={inputClass}
                />
              </FieldLabel>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
              <div className="sm:col-span-8">
                <FieldLabel label="Initial Item" hint="Optional">
                  <select value={firstProductId} onChange={(e) => setFirstProductId(e.target.value)} className={inputClass}>
                    <option value="">Empty basket (add items next)</option>
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({formatINR(p.selling_price)}/{p.unit})
                      </option>
                    ))}
                  </select>
                </FieldLabel>
              </div>
              <div className="sm:col-span-4">
                <FieldLabel label="Qty">
                  <input type="number" step="0.001" value={firstQty} onChange={(e) => setFirstQty(e.target.value)} className={inputClass} />
                </FieldLabel>
              </div>
            </div>

            {error && <p className="text-xs text-[#9E3F33]">{error}</p>}

            <KshanButton type="submit" variant="accent" size="lg" className="w-full" disabled={creating}>
              <Plus className="w-4 h-4" /> {creating ? 'Creating Basket…' : 'Open Shared Basket'}
            </KshanButton>
          </form>

          <form onSubmit={handleOpenById} className="mt-5 pt-4 border-t border-[#20211F]/12 flex gap-2">
            <input
              value={lookupId}
              onChange={(e) => setLookupId(e.target.value)}
              placeholder="Jump to Transaction UUID"
              className={`${inputClass} font-mono-num text-xs`}
            />
            <KshanButton type="submit" variant="secondary" size="sm">
              Open <ArrowRight className="w-3.5 h-3.5" />
            </KshanButton>
          </form>
        </ArchitecturalPanel>

        <ArchitecturalPanel
          className="lg:col-span-7"
          eyebrow={`Authoritative History (${total})`}
          title="Shop Transactions"
          action={
            <select
              aria-label="Filter transactions by state"
              value={stateFilter}
              onChange={(e) => {
                setStateFilter(e.target.value as '' | TransactionState);
                setOffset(0);
              }}
              className={`${inputClass} w-auto text-xs`}
            >
              <option value="">All States</option>
              <option value="CREATED">Created</option>
              <option value="ACTIVE">Active</option>
              <option value="APPROVED">Approved</option>
              <option value="PAYMENT_PENDING">Payment Pending</option>
              <option value="PAID">Paid</option>
              <option value="COMMITTED">Committed</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
          }
        >
          {txsQuery.isLoading ? (
            <p className="text-xs text-[#30312E]/65">Loading transactions…</p>
          ) : txs.length === 0 ? (
            <EmptyState
              title="No transactions found"
              description="Create a new shared basket on the left or wait for customer orders to arrive."
            />
          ) : (
            <div className="space-y-2">
              {txs.map((tx) => (
                <Link
                  key={tx.id}
                  to={`/shop/transactions/${tx.id}`}
                  className="flex items-center justify-between p-3.5 bg-[#F3F0E8] border border-[#20211F]/14 hover:border-[#C56C45]"
                >
                  <div>
                    <div className="inline-flex items-center gap-2 text-sm font-semibold">
                      <Receipt className="w-3.5 h-3.5 text-[#C56C45]" />
                      {tx.fulfillment_type} · {formatINR(tx.total_amount, tx.currency)}
                    </div>
                    <div className="font-mono-num text-[11px] text-[#30312E]/70 mt-0.5">
                      #{shortId(tx.id)} · v{tx.current_version} · {tx.items.length} item(s) ·{' '}
                      {tx.committed_at
                        ? formatDateTime(tx.committed_at)
                        : tx.approved_at
                        ? formatDateTime(tx.approved_at)
                        : formatDateTime(tx.expires_at)}
                    </div>
                  </div>
                  <StatusPill status={tx.state} />
                </Link>
              ))}
            </div>
          )}

          {total > limit && (
            <div className="flex items-center justify-between pt-4">
              <KshanButton
                size="sm"
                variant="secondary"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - limit))}
              >
                Previous
              </KshanButton>
              <span className="font-mono-num text-xs text-[#30312E]/70">
                {offset + 1}–{Math.min(offset + limit, total)} of {total}
              </span>
              <KshanButton
                size="sm"
                variant="secondary"
                disabled={offset + limit >= total}
                onClick={() => setOffset(offset + limit)}
              >
                Next
              </KshanButton>
            </div>
          )}
        </ArchitecturalPanel>
      </div>
    </div>
  );
};
