import React, { useState } from 'react';
import { Building2, Plus } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { shopsApi } from '@/services/api/endpoints';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import type { ShopCategory } from '@/types/api';

export const NoShopNotice: React.FC<{ roleHint?: string }> = ({ roleHint }) => {
  const user = useAuthStore((s) => s.user);
  const { accessibleShops, setActiveShopId, connectShopById, registerCreatedShop } = useShopWorkspace();
  const [showUuid, setShowUuid] = useState(false);
  const [shopIdInput, setShopIdInput] = useState('');
  const [shopName, setShopName] = useState('');
  const [category, setCategory] = useState<ShopCategory>('GROCERY_KIRANA');
  const [city, setCity] = useState('Bengaluru');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const canCreate = user?.global_role === 'SHOP_OWNER' || user?.global_role === 'PLATFORM_ADMIN';

  const handleConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!shopIdInput.trim()) return;
    setBusy(true);
    try {
      await connectShopById(shopIdInput.trim());
    } catch (err: any) {
      setError(err?.message || 'Unable to connect to that shop.');
    } finally {
      setBusy(false);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user || !shopName.trim()) return;
    setError(null);
    setBusy(true);
    try {
      const created = await shopsApi.create({
        name: shopName.trim(),
        category,
        phone: user.phone,
        city,
        address: 'Commercial District',
        latitude: 12.9716,
        longitude: 77.5946,
      });
      await registerCreatedShop(created);
    } catch (err: any) {
      setError(err?.message || 'Failed to create shop.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <ArchitecturalPanel
      eyebrow="Workspace Selection"
      title={canCreate ? 'Select or Create Your Shop' : 'Select an Authorised Workspace'}
      className="max-w-2xl"
    >
      <p className="text-sm text-[#30312E] mb-5">
        {roleHint ||
          'Choose one of your authorised shops below, or create a new storefront if you are a shop owner.'}
      </p>

      {accessibleShops.length > 0 && (
        <div className="space-y-2 mb-6">
          {accessibleShops.map((s) => (
            <button
              key={s.shop_id}
              type="button"
              onClick={() => setActiveShopId(s.shop_id)}
              className="w-full text-left p-3.5 bg-[#F3F0E8] border border-[#20211F]/16 hover:border-[#C56C45] flex items-center justify-between cursor-pointer"
            >
              <div>
                <div className="text-sm font-semibold">{s.name}</div>
                <div className="font-mono-num text-[11px] text-[#30312E]/70">
                  {s.category} · {s.city || 'District'}
                </div>
              </div>
              <StatusPill status={s.role} />
            </button>
          ))}
        </div>
      )}

      {canCreate && (
        <form onSubmit={handleCreate} className="space-y-3 pt-2 border-t border-[#20211F]/12">
          <FieldLabel htmlFor="new-shop-name" label="Create New Shop">
            <input
              id="new-shop-name"
              value={shopName}
              onChange={(e) => setShopName(e.target.value)}
              placeholder="Annapurna Kirana"
              className={inputClass}
              required
            />
          </FieldLabel>
          <div className="grid grid-cols-2 gap-2">
            <select
              aria-label="Shop category"
              value={category}
              onChange={(e) => setCategory(e.target.value as ShopCategory)}
              className={inputClass}
            >
              <option value="GROCERY_KIRANA">Kirana / Grocery</option>
              <option value="CLOTHING">Clothing</option>
              <option value="ELECTRONICS">Electronics</option>
              <option value="HARDWARE">Hardware</option>
              <option value="STATIONERY">Stationery</option>
              <option value="GENERAL">General</option>
            </select>
            <input
              aria-label="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="City"
              className={inputClass}
            />
          </div>
          <KshanButton type="submit" variant="accent" disabled={busy}>
            <Plus className="w-4 h-4" /> Create Shop
          </KshanButton>
        </form>
      )}

      <div className="mt-5 pt-3 border-t border-[#20211F]/10">
        <button
          type="button"
          onClick={() => setShowUuid((v) => !v)}
          className="text-xs font-mono-num text-[#526B91] underline cursor-pointer"
        >
          {showUuid ? 'Hide developer fallback' : 'Admin / Dev: Connect by Shop UUID'}
        </button>
        {showUuid && (
          <form onSubmit={handleConnect} className="mt-3 flex gap-2">
            <input
              value={shopIdInput}
              onChange={(e) => setShopIdInput(e.target.value)}
              placeholder="e.g. 550e8400-e29b-41d4..."
              className={`${inputClass} font-mono-num text-xs`}
            />
            <KshanButton type="submit" variant="secondary" disabled={busy}>
              <Building2 className="w-4 h-4" /> Connect
            </KshanButton>
          </form>
        )}
      </div>

      {error && (
        <p role="alert" className="mt-4 text-xs text-[#9E3F33] font-medium">
          {error}
        </p>
      )}
    </ArchitecturalPanel>
  );
};
