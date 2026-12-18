import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { MapPin, Route, Truck, UserPlus } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { logisticsApi, transactionsApi } from '@/services/api/endpoints';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatDateTime, formatINR, shortId } from '@/utils/format';
import type { DeliveryOrderRead, DeliveryStatus, DeliveryTrackingRead } from '@/types/api';

export const ShopLogisticsPage: React.FC = () => {
  const qc = useQueryClient();
  const { activeShopId } = useShopWorkspace();
  const [statusFilter, setStatusFilter] = useState<'' | DeliveryStatus>('');
  const [txId, setTxId] = useState('');
  const [address, setAddress] = useState('');
  const [deliveryLookup, setDeliveryLookup] = useState('');
  const [activeDelivery, setActiveDelivery] = useState<DeliveryOrderRead | null>(null);
  const [tracking, setTracking] = useState<DeliveryTrackingRead | null>(null);
  const [optimized, setOptimized] = useState<Array<{ stop_index: number; delivery_id: string; lat: number; lng: number }> | null>(null);

  const [riderPhone, setRiderPhone] = useState('');
  const [vehicleType, setVehicleType] = useState('TWO_WHEELER');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const deliveriesQuery = useQuery({
    queryKey: ['shop-deliveries', activeShopId, statusFilter],
    queryFn: () =>
      logisticsApi.listShopDeliveries(activeShopId!, {
        status: statusFilter || undefined,
        limit: 40,
      }),
    enabled: Boolean(activeShopId),
  });

  const agentsQuery = useQuery({
    queryKey: ['shop-delivery-agents', activeShopId],
    queryFn: () => logisticsApi.listShopAgents(activeShopId!),
    enabled: Boolean(activeShopId),
  });

  const committedTxsQuery = useQuery({
    queryKey: ['shop-transactions', activeShopId, 'committed-for-delivery'],
    queryFn: () => transactionsApi.listByShop(activeShopId!, { state: 'COMMITTED', limit: 30 }),
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) return <NoShopNotice />;

  const deliveries = deliveriesQuery.data?.items || [];
  const agents = agentsQuery.data || [];
  const committedTxs = committedTxsQuery.data?.items || [];

  const handleCreateDelivery = async (e: React.FormEvent) => {
    e.preventDefault();
    const chosenTxId = txId.trim() || committedTxs[0]?.id;
    if (!chosenTxId) {
      setErr('Select a committed transaction first.');
      return;
    }
    setErr(null);
    try {
      const d = await logisticsApi.createDelivery({
        transaction_id: chosenTxId,
        delivery_address: address.trim(),
        destination_lat: 12.978,
        destination_lng: 77.64,
      });
      setActiveDelivery(d);
      await qc.invalidateQueries({ queryKey: ['shop-deliveries'] });
      setMsg(`Delivery ${shortId(d.id)} created. Handover OTP preview: ${d.dev_otp_preview || 'Sent to customer'}`);
    } catch (e: any) {
      setErr(e?.message || 'Unable to create delivery order.');
    }
  };

  const handleSelectDelivery = async (d: DeliveryOrderRead) => {
    setActiveDelivery(d);
    setDeliveryLookup(d.id);
    try {
      setTracking(await logisticsApi.track(d.id));
    } catch {
      setTracking(null);
    }
  };

  const handleTrack = async (id: string) => {
    setErr(null);
    try {
      const tr = await logisticsApi.track(id.trim());
      setTracking(tr);
      const match = deliveries.find((d) => d.id === id.trim());
      if (match) setActiveDelivery(match);
    } catch (e: any) {
      setErr(e?.message || 'Unable to load tracking.');
    }
  };

  const handleRegisterAgent = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      const ag = await logisticsApi.registerAgent({
        shop_id: activeShopId,
        user_phone: riderPhone.trim(),
        vehicle_type: vehicleType,
        current_lat: 12.972,
        current_lng: 77.595,
      });
      await qc.invalidateQueries({ queryKey: ['shop-delivery-agents'] });
      setMsg(`Delivery partner registered (${ag.vehicle_type}).`);
      setRiderPhone('');
    } catch (e: any) {
      setErr(e?.message || 'Unable to register delivery agent.');
    }
  };

  const handleOptimize = async () => {
    if (deliveries.length === 0) return;
    setErr(null);
    try {
      const res = await logisticsApi.optimizeRoute(
        activeShopId,
        deliveries.map((d) => d.id)
      );
      setOptimized(res.ordered_stops);
      setMsg(`Optimized ${res.ordered_stops.length} stops using ${res.algorithm}.`);
    } catch (e: any) {
      setErr(e?.message || 'Route optimization failed.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#20211F]/14 pb-4">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
            Outbound Fulfillment & Dispatch
          </p>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">Logistics & Deliveries</h1>
        </div>
        <KshanButton variant="secondary" onClick={handleOptimize} disabled={deliveries.length === 0}>
          <Route className="w-4 h-4" /> Optimize 2-Opt Route
        </KshanButton>
      </div>

      {msg && <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs">{msg}</div>}
      {err && <div className="p-3 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E]">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 space-y-6">
          <ArchitecturalPanel eyebrow="New Dispatch" title="Create Delivery Order">
            <form onSubmit={handleCreateDelivery} className="space-y-3">
              {committedTxs.length > 0 && (
                <FieldLabel label="Committed Order">
                  <select
                    value={txId}
                    onChange={(e) => {
                      const val = e.target.value;
                      setTxId(val);
                      const chosen = committedTxs.find((t) => t.id === val);
                      if (chosen?.delivery_address && !address) {
                        setAddress(chosen.delivery_address);
                      }
                    }}
                    className={inputClass}
                  >
                    <option value="">Select committed transaction…</option>
                    {committedTxs.map((t) => (
                      <option key={t.id} value={t.id}>
                        #{shortId(t.id)} · {t.fulfillment_type} · {formatINR(t.total_amount, t.currency)}
                      </option>
                    ))}
                  </select>
                </FieldLabel>
              )}
              <FieldLabel label="Transaction UUID" hint="Or paste ID">
                <input
                  value={txId}
                  onChange={(e) => setTxId(e.target.value)}
                  placeholder="Transaction ID"
                  className={`${inputClass} font-mono-num text-xs`}
                />
              </FieldLabel>
              <FieldLabel label="Customer Address">
                <input
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="42 Indiranagar, Bengaluru"
                  className={inputClass}
                  required
                />
              </FieldLabel>
              <KshanButton type="submit" variant="accent" className="w-full">
                <Truck className="w-4 h-4" /> Create Delivery Order
              </KshanButton>
            </form>
          </ArchitecturalPanel>

          <ArchitecturalPanel eyebrow={`Fleet (${agents.length})`} title="Delivery Partners">
            <form onSubmit={handleRegisterAgent} className="space-y-3 mb-4">
              <FieldLabel label="Rider Phone">
                <input value={riderPhone} onChange={(e) => setRiderPhone(e.target.value)} placeholder="+919900000003" className={inputClass} required />
              </FieldLabel>
              <FieldLabel label="Vehicle Type">
                <select value={vehicleType} onChange={(e) => setVehicleType(e.target.value)} className={inputClass}>
                  <option value="TWO_WHEELER">Two-Wheeler</option>
                  <option value="VAN">Delivery Van</option>
                  <option value="CYCLE">Cycle / Foot</option>
                </select>
              </FieldLabel>
              <KshanButton type="submit" variant="secondary" className="w-full">
                <UserPlus className="w-4 h-4" /> Register Rider
              </KshanButton>
            </form>

            {agents.length > 0 && (
              <div className="space-y-1.5 pt-3 border-t border-[#20211F]/12">
                {agents.map((ag) => (
                  <div key={ag.id} className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/12 flex justify-between text-xs">
                    <span className="font-mono-num">
                      {ag.vehicle_type} · Load {ag.active_load}/{ag.max_concurrent_orders}
                    </span>
                    <StatusPill status={ag.is_available ? 'AVAILABLE' : 'BUSY'} tone={ag.is_available ? 'sage' : 'orange'} />
                  </div>
                ))}
              </div>
            )}
          </ArchitecturalPanel>
        </div>

        <div className="lg:col-span-7 space-y-6">
          <ArchitecturalPanel
            eyebrow={`Outbound Queue (${deliveriesQuery.data?.total ?? 0})`}
            title="Manage & Track Deliveries"
            action={
              <select
                aria-label="Filter deliveries"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as '' | DeliveryStatus)}
                className={`${inputClass} w-auto text-xs`}
              >
                <option value="">All Statuses</option>
                <option value="CREATED">Created</option>
                <option value="PICKING">Picking</option>
                <option value="PACKED">Packed</option>
                <option value="ASSIGNED">Assigned</option>
                <option value="IN_TRANSIT">In Transit</option>
                <option value="DELIVERED">Delivered</option>
                <option value="FAILED">Failed</option>
              </select>
            }
          >
            <div className="flex gap-2 mb-4">
              <input
                value={deliveryLookup}
                onChange={(e) => setDeliveryLookup(e.target.value)}
                placeholder="Track Delivery UUID"
                className={`${inputClass} font-mono-num text-xs`}
              />
              <KshanButton variant="primary" size="sm" onClick={() => handleTrack(deliveryLookup)}>
                Track
              </KshanButton>
            </div>

            {activeDelivery && (
              <div className="p-4 mb-4 bg-[#F3F0E8] border border-[#20211F]/16 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm">
                    Delivery #{shortId(activeDelivery.id)} · {activeDelivery.delivery_address}
                  </span>
                  <StatusPill status={activeDelivery.status} />
                </div>
                <div className="flex flex-wrap gap-2">
                  <KshanButton
                    size="sm"
                    variant="secondary"
                    onClick={async () => {
                      const updated = await logisticsApi.markPicking(activeDelivery.id);
                      setActiveDelivery(updated);
                      await qc.invalidateQueries({ queryKey: ['shop-deliveries'] });
                    }}
                  >
                    1. Picking
                  </KshanButton>
                  <KshanButton
                    size="sm"
                    variant="secondary"
                    onClick={async () => {
                      const updated = await logisticsApi.markPacked(activeDelivery.id, true);
                      setActiveDelivery(updated);
                      await qc.invalidateQueries({ queryKey: ['shop-deliveries'] });
                    }}
                  >
                    2. Packed
                  </KshanButton>
                  <KshanButton
                    size="sm"
                    variant="accent"
                    onClick={async () => {
                      const updated = await logisticsApi.assign(activeDelivery.id);
                      setActiveDelivery(updated);
                      await qc.invalidateQueries({ queryKey: ['shop-deliveries'] });
                    }}
                  >
                    3. Auto-Assign Rider
                  </KshanButton>
                </div>
              </div>
            )}

            {tracking && (
              <div className="p-4 mb-4 bg-[#20211F] text-[#F3F0E8] space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono-num">Delivery {shortId(tracking.delivery_id)}</span>
                  <StatusPill status={tracking.status} />
                </div>
                <div>ETA: {tracking.estimated_arrival_at ? formatDateTime(tracking.estimated_arrival_at) : 'Pending dispatch'}</div>
                <div>OTP Verified: {tracking.otp_verified ? 'Yes' : 'Pending customer handover'}</div>
                {tracking.latest_location && (
                  <div className="inline-flex items-center gap-1.5 text-[#89947D] font-mono-num">
                    <MapPin className="w-3.5 h-3.5" />
                    {tracking.latest_location.latitude.toFixed(4)}, {tracking.latest_location.longitude.toFixed(4)}
                  </div>
                )}
              </div>
            )}

            <div className="space-y-2 max-h-80 overflow-y-auto">
              {deliveries.length === 0 ? (
                <p className="text-xs text-[#30312E]/70">No deliveries queued for this filter.</p>
              ) : (
                deliveries.map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => handleSelectDelivery(d)}
                    className={`w-full text-left p-3 border flex items-center justify-between text-xs cursor-pointer ${
                      activeDelivery?.id === d.id
                        ? 'bg-[#EAE5D9] border-[#20211F]'
                        : 'bg-[#F3F0E8] border-[#20211F]/12 hover:border-[#526B91]'
                    }`}
                  >
                    <span>
                      {d.delivery_address} · #{shortId(d.id)}
                    </span>
                    <StatusPill status={d.status} />
                  </button>
                ))
              )}
            </div>

            {optimized && (
              <div className="mt-4 pt-3 border-t border-[#20211F]/12 space-y-1.5">
                <p className="text-xs font-semibold uppercase tracking-wider">Optimized Stop Sequence</p>
                {optimized.map((st) => (
                  <div key={st.delivery_id} className="text-xs font-mono-num p-2 bg-[#F3F0E8] border border-[#20211F]/10">
                    Stop #{st.stop_index}: {shortId(st.delivery_id)} ({st.lat.toFixed(4)}, {st.lng.toFixed(4)})
                  </div>
                ))}
              </div>
            )}
          </ArchitecturalPanel>
        </div>
      </div>
    </div>
  );
};
