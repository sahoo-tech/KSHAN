import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  MapPin,
  Navigation,
  Package,
  Route,
  ThumbsDown,
  ThumbsUp,
  Truck,
} from 'lucide-react';
import { logisticsApi } from '@/services/api/endpoints';
import { useAuthStore } from '@/stores/authStore';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { ArchitecturalPanel, FieldLabel, KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import { formatDateTime, shortId } from '@/utils/format';

export const DeliveryDashboardPage: React.FC = () => {
  const [deliveryIdInput, setDeliveryIdInput] = useState('');

  const assignmentsQuery = useQuery({
    queryKey: ['delivery-assignments', 'active'],
    queryFn: () => logisticsApi.listMyAssignments({ scope: 'active', limit: 30 }),
  });

  const tasks = assignmentsQuery.data?.items || [];

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
          Field Logistics Terminal
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Assigned Deliveries</h1>
      </div>

      <ArchitecturalPanel
        eyebrow={`Active Queue (${assignmentsQuery.data?.total ?? 0})`}
        title="Deliveries Assigned to You"
      >
        {assignmentsQuery.isLoading ? (
          <p className="text-xs text-[#30312E]/65">Loading delivery assignments…</p>
        ) : tasks.length === 0 ? (
          <p className="text-sm text-[#30312E]/70">
            No active deliveries are assigned to your rider profile right now.
          </p>
        ) : (
          <div className="space-y-2.5">
            {tasks.map((t) => (
              <Link
                key={t.id}
                to={`/delivery/tasks/${t.id}`}
                className="p-4 bg-[#F3F0E8] border border-[#20211F]/14 hover:border-[#C56C45] flex flex-wrap items-center justify-between gap-3"
              >
                <div>
                  <div className="text-sm font-semibold inline-flex items-center gap-2">
                    <Truck className="w-4 h-4 text-[#C56C45]" /> {t.delivery_address}
                  </div>
                  <div className="font-mono-num text-[11px] text-[#30312E]/70 mt-0.5">
                    Delivery #{shortId(t.id)} · {t.picking_list_json.length} item(s) ·{' '}
                    {t.estimated_arrival_at ? `ETA ${formatDateTime(t.estimated_arrival_at)}` : 'Ready for pickup'}
                  </div>
                </div>
                <StatusPill status={t.status} />
              </Link>
            ))}
          </div>
        )}
      </ArchitecturalPanel>

      <details className="bg-[#FAF8F3] border border-[#20211F]/12 p-4">
        <summary className="text-xs font-mono-num uppercase tracking-wider text-[#30312E]/70 cursor-pointer">
          Direct Lookup by Delivery UUID
        </summary>
        <div className="flex flex-col sm:flex-row gap-2 mt-3">
          <input
            value={deliveryIdInput}
            onChange={(e) => setDeliveryIdInput(e.target.value)}
            placeholder="Paste Delivery Order UUID"
            className={`${inputClass} font-mono-num text-xs`}
          />
          {deliveryIdInput.trim() && (
            <Link to={`/delivery/tasks/${deliveryIdInput.trim()}`}>
              <KshanButton variant="primary">Open Task</KshanButton>
            </Link>
          )}
        </div>
      </details>
    </div>
  );
};

