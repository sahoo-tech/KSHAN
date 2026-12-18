import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, MapPin, Search, Store } from 'lucide-react';
import { shopsApi } from '@/services/api/endpoints';
import { KshanButton, inputClass } from '@/components/ui/Primitives';
import type { ShopCategory } from '@/types/api';

const CATEGORIES: Array<{ value: '' | ShopCategory; label: string }> = [
  { value: '', label: 'All Shops' },
  { value: 'GROCERY_KIRANA', label: 'Kirana' },
  { value: 'PHARMACY', label: 'Pharmacy' },
  { value: 'CLOTHING', label: 'Clothing' },
  { value: 'ELECTRONICS', label: 'Electronics' },
  { value: 'HARDWARE', label: 'Hardware' },
  { value: 'STATIONERY', label: 'Stationery' },
  { value: 'GENERAL', label: 'General' },
];

export const CustomerDiscoverPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [q, setQ] = useState(searchParams.get('q') || '');
  const [category, setCategory] = useState<'' | ShopCategory>((searchParams.get('category') as '' | ShopCategory) || '');
  const [city, setCity] = useState(searchParams.get('city') || '');
  const [sort, setSort] = useState<'name' | 'newest'>('newest');
  const [offset, setOffset] = useState(0);
  const limit = 12;

  useEffect(() => {
    setQ(searchParams.get('q') || '');
    setCategory((searchParams.get('category') as '' | ShopCategory) || '');
    setOffset(0);
  }, [searchParams]);

  const shopsQuery = useQuery({
    queryKey: ['discover-shops', { q, category, city, sort, offset }],
    queryFn: () =>
      shopsApi.discover({
        q: q.trim() || undefined,
        category: category || undefined,
        city: city.trim() || undefined,
        sort,
        limit,
        offset,
      }),
  });

  const applyCategory = (nextCat: '' | ShopCategory) => {
    setCategory(nextCat);
    setOffset(0);
    const nextParams = new URLSearchParams(searchParams);
    if (nextCat) nextParams.set('category', nextCat);
    else nextParams.delete('category');
    setSearchParams(nextParams, { replace: true });
  };

  const shops = shopsQuery.data?.items || [];
  const total = shopsQuery.data?.total || 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#20211F]/12 pb-4">
        <div>
          <p className="text-[11px] uppercase tracking-[0.22em] text-[#526B91] font-semibold">
            Directory
          </p>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">Discover Neighbourhood Shops</h1>
        </div>
        <span className="text-xs text-[#30312E]/70">
          {total} active store{total === 1 ? '' : 's'}
        </span>
      </div>

      {/* Filters */}
      <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-4 sm:p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
          <div className="sm:col-span-5 relative">
            <Search className="w-4 h-4 text-[#30312E]/50 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              aria-label="Search shops"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setOffset(0);
              }}
              placeholder="Search shop name or address…"
              className={`${inputClass} pl-10`}
            />
          </div>
          <div className="sm:col-span-4">
            <input
              aria-label="Filter by city"
              value={city}
              onChange={(e) => {
                setCity(e.target.value);
                setOffset(0);
              }}
              placeholder="Filter by city (e.g. Bengaluru)"
              className={inputClass}
            />
          </div>
          <div className="sm:col-span-3">
            <select
              aria-label="Sort shops"
              value={sort}
              onChange={(e) => setSort(e.target.value as 'name' | 'newest')}
              className={inputClass}
            >
              <option value="newest">Newest Added</option>
              <option value="name">Alphabetical (A–Z)</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {CATEGORIES.map((c) => (
            <button
              key={c.value || 'all'}
              type="button"
              onClick={() => applyCategory(c.value)}
              className={`px-3 py-1.5 text-xs border transition-colors cursor-pointer ${
                category === c.value
                  ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                  : 'bg-[#F3F0E8] text-[#20211F] border-[#20211F]/14 hover:border-[#20211F]/40'
              }`}
            >
              {c.label}
            </button>
          ))}
        </div>
      </div>

      {/* Results Grid */}
      {shopsQuery.isLoading ? (
        <p className="text-sm text-[#30312E]/65">Loading shops…</p>
      ) : shops.length === 0 ? (
        <div className="bg-[#FAF8F3] border border-[#20211F]/14 p-8 text-center space-y-3">
          <p className="text-sm text-[#30312E]/75">No shops match your current filters.</p>
          <KshanButton
            variant="secondary"
            size="sm"
            onClick={() => {
              setQ('');
              setCity('');
              applyCategory('');
            }}
          >
            Reset Filters
          </KshanButton>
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
                  <Store className="w-4 h-4 text-[#30312E]/40 group-hover:text-[#C56C45]" />
                </div>
                <h2 className="font-display text-2xl mt-3 text-[#20211F]">{shop.name}</h2>
                <p className="text-xs text-[#30312E]/70 mt-1 flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5 text-[#C56C45] shrink-0" />
                  <span>{[shop.address, shop.city].filter(Boolean).join(', ') || 'Local store'}</span>
                </p>
              </div>
              <div className="pt-3 border-t border-[#20211F]/10 flex items-center justify-between text-xs font-medium">
                <span>Enter Storefront</span>
                <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
              </div>
            </Link>
          ))}
        </div>
      )}

      {total > limit && (
        <div className="flex items-center justify-between pt-2">
          <KshanButton
            variant="secondary"
            size="sm"
            disabled={offset === 0}
            onClick={() => setOffset(Math.max(0, offset - limit))}
          >
            Previous
          </KshanButton>
          <span className="text-xs text-[#30312E]/70">
            Showing {offset + 1}–{Math.min(offset + limit, total)} of {total}
          </span>
          <KshanButton
            variant="secondary"
            size="sm"
            disabled={offset + limit >= total}
            onClick={() => setOffset(offset + limit)}
          >
            Next
          </KshanButton>
        </div>
      )}
    </div>
  );
};
