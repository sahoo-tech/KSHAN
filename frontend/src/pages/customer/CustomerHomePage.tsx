import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, MapPin, Package, Search, ShoppingBag, Store } from 'lucide-react';
import { shopsApi, transactionsApi } from '@/services/api/endpoints';
import { useAuthStore } from '@/stores/authStore';
import { KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatDateTime, formatINR, shortId } from '@/utils/format';
import type { ShopCategory } from '@/types/api';

const CATEGORIES: Array<{ key: ShopCategory; label: string; subtitle: string }> = [
  { key: 'GROCERY_KIRANA', label: 'Kirana & Groceries', subtitle: 'Daily staples & fresh produce' },
  { key: 'PHARMACY', label: 'Pharmacy', subtitle: 'Healthcare & wellness essentials' },
  { key: 'CLOTHING', label: 'Clothing', subtitle: 'Local apparel & tailoring' },
  { key: 'ELECTRONICS', label: 'Electronics', subtitle: 'Accessories & home gear' },
  { key: 'HARDWARE', label: 'Hardware', subtitle: 'Tools, electrical & fittings' },
  { key: 'STATIONERY', label: 'Stationery', subtitle: 'Books, paper & office supplies' },
];

export const CustomerHomePage: React.FC = () => {
  const user = useAuthStore((s) => s.user);
  const navigate = useNavigate();
  const [searchText, setSearchText] = useState('');

  const shopsQuery = useQuery({
    queryKey: ['discover-shops', 'home'],
    queryFn: () => shopsApi.discover({ sort: 'newest', limit: 6 }),
  });

  const ordersQuery = useQuery({
    queryKey: ['customer-orders', 'home'],
    queryFn: () => transactionsApi.listCustomerOrders({ limit: 4 }),
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    navigate(searchText.trim() ? `/customer/discover?q=${encodeURIComponent(searchText.trim())}` : '/customer/discover');
  };

  const shops = shopsQuery.data?.items || [];
  const orders = ordersQuery.data?.items || [];
  const openCarts = orders.filter((o) => !['COMMITTED', 'CANCELLED', 'RETURNED'].includes(o.state));

  return (
    <div className="space-y-10">
      {/* Editorial Ivory Welcome + Search */}
      <section className="bg-[#FAF8F3] border border-[#20211F]/14 p-6 sm:p-8 space-y-6">
        <div className="max-w-2xl space-y-2">
          <p className="text-[11px] uppercase tracking-[0.22em] text-[#526B91] font-semibold">
            Neighbourhood Commerce
          </p>
          <h1 className="font-display text-3xl sm:text-5xl leading-[1.06] text-[#20211F]">
            Welcome{user?.full_name ? `, ${user.full_name.split(' ')[0]}` : ''}. Browse local shops near you.
          </h1>
          <p className="text-sm text-[#30312E]/75">
            Discover nearby stores, build shared baskets live with shopkeepers, and track every delivery cleanly.
          </p>
        </div>

        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-3 max-w-2xl">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-[#30312E]/50 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Search shops by name, street, or city…"
              className={`${inputClass} pl-10`}
            />
          </div>
          <KshanButton type="submit" variant="primary" size="md">
            Find Shops
          </KshanButton>
        </form>

        {/* Categories */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
          {CATEGORIES.map((c) => (
            <Link
              key={c.key}
              to={`/customer/discover?category=${c.key}`}
              className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 hover:border-[#20211F]/40 transition-colors"
            >
              <div className="text-xs font-semibold text-[#20211F]">{c.label}</div>
              <div className="text-[11px] text-[#30312E]/65 mt-0.5 line-clamp-1">{c.subtitle}</div>
            </Link>
          ))}
        </div>
      </section>

      {/* Open Baskets Banner */}
      {openCarts.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-2xl">Continue Your Basket</h2>
            <Link to="/customer/cart" className="text-xs text-[#526B91] font-medium hover:underline">
              View Active Cart →
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {openCarts.slice(0, 2).map((cart) => (
              <div
                key={cart.id}
                className="bg-[#FAF8F3] border border-[#C56C45]/40 p-5 flex items-center justify-between gap-4"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <StatusPill status={cart.state} />
                    <span className="text-xs text-[#30312E]/70">
                      {cart.items.length} item{cart.items.length === 1 ? '' : 's'}
                    </span>
                  </div>
                  <div className="font-display text-xl mt-1.5">{cart.shop_name}</div>
                  <div className="font-mono-num text-sm font-semibold mt-0.5">
                    {formatINR(cart.total_amount, cart.currency)}
                  </div>
                </div>
                <Link to={`/customer/cart?tx=${cart.id}`}>
                  <KshanButton variant="accent" size="sm">
                    <ShoppingBag className="w-3.5 h-3.5" /> Open Basket
                  </KshanButton>
                </Link>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Available Neighbourhood Shops */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase tracking-[0.2em] text-[#526B91] font-semibold">
              Open Stores
            </p>
            <h2 className="font-display text-2xl mt-0.5">Neighbourhood Shops</h2>
          </div>
          <Link to="/customer/discover" className="inline-flex items-center gap-1 text-xs font-medium text-[#20211F] hover:underline">
            Explore All <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {shopsQuery.isLoading ? (
          <p className="text-sm text-[#30312E]/65">Finding active shops…</p>
        ) : shops.length === 0 ? (
          <div className="bg-[#FAF8F3] border border-[#20211F]/12 p-6 text-sm text-[#30312E]/75">
            No active neighbourhood shops are registered yet. Check back soon or browse the directory.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {shops.map((shop) => (
              <Link
                key={shop.id}
                to={`/customer/shops/${shop.id}`}
                className="group bg-[#FAF8F3] border border-[#20211F]/14 p-5 flex flex-col justify-between gap-4 hover:border-[#20211F]/45 transition-colors"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] uppercase tracking-[0.18em] px-2 py-0.5 bg-[#F3F0E8] border border-[#20211F]/12 font-semibold text-[#526B91]">
                      {shop.category.replace('GROCERY_KIRANA', 'KIRANA & GROCERY').replace(/_/g, ' ')}
                    </span>
                    <Store className="w-4 h-4 text-[#30312E]/40 group-hover:text-[#C56C45] transition-colors" />
                  </div>
                  <h3 className="font-display text-2xl mt-3 text-[#20211F]">{shop.name}</h3>
                  <p className="text-xs text-[#30312E]/70 mt-1 flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5 text-[#C56C45] shrink-0" />
                    <span className="line-clamp-1">
                      {[shop.address, shop.city].filter(Boolean).join(', ') || 'Neighbourhood storefront'}
                    </span>
                  </p>
                </div>

                <div className="pt-3 border-t border-[#20211F]/10 flex items-center justify-between text-xs font-medium text-[#20211F]">
                  <span>Browse products</span>
                  <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* Recent Orders */}
      {orders.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-2xl">Recent Orders</h2>
            <Link to="/customer/orders" className="text-xs text-[#526B91] font-medium hover:underline">
              Order History →
            </Link>
          </div>
          <div className="bg-[#FAF8F3] border border-[#20211F]/14 divide-y divide-[#20211F]/10">
            {orders.map((order) => (
              <Link
                key={order.id}
                to={
                  ['COMMITTED', 'CANCELLED', 'RETURNED'].includes(order.state)
                    ? `/customer/orders/${order.id}`
                    : `/customer/cart?tx=${order.id}`
                }
                className="p-4 flex flex-wrap items-center justify-between gap-3 hover:bg-[#F3F0E8]/60 transition-colors"
              >
                <div className="flex items-center gap-3">
                  <Package className="w-4 h-4 text-[#526B91]" />
                  <div>
                    <div className="text-sm font-semibold">{order.shop_name}</div>
                    <div className="text-xs text-[#30312E]/65">
                      Order #{shortId(order.id)} · {formatDateTime(order.created_at)}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <StatusPill status={order.delivery_status || order.state} />
                  <span className="font-mono-num text-sm font-semibold">
                    {formatINR(order.total_amount, order.currency)}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};