export const DeliveryTaskDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const deviceId = useAuthStore((s) => s.deviceId);

  const [lat, setLat] = useState('12.9750');
  const [lng, setLng] = useState('77.6100');
  const [otpCode, setOtpCode] = useState('');
  const [exceptionReason, setExceptionReason] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const trackingQuery = useQuery({
    queryKey: ['delivery-track', id],
    queryFn: () => logisticsApi.track(id!),
    enabled: Boolean(id),
  });

  const assignmentsQuery = useQuery({
    queryKey: ['delivery-assignments', 'all'],
    queryFn: () => logisticsApi.listMyAssignments({ scope: 'all', limit: 50 }),
    enabled: Boolean(id),
  });

  if (!id) return null;

  const tracking = trackingQuery.data || null;
  const orderDetails = (assignmentsQuery.data?.items || []).find((d) => d.id === id) || null;

  const refresh = async () => {
    await Promise.all([
      qc.invalidateQueries({ queryKey: ['delivery-track', id] }),
      qc.invalidateQueries({ queryKey: ['delivery-assignments'] }),
    ]);
  };

  const runAction = async (fn: () => Promise<void>) => {
    setErr(null);
    setMsg(null);
    setBusy(true);
    try {
      await fn();
      await refresh();
    } catch (e: any) {
      setErr(e?.message || 'Action failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleUseDeviceGps = () => {
    if (!navigator.geolocation) {
      setErr('Browser geolocation unavailable; enter coordinates manually.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(pos.coords.latitude.toFixed(6));
        setLng(pos.coords.longitude.toFixed(6));
        setMsg('Device GPS acquired with user consent.');
      },
      (geoErr) => setErr(`Location permission error: ${geoErr.message}`)
    );
  };

  return (
    <div className="space-y-6">
      <Link to="/delivery" className="text-xs font-mono-num uppercase tracking-wider text-[#526B91]">
        ← Delivery Queue
      </Link>

      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#20211F]/14 pb-4">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
            Delivery Task {shortId(id)}
          </p>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">
            {orderDetails?.delivery_address || 'Handover & Active Telemetry'}
          </h1>
        </div>
        {tracking && <StatusPill status={tracking.status} />}
      </div>

      {msg && <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs">{msg}</div>}
      {err && <div role="alert" className="p-3 bg-[#C56C45]/16 border border-[#C56C45]/45 text-xs text-[#8B3E1E]">{err}</div>}

      {orderDetails && orderDetails.picking_list_json.length > 0 && (
        <ArchitecturalPanel eyebrow="Pickup Checklist" title="Items in Parcel">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {orderDetails.picking_list_json.map((it, idx) => (
              <div key={idx} className="p-2.5 bg-[#F3F0E8] border border-[#20211F]/12 flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 font-medium">
                  <Package className="w-3.5 h-3.5 text-[#526B91]" /> {it.name}
                </span>
                <span className="font-mono-num">
                  {it.quantity} {it.unit}
                </span>
              </div>
            ))}
          </div>
        </ArchitecturalPanel>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ArchitecturalPanel className="lg:col-span-6" eyebrow="Step 1 · Assignment & GPS" title="Accept & Share Active Location">
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <KshanButton
                variant="primary"
                disabled={busy}
                onClick={() =>
                  runAction(async () => {
                    await logisticsApi.accept(id);
                    setMsg('Delivery accepted.');
                  })
                }
              >
                <ThumbsUp className="w-4 h-4" /> Accept Delivery
              </KshanButton>
              <KshanButton
                variant="secondary"
                disabled={busy}
                onClick={() =>
                  runAction(async () => {
                    await logisticsApi.reject(id, 'Agent unavailable');
                    setMsg('Delivery rejected.');
                  })
                }
              >
                <ThumbsDown className="w-4 h-4" /> Reject
              </KshanButton>
            </div>

            <div className="pt-3 border-t border-[#20211F]/12 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider">Active-Delivery GPS Update</span>
                <button type="button" onClick={handleUseDeviceGps} className="text-xs text-[#526B91] underline cursor-pointer">
                  Read Device GPS
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <FieldLabel label="Latitude">
                  <input value={lat} onChange={(e) => setLat(e.target.value)} className={`${inputClass} font-mono-num`} />
                </FieldLabel>
                <FieldLabel label="Longitude">
                  <input value={lng} onChange={(e) => setLng(e.target.value)} className={`${inputClass} font-mono-num`} />
                </FieldLabel>
              </div>
              <KshanButton
                variant="secondary"
                className="w-full"
                disabled={busy}
                onClick={() =>
                  runAction(async () => {
                    const res = await logisticsApi.updateLocation(id, {
                      device_id: deviceId,
                      latitude: Number(lat),
                      longitude: Number(lng),
                    });
                    setMsg(`Location updated · ETA ${String(res.eta_minutes ?? 'updated')} min.`);
                  })
                }
              >
                <Navigation className="w-4 h-4 text-[#526B91]" /> Push Live GPS & Refresh ETA
              </KshanButton>
            </div>

            {tracking && (
              <div className="p-3 bg-[#F3F0E8] border border-[#20211F]/12 text-xs space-y-1 font-mono-num">
                <div>ETA: {tracking.estimated_arrival_at ? formatDateTime(tracking.estimated_arrival_at) : '—'}</div>
                {tracking.latest_location && (
                  <div className="inline-flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5 text-[#526B91]" />
                    {tracking.latest_location.latitude.toFixed(4)}, {tracking.latest_location.longitude.toFixed(4)}
                  </div>
                )}
              </div>
            )}
          </div>
        </ArchitecturalPanel>

        <ArchitecturalPanel className="lg:col-span-6" eyebrow="Step 2 · Handover & Exceptions" title="OTP Confirmation & Proof">
          <div className="space-y-4">
            <label className="flex items-center justify-center gap-2 min-h-[44px] px-4 bg-[#F3F0E8] border border-dashed border-[#20211F]/30 cursor-pointer text-xs font-medium">
              <Camera className="w-4 h-4 text-[#526B91]" />
              Upload Delivery Proof Photo
              <input
                type="file"
                accept="image/*"
                capture="environment"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) {
                    runAction(async () => {
                      await logisticsApi.uploadProof(id, f);
                      setMsg('Delivery proof stored.');
                    });
                  }
                  e.target.value = '';
                }}
              />
            </label>

            <div className="pt-3 border-t border-[#20211F]/12 space-y-3">
              <FieldLabel label="Customer Handover OTP">
                <input
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="Enter 6-digit OTP from customer"
                  className={`${inputClass} font-mono-num tracking-[0.2em] text-center`}
                />
              </FieldLabel>
              <KshanButton
                variant="accent"
                size="lg"
                className="w-full"
                disabled={busy || !otpCode.trim()}
                onClick={() =>
                  runAction(async () => {
                    await logisticsApi.complete(id, otpCode.trim());
                    setMsg('Backend verified customer OTP and marked delivery DELIVERED.');
                  })
                }
              >
                <CheckCircle2 className="w-4 h-4" /> Confirm OTP Handover
              </KshanButton>
            </div>

            <div className="pt-3 border-t border-[#20211F]/12 space-y-2">
              <FieldLabel label="Report Failed Delivery / Exception">
                <input
                  value={exceptionReason}
                  onChange={(e) => setExceptionReason(e.target.value)}
                  placeholder="Customer unreachable / wrong address"
                  className={inputClass}
                />
              </FieldLabel>
              <KshanButton
                variant="danger"
                size="sm"
                disabled={busy || !exceptionReason.trim()}
                onClick={() =>
                  runAction(async () => {
                    await logisticsApi.reportException(id, exceptionReason.trim());
                    setMsg('Delivery exception reported.');
                  })
                }
              >
                <AlertTriangle className="w-4 h-4" /> Report Exception
              </KshanButton>
            </div>
          </div>
        </ArchitecturalPanel>
      </div>
    </div>
  );
};

export const DeliveryRoutesPage: React.FC = () => {
  const { activeShopId } = useShopWorkspace();
  const [stops, setStops] = useState<Array<{ stop_index: number; delivery_id: string; lat: number; lng: number }>>([]);
  const [err, setErr] = useState<string | null>(null);

  const assignmentsQuery = useQuery({
    queryKey: ['delivery-assignments', 'active'],
    queryFn: () => logisticsApi.listMyAssignments({ scope: 'active', limit: 30 }),
  });

  const tasks = assignmentsQuery.data?.items || [];

  const optimize = async () => {
    const shopId = activeShopId || tasks[0]?.shop_id;
    if (!shopId || tasks.length === 0) return;
    setErr(null);
    try {
      const res = await logisticsApi.optimizeRoute(
        shopId,
        tasks.map((t) => t.id)
      );
      setStops(res.ordered_stops);
    } catch (e: any) {
      setErr(e?.message || 'Route optimization requires shop dispatcher access.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#20211F]/14 pb-4">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">2-Opt Multi-Stop Sequence</p>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">Delivery Routes</h1>
        </div>
        <KshanButton variant="primary" onClick={optimize} disabled={tasks.length === 0}>
          <Route className="w-4 h-4" /> Compute Optimal Stops
        </KshanButton>
      </div>
      {err && <p className="text-xs text-[#8B3E1E]">{err}</p>}
      {tasks.length === 0 ? (
        <p className="text-sm text-[#30312E]/70">No active delivery stops assigned right now.</p>
      ) : (
        <div className="space-y-2">
          {(stops.length > 0
            ? stops
            : tasks.map((t, i) => ({
                stop_index: i + 1,
                delivery_id: t.id,
                lat: t.destination_lat ?? 12.97,
                lng: t.destination_lng ?? 77.6,
              }))
          ).map((s) => {
            const match = tasks.find((t) => t.id === s.delivery_id);
            return (
              <Link
                key={s.delivery_id}
                to={`/delivery/tasks/${s.delivery_id}`}
                className="block p-4 bg-[#FAF8F3] border border-[#20211F]/14 hover:border-[#C56C45] text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">
                    Stop #{s.stop_index} · {match?.delivery_address || shortId(s.delivery_id)}
                  </span>
                  <span className="font-mono-num text-[#30312E]/70">
                    ({s.lat.toFixed(4)}, {s.lng.toFixed(4)})
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
};

export const DeliveryHistoryPage: React.FC = () => {
  const historyQuery = useQuery({
    queryKey: ['delivery-assignments', 'history'],
    queryFn: () => logisticsApi.listMyAssignments({ scope: 'history', limit: 40 }),
  });

  const finished = historyQuery.data?.items || [];

  return (
    <div className="space-y-6">
      <div className="border-b border-[#20211F]/14 pb-4">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#89947D]">Completed Handovers</p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1">Delivery History</h1>
      </div>
      <div className="space-y-2">
        {historyQuery.isLoading ? (
          <p className="text-xs text-[#30312E]/65">Loading delivery history…</p>
        ) : finished.length === 0 ? (
          <p className="text-sm text-[#30312E]/70">No completed or failed deliveries found yet.</p>
        ) : (
          finished.map((f) => (
            <Link
              key={f.id}
              to={`/delivery/tasks/${f.id}`}
              className="p-3.5 bg-[#FAF8F3] border border-[#20211F]/14 flex items-center justify-between text-xs hover:border-[#20211F]"
            >
              <span>
                {f.delivery_address} · #{shortId(f.id)}
              </span>
              <StatusPill status={f.status} />
            </Link>
          ))
        )}
      </div>
    </div>
  );
};
