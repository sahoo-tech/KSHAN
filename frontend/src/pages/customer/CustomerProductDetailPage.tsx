import React, { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, CheckCircle2, Plus, ShoppingBag } from 'lucide-react';
import { shopsApi, transactionsApi } from '@/services/api/endpoints';
import { useAuthStore } from '@/stores/authStore';
import { KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatINR } from '@/utils/format';

export const CustomerProductDetailPage: React.FC = () => {
  const { id: shopId, productId } = useParams<{ id: string; productId: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const deviceId = useAuthStore((s) => s.deviceId);

  const [qty, setQty] = useState('1');
  const [fulfillment, setFulfillment] = useState<'DELIVERY' | 'PICKUP' | 'IN_STORE'>('DELIVERY');
  const [deliveryAddress, setDeliveryAddress] = useState('42 Indiranagar, Bengaluru');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const shopQuery = useQuery({
    queryKey: ['discover-shop', shopId],
    queryFn: () => shopsApi.discoverOne(shopId!),
    enabled: Boolean(shopId),
  });

  const productQuery = useQuery({
    queryKey: ['discover-product', shopId, productId],
    queryFn: () => shopsApi.discoverProduct(shopId!, productId!),
    enabled: Boolean(shopId && productId),
  });

  const ordersQuery = useQuery({
    queryKey: ['customer-orders', 'shop', shopId],
    queryFn: () => transactionsApi.listCustomerOrders({ shop_id: shopId, limit: 10 }),
    enabled: Boolean(shopId),
  });

  const activeCart = useMemo(() => {
    const items = ordersQuery.data?.items || [];
    return items.find((o) => ['CREATED', 'ACTIVE', 'VALIDATING'].includes(o.state)) || null;
  }, [ordersQuery.data]);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shopId || !productId || Number(qty) <= 0) return;
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      let txId = activeCart?.id;

      if (!txId) {
        const created = await transactionsApi.create({
          shop_id: shopId,
          fulfillment_type: fulfillment,
          delivery_address: fulfillment === 'DELIVERY' ? deliveryAddress.trim() : undefined,
          device_id: deviceId,
          party_role: 'CUSTOMER',
          items: [{ product_id: productId, quantity: qty }],
        });
        txId = created.id;
      } else {
        const latest = await transactionsApi.get(txId);
        await transactionsApi.addItem(txId, {
          expected_version: latest.current_version,
          product_id: productId,
          quantity: qty,
          device_id: deviceId,
        });
      }

      await qc.invalidateQueries({ queryKey: ['customer-orders'] });
      await qc.invalidateQueries({ queryKey: ['transaction', txId] });
      setNotice('Added to your shopping basket.');
    } catch (err: any) {
      setError(err?.message || 'Unable to add item.');
    } finally {
      setBusy(false);
    }
  };

  if (productQuery.isLoading) {
    return <p className="text-sm text-[#30312E]/70 p-6">Loading product details…</p>;
  }

  const product = productQuery.data;
  const shop = shopQuery.data;

  if (!product) {
    return (
      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-6 space-y-3">
        <p className="text-sm text-[#8B3E1E]">Product not available.</p>
        <Link to={shopId ? `/customer/shops/${shopId}` : '/customer/discover'}>
          <KshanButton variant="secondary" size="sm">Back to Shop</KshanButton>
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-3xl space-y-6">
      <Link
        to={`/customer/shops/${shopId}`}
        className="inline-flex items-center gap-1.5 text-xs text-[#30312E]/70 hover:text-[#20211F]"
      >
        <ArrowLeft className="w-3.5 h-3.5" /> Back to {shop?.name || 'Storefront'}
      </Link>

      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-6 sm:p-8 space-y-6">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#20211F]/10 pb-5">
          <div>
            <span className="text-[10px] uppercase tracking-[0.2em] text-[#526B91] font-semibold">
              {product.category}
            </span>
            <h1 className="font-display text-3xl sm:text-4xl mt-1.5">{product.name}</h1>
            {product.brand && <p className="text-sm text-[#30312E]/70 mt-1">{product.brand}</p>}
          </div>

          <StatusPill
            status={product.in_stock ? 'IN STOCK' : 'OUT OF STOCK'}
            tone={product.in_stock ? 'sage' : 'orange'}
          />
        </div>

        <div className="flex flex-wrap items-baseline gap-2">
          <span className="font-mono-num text-3xl font-semibold text-[#20211F]">
            {formatINR(product.selling_price, shop?.currency || 'INR')}
          </span>
          <span className="text-sm text-[#30312E]/70">per {product.unit}</span>
          {Number(product.tax_rate) > 0 && (
            <span className="text-xs text-[#30312E]/60 ml-2">
              (+ {product.tax_rate}% tax)
            </span>
          )}
        </div>

        {product.description && (
          <p className="text-sm text-[#30312E]/80 leading-relaxed">{product.description}</p>
        )}

        <div className="flex flex-wrap gap-2 text-xs text-[#30312E]/75">
          <span className="px-2.5 py-1 bg-[#F3F0E8] border border-[#20211F]/12">
            Base unit: {product.base_unit}
          </span>
          {product.is_loose && (
            <span className="px-2.5 py-1 bg-[#F3F0E8] border border-[#20211F]/12">
              Sold by weight / loose quantity
            </span>
          )}
          {product.aliases.length > 0 && (
            <span className="px-2.5 py-1 bg-[#F3F0E8] border border-[#20211F]/12">
              Also known as: {product.aliases.map((a) => a.alias_text).join(', ')}
            </span>
          )}
        </div>

        {notice && (
          <div className="p-3.5 bg-[#89947D]/18 border border-[#89947D]/45 text-xs text-[#2F3A26] font-medium flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4" /> {notice}
            </span>
            {activeCart && (
              <Link to={`/customer/cart?tx=${activeCart.id}`} className="underline font-semibold">
                View Basket →
              </Link>
            )}
          </div>
        )}
        {error && (
          <div role="alert" className="p-3.5 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E] font-medium">
            {error}
          </div>
        )}

        <form onSubmit={handleAdd} className="space-y-4 pt-2 border-t border-[#20211F]/10">
          {!activeCart && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-[#30312E]/80 mb-1">
                  Order Mode
                </label>
                <select
                  value={fulfillment}
                  onChange={(e) => setFulfillment(e.target.value as 'DELIVERY' | 'PICKUP' | 'IN_STORE')}
                  className={inputClass}
                >
                  <option value="DELIVERY">Home Delivery</option>
                  <option value="PICKUP">Store Pickup</option>
                  <option value="IN_STORE">In-Store Shopping</option>
                </select>
              </div>
              {fulfillment === 'DELIVERY' && (
                <div>
                  <label className="block text-xs font-medium text-[#30312E]/80 mb-1">
                    Delivery Address
                  </label>
                  <input
                    value={deliveryAddress}
                    onChange={(e) => setDeliveryAddress(e.target.value)}
                    className={inputClass}
                    required
                  />
                </div>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-end gap-3">
            <div className="w-32">
              <label className="block text-xs font-medium text-[#30312E]/80 mb-1">
                Quantity ({product.unit})
              </label>
              <input
                type="number"
                step={product.is_loose ? '0.25' : '1'}
                min={product.is_loose ? '0.25' : '1'}
                value={qty}
                onChange={(e) => setQty(e.target.value)}
                className={inputClass}
                required
              />
            </div>

            <KshanButton
              type="submit"
              variant="accent"
              size="lg"
              disabled={!product.in_stock || busy}
            >
              <Plus className="w-4 h-4" />
              {busy ? 'Adding…' : product.in_stock ? 'Add to Basket' : 'Currently Out of Stock'}
            </KshanButton>

            {activeCart && (
              <KshanButton
                type="button"
                variant="secondary"
                size="lg"
                onClick={() => navigate(`/customer/cart?tx=${activeCart.id}`)}
              >
                <ShoppingBag className="w-4 h-4" /> Open Basket ({activeCart.items.length})
              </KshanButton>
            )}
          </div>
        </form>
      </div>
    </div>
  );
};
