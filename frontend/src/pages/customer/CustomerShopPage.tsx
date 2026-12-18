import React, { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, MapPin, Plus, Search, ShoppingBag } from 'lucide-react';
import { shopsApi, transactionsApi } from '@/services/api/endpoints';
import { useAuthStore } from '@/stores/authStore';
import { KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatINR } from '@/utils/format';

export const CustomerShopPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const deviceId = useAuthStore((s) => s.deviceId);

  const [q, setQ] = useState('');
  const [category, setCategory] = useState('');
  const [sort, setSort] = useState<'name' | 'price_asc' | 'price_desc'>('name');
  const [fulfillment, setFulfillment] = useState<'PICKUP' | 'DELIVERY' | 'IN_STORE'>('DELIVERY');
  const [deliveryAddress, setDeliveryAddress] = useState('42 Indiranagar, Bengaluru');
  const [busyProductId, setBusyProductId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const shopQuery = useQuery({
    queryKey: ['discover-shop', id],
    queryFn: () => shopsApi.discoverOne(id!),
    enabled: Boolean(id),
  });

  const productsQuery = useQuery({
    queryKey: ['discover-shop-products', id, { q, category, sort }],
    queryFn: () =>
      shopsApi.discoverProducts(id!, {
        q: q.trim() || undefined,
        category: category || undefined,
        sort,
        limit: 100,
      }),
    enabled: Boolean(id),
  });

  const ordersQuery = useQuery({
    queryKey: ['customer-orders', 'shop', id],
    queryFn: () => transactionsApi.listCustomerOrders({ shop_id: id, limit: 10 }),
    enabled: Boolean(id),
  });

  const activeCart = useMemo(() => {
    const items = ordersQuery.data?.items || [];
    return items.find((o) => ['CREATED', 'ACTIVE', 'VALIDATING'].includes(o.state)) || null;
  }, [ordersQuery.data]);

  const categories = useMemo(() => {
    const items = productsQuery.data?.items || [];
    return Array.from(new Set(items.map((p) => p.category).filter(Boolean)));
  }, [productsQuery.data]);

  const handleAddToBasket = async (productId: string, productName: string) => {
    if (!id) return;
    setError(null);
    setNotice(null);
    setBusyProductId(productId);
    try {
      let txId = activeCart?.id;

      if (!txId) {
        const created = await transactionsApi.create({
          shop_id: id,
          fulfillment_type: fulfillment,
          delivery_address: fulfillment === 'DELIVERY' ? deliveryAddress.trim() : undefined,
          device_id: deviceId,
          party_role: 'CUSTOMER',
          items: [{ product_id: productId, quantity: '1' }],
        });
        txId = created.id;
      } else {
        const latest = await transactionsApi.get(txId);
        await transactionsApi.addItem(txId, {
          expected_version: latest.current_version,
          product_id: productId,
          quantity: '1',
          device_id: deviceId,
        });
      }

      await qc.invalidateQueries({ queryKey: ['customer-orders'] });
      await qc.invalidateQueries({ queryKey: ['transaction', txId] });
      setNotice(`Added "${productName}" to your basket.`);
    } catch (err: any) {
      setError(err?.message || 'Unable to add product to basket.');
    } finally {
      setBusyProductId(null);
    }
  };

  if (shopQuery.isLoading) {
    return <p className="text-sm text-[#30312E]/70 p-6">Loading shop storefront…</p>;
  }

  const shop = shopQuery.data;
  if (!shop) {
    return (
      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-6 space-y-3">
        <p className="text-sm text-[#8B3E1E]">Shop not found or currently inactive.</p>
        <Link to="/customer/discover">
          <KshanButton variant="secondary" size="sm">Browse Shops</KshanButton>
        </Link>
      </div>
    );
  }

  const products = productsQuery.data?.items || [];

  return (
    <div className="space-y-6 pb-20">
      <div>
        <Link
          to="/customer/discover"
          className="inline-flex items-center gap-1.5 text-xs text-[#30312E]/70 hover:text-[#20211F] mb-3"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Shop Directory
        </Link>

        {/* Storefront Banner */}
        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 sm:p-6 flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="text-[10px] uppercase tracking-[0.2em] px-2 py-0.5 bg-[#F3F0E8] border border-[#20211F]/12 font-semibold text-[#526B91]">
              {shop.category.replace('GROCERY_KIRANA', 'KIRANA & GROCERY').replace(/_/g, ' ')}
            </span>
            <h1 className="font-display text-3xl sm:text-4xl mt-2">{shop.name}</h1>
            <p className="text-xs text-[#30312E]/70 mt-1 flex items-center gap-1.5">
              <MapPin className="w-3.5 h-3.5 text-[#C56C45]" />
              {[shop.address, shop.city].filter(Boolean).join(', ') || 'Neighbourhood storefront'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Fulfillment Type"
              value={fulfillment}
              onChange={(e) => setFulfillment(e.target.value as 'PICKUP' | 'DELIVERY' | 'IN_STORE')}
              className={`${inputClass} w-auto text-xs`}
            >
              <option value="DELIVERY">Home Delivery</option>
              <option value="PICKUP">Store Pickup</option>
              <option value="IN_STORE">In-Store Shopping</option>
            </select>

            {activeCart && (
              <KshanButton variant="accent" size="sm" onClick={() => navigate(`/customer/cart?tx=${activeCart.id}`)}>
                <ShoppingBag className="w-3.5 h-3.5" /> View Basket ({activeCart.items.length}) ·{' '}
                {formatINR(activeCart.total_amount, activeCart.currency)}
              </KshanButton>
            )}
          </div>
        </div>
      </div>

      {fulfillment === 'DELIVERY' && !activeCart && (
        <div className="bg-[#FAF8F3] border border-[#20211F]/12 p-4 flex flex-col sm:flex-row sm:items-center gap-3">
          <span className="text-xs font-medium text-[#30312E] shrink-0">Delivery address:</span>
          <input
            aria-label="Delivery address"
            value={deliveryAddress}
            onChange={(e) => setDeliveryAddress(e.target.value)}
            placeholder="Enter your delivery address"
            className={inputClass}
          />
        </div>
      )}

      {notice && (
        <div className="p-3.5 bg-[#89947D]/18 border border-[#89947D]/45 text-xs text-[#2F3A26] font-medium flex items-center justify-between gap-3">
          <span>{notice}</span>
          {activeCart && (
            <Link to={`/customer/cart?tx=${activeCart.id}`} className="underline font-semibold">
              Go to Basket →
            </Link>
          )}
        </div>
      )}
      {error && (
        <div role="alert" className="p-3.5 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E] font-medium">
          {error}
        </div>
      )}

      {/* Search & Category Controls */}
      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-[#30312E]/50 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            aria-label="Search products"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search products in this shop…"
            className={`${inputClass} pl-10`}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setCategory('')}
            className={`px-3 py-1.5 text-xs border cursor-pointer ${
              category === ''
                ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                : 'bg-[#FAF8F3] border-[#20211F]/14'
            }`}
          >
            All
          </button>
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`px-3 py-1.5 text-xs border cursor-pointer ${
                category === cat
                  ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                  : 'bg-[#FAF8F3] border-[#20211F]/14'
              }`}
            >
              {cat}
            </button>
          ))}

          <select
            aria-label="Sort products"
            value={sort}
            onChange={(e) => setSort(e.target.value as 'name' | 'price_asc' | 'price_desc')}
            className={`${inputClass} w-auto text-xs`}
          >
            <option value="name">Name (A–Z)</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
          </select>
        </div>
      </div>

      {/* Product Grid */}
      {productsQuery.isLoading ? (
        <p className="text-sm text-[#30312E]/65">Loading storefront catalogue…</p>
      ) : products.length === 0 ? (
        <div className="bg-[#FAF8F3] border border-[#20211F]/12 p-8 text-sm text-[#30312E]/70">
          No products found matching your search.
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {products.map((product) => (
            <div
              key={product.id}
              className="bg-[#FAF8F3] border border-[#20211F]/14 p-5 flex flex-col justify-between gap-4"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[10px] uppercase tracking-[0.16em] text-[#526B91] font-semibold">
                    {product.category}
                  </span>
                  <StatusPill
                    status={product.in_stock ? 'IN STOCK' : 'OUT OF STOCK'}
                    tone={product.in_stock ? 'sage' : 'orange'}
                  />
                </div>
                <Link to={`/customer/shops/${shop.id}/products/${product.id}`}>
                  <h2 className="font-display text-xl mt-2 text-[#20211F] hover:text-[#526B91] transition-colors">
                    {product.name}
                  </h2>
                </Link>
                {product.brand && (
                  <p className="text-xs text-[#30312E]/60 mt-0.5">{product.brand}</p>
                )}
                {product.description && (
                  <p className="text-xs text-[#30312E]/75 mt-2 line-clamp-2">{product.description}</p>
                )}
              </div>

              <div className="pt-3 border-t border-[#20211F]/10 flex items-center justify-between gap-2">
                <div>
                  <span className="font-mono-num text-base font-semibold">
                    {formatINR(product.selling_price, shop.currency)}
                  </span>
                  <span className="text-xs text-[#30312E]/65"> / {product.unit}</span>
                </div>

                <div className="flex items-center gap-2">
                  <Link
                    to={`/customer/shops/${shop.id}/products/${product.id}`}
                    className="text-xs text-[#526B91] hover:underline"
                  >
                    Details
                  </Link>
                  <KshanButton
                    size="sm"
                    variant="primary"
                    disabled={!product.in_stock || busyProductId === product.id}
                    onClick={() => handleAddToBasket(product.id, product.name)}
                  >
                    <Plus className="w-3.5 h-3.5" />
                    {busyProductId === product.id ? 'Adding…' : product.in_stock ? 'Add' : 'Out'}
                  </KshanButton>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
