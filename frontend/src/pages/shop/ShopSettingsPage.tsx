import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Shield, Trash2, UserPlus } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { authApi, geniffyApi, shopsApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatDateTime, formatINR } from '@/utils/format';
import type { UserRole } from '@/types/api';

export const ShopSettingsPage: React.FC = () => {
  const { activeShopId, activeShop } = useShopWorkspace();
  const qc = useQueryClient();

  const [memberPhone, setMemberPhone] = useState('');
  const [memberRole, setMemberRole] = useState<UserRole>('SHOP_STAFF');
  const [custName, setCustName] = useState('');
  const [custPhone, setCustPhone] = useState('');
  const [custCredit, setCustCredit] = useState('1000.00');
  const [custConsent, setCustConsent] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);

  const membersQuery = useQuery({
    queryKey: ['shop-members', activeShopId],
    queryFn: () => shopsApi.listMembers(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  const customersQuery = useQuery({
    queryKey: ['shop-customers', activeShopId],
    queryFn: () => shopsApi.listCustomers(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  const sessionsQuery = useQuery({
    queryKey: ['auth-sessions'],
    queryFn: () => authApi.sessions(),
  });

  const geniffyQuery = useQuery({
    queryKey: ['geniffy-status'],
    queryFn: () => geniffyApi.status(),
  });

  if (!activeShopId) return <NoShopNotice />;

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await shopsApi.addMember(activeShopId, { user_phone: memberPhone.trim(), role: memberRole });
      setMemberPhone('');
      setMsg('Shop member added.');
      await qc.invalidateQueries({ queryKey: ['shop-members', activeShopId] });
    } catch (e: any) {
      setMsg(e?.message || 'Unable to add member.');
    }
  };

  const handleAddCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await shopsApi.createCustomer(activeShopId, {
        name: custName.trim(),
        phone: custPhone.trim(),
        credit_limit: custCredit,
        store_credit_approved: Number(custCredit) > 0,
        geniffy_consent: custConsent,
      });
      setCustName('');
      setCustPhone('');
      setMsg('Customer profile saved.');
      await qc.invalidateQueries({ queryKey: ['shop-customers', activeShopId] });
    } catch (e: any) {
      setMsg(e?.message || 'Unable to create customer profile.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
          Tenancy, Members, Credit & Security
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Shop Settings</h1>
      </div>

      {msg && <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs">{msg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ArchitecturalPanel eyebrow="Team & Roles" title={`Members (${membersQuery.data?.length || 0})`}>
          <form onSubmit={handleAddMember} className="grid grid-cols-1 sm:grid-cols-3 gap-2 mb-4">
            <input value={memberPhone} onChange={(e) => setMemberPhone(e.target.value)} placeholder="+91 phone" className={inputClass} required />
            <select value={memberRole} onChange={(e) => setMemberRole(e.target.value as UserRole)} className={inputClass}>
              <option value="SHOP_STAFF">SHOP STAFF</option>
              <option value="DELIVERY_AGENT">DELIVERY AGENT</option>
              <option value="SUPPLIER">SUPPLIER</option>
              <option value="CUSTOMER">CUSTOMER</option>
            </select>
            <KshanButton type="submit" variant="primary">
              <UserPlus className="w-4 h-4" /> Add Member
            </KshanButton>
          </form>
          <div className="space-y-1.5 text-xs">
            {(membersQuery.data || []).map((m) => (
              <div key={m.id} className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/12 flex justify-between">
                <span className="font-mono-num">{m.user_id}</span>
                <StatusPill status={m.role} />
              </div>
            ))}
          </div>
        </ArchitecturalPanel>

        <ArchitecturalPanel eyebrow="Store Credit & Consent" title={`Customers (${customersQuery.data?.length || 0})`}>
          <form onSubmit={handleAddCustomer} className="space-y-2.5 mb-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <input value={custName} onChange={(e) => setCustName(e.target.value)} placeholder="Name" className={inputClass} required />
              <input value={custPhone} onChange={(e) => setCustPhone(e.target.value)} placeholder="+91 phone" className={inputClass} required />
              <input value={custCredit} onChange={(e) => setCustCredit(e.target.value)} placeholder="Credit limit" className={inputClass} />
            </div>
            <div className="flex items-center justify-between">
              <label className="text-xs inline-flex items-center gap-1.5 cursor-pointer">
                <input type="checkbox" checked={custConsent} onChange={(e) => setCustConsent(e.target.checked)} />
                Geniffy memory consent granted
              </label>
              <KshanButton type="submit" variant="accent" size="sm">
                Save Customer
              </KshanButton>
            </div>
          </form>
          <div className="space-y-1.5 text-xs">
            {(customersQuery.data || []).map((c) => (
              <div key={c.id} className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/12 flex justify-between">
                <span>{c.name} ({c.phone})</span>
                <span className="font-mono-num">
                  Limit {formatINR(c.credit_limit)} · Bal {formatINR(c.credit_balance)}
                </span>
              </div>
            ))}
          </div>
        </ArchitecturalPanel>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ArchitecturalPanel eyebrow="Active Devices" title="Device Sessions">
          <div className="space-y-2 text-xs">
            {(sessionsQuery.data || []).map((s) => (
              <div key={s.id} className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 flex items-center justify-between gap-2">
                <div>
                  <div className="font-semibold inline-flex items-center gap-1.5">
                    <Shield className="w-3.5 h-3.5 text-[#526B91]" /> {s.device_name} ({s.platform})
                  </div>
                  <div className="font-mono-num text-[11px] text-[#30312E]/70">
                    {s.device_id} · Seen {formatDateTime(s.last_seen_at)}
                  </div>
                </div>
                {s.revoked_at ? (
                  <StatusPill status="REVOKED" tone="orange" />
                ) : (
                  <KshanButton
                    size="sm"
                    variant="secondary"
                    onClick={async () => {
                      await authApi.revokeSession(s.id);
                      await qc.invalidateQueries({ queryKey: ['auth-sessions'] });
                    }}
                  >
                    <Trash2 className="w-3.5 h-3.5" /> Revoke
                  </KshanButton>
                )}
              </div>
            ))}
          </div>
        </ArchitecturalPanel>

        <ArchitecturalPanel eyebrow="Integrations" title="Shop Metadata & Geniffy Status">
          <div className="space-y-2 text-xs font-mono-num">
            <div className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/12">
              Shop ID: {activeShop?.id} · Currency: {activeShop?.currency}
            </div>
            <pre className="p-3 bg-[#20211F] text-[#F3F0E8] overflow-x-auto">
              {JSON.stringify(geniffyQuery.data || { status: 'loading' }, null, 2)}
            </pre>
          </div>
        </ArchitecturalPanel>
      </div>
    </div>
  );
};
