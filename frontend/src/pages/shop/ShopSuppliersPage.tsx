import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Building2, Plus } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { procurementApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, FieldLabel, KshanButton, inputClass } from '@/components/ui/Primitives';

export const ShopSuppliersPage: React.FC = () => {
  const { activeShopId } = useShopWorkspace();
  const qc = useQueryClient();
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [address, setAddress] = useState('');
  const [terms, setTerms] = useState('NET_15');
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const suppliersQuery = useQuery({
    queryKey: ['shop-suppliers', activeShopId],
    queryFn: () => procurementApi.listSuppliers(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) return <NoShopNotice />;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      await procurementApi.createSupplier({
        shop_id: activeShopId,
        name: name.trim(),
        phone: phone.trim(),
        address: address.trim(),
        payment_terms: terms,
      });
      setName('');
      setPhone('');
      setAddress('');
      await qc.invalidateQueries({ queryKey: ['shop-suppliers', activeShopId] });
    } catch (e: any) {
      setErr(e?.message || 'Unable to add supplier.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
          Wholesale Network
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Suppliers</h1>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel className="lg:col-span-5" eyebrow="Onboard Vendor" title="Add Supplier">
          <form onSubmit={handleCreate} className="space-y-3">
            <FieldLabel label="Supplier Name">
              <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Metro Cash & Carry" className={inputClass} required />
            </FieldLabel>
            <FieldLabel label="Phone">
              <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+919900000099" className={inputClass} required />
            </FieldLabel>
            <FieldLabel label="Address">
              <input value={address} onChange={(e) => setAddress(e.target.value)} placeholder="Yeshwanthpur APMC" className={inputClass} />
            </FieldLabel>
            <FieldLabel label="Payment Terms">
              <select value={terms} onChange={(e) => setTerms(e.target.value)} className={inputClass}>
                <option value="COD">COD</option>
                <option value="NET_7">NET 7</option>
                <option value="NET_15">NET 15</option>
                <option value="NET_30">NET 30</option>
              </select>
            </FieldLabel>
            {err && <p className="text-xs text-[#9E3F33]">{err}</p>}
            <KshanButton type="submit" variant="accent" className="w-full" disabled={busy}>
              <Plus className="w-4 h-4" /> Register Supplier
            </KshanButton>
          </form>
        </ArchitecturalPanel>

        <ArchitecturalPanel className="lg:col-span-7" eyebrow="Active Vendors" title="Shop Suppliers">
          <div className="space-y-3">
            {(suppliersQuery.data || []).map((s) => (
              <div key={s.id} className="p-4 bg-[#F3F0E8] border border-[#20211F]/14 flex items-center justify-between gap-4">
                <div>
                  <div className="font-semibold inline-flex items-center gap-1.5">
                    <Building2 className="w-4 h-4 text-[#526B91]" /> {s.name}
                  </div>
                  <div className="text-xs text-[#30312E]/75 mt-0.5">
                    {s.phone} · {s.address || 'No address'} · {s.payment_terms}
                  </div>
                </div>
                <div className="text-right font-mono-num text-xs">
                  <div className="font-semibold">{Math.round(s.reliability_score * 100)}% reliable</div>
                  <div className="text-[#30312E]/65">
                    {s.on_time_deliveries}/{s.total_deliveries} on-time
                  </div>
                </div>
              </div>
            ))}
          </div>
        </ArchitecturalPanel>
      </div>
    </div>
  );
};
