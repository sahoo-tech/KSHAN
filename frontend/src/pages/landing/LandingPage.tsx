import React, { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowRight,
  Building2,
  Compass,
  Layers,
  MapPin,
  PackageCheck,
  ShieldCheck,
  Truck,
  X,
} from 'lucide-react';
import {
  CAMERA_KEYFRAMES,
  DISTRICT_BUILDINGS,
  type DistrictBuilding,
} from '@/scenes/district/districtLayout';
import { useAuthStore } from '@/stores/authStore';
import { KshanButton } from '@/components/ui/Primitives';

gsap.registerPlugin(ScrollTrigger);

const DistrictCanvas = lazy(() =>
  import('@/scenes/district/DistrictCanvas').then((m) => ({ default: m.DistrictCanvas }))
);

type StageKey = 'all' | 'ecosystem' | 'retail' | 'transaction' | 'logistics';

const TX_LIFECYCLE = [
  { step: '01', title: 'Product Selection', detail: 'Barcode, QR, spoken Hinglish, or camera-assisted resolution' },
  { step: '02', title: 'Shared Basket', detail: 'Versioned multi-device cart synced via WebSocket seq_num' },
  { step: '03', title: 'Verification', detail: 'Shopkeeper approval & two-party SHA-256 attestation' },
  { step: '04', title: 'Payment', detail: 'Authoritative split UPI, cash, or store credit webhook' },
  { step: '05', title: 'Confirmation', detail: 'Atomic ledger commit & immutable stock deduction' },
];

const LOGISTICS_CHAIN = [
  'Supplier Dispatch',
  'Warehouse Receiving',
  'Inventory Updates',
  'Customer Order',
  'Delivery Assignment',
  'OTP Handover',
];

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const storyContainerRef = useRef<HTMLDivElement>(null);

  const [scrollProgress, setScrollProgress] = useState(0);
  const [highlightStage, setHighlightStage] = useState<StageKey>('all');
  const [selectedBuilding, setSelectedBuilding] = useState<DistrictBuilding | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  useEffect(() => {
    const ctx = gsap.context(() => {
      if (!storyContainerRef.current) return;

      ScrollTrigger.create({
        trigger: storyContainerRef.current,
        start: 'top top',
        end: 'bottom bottom',
        scrub: 0.65,
        onUpdate: (self) => {
          const p = self.progress;
          setScrollProgress(p);
          if (p < 0.18) setHighlightStage('all');
          else if (p < 0.38) setHighlightStage('ecosystem');
          else if (p < 0.58) setHighlightStage('retail');
          else if (p < 0.78) setHighlightStage('transaction');
          else setHighlightStage('logistics');
        },
      });
    }, storyContainerRef);

    return () => ctx.revert();
  }, []);

  const enterDestination = (route: string) => {
    if (user) {
      navigate(route);
    } else {
      navigate(`/auth/login?next=${encodeURIComponent(route)}`);
    }
  };

  const activeFrame =
    CAMERA_KEYFRAMES.reduce((prev, curr) =>
      Math.abs(curr.progress - scrollProgress) < Math.abs(prev.progress - scrollProgress) ? curr : prev
    ) || CAMERA_KEYFRAMES[0];

  const hoveredBuilding = hoveredId
    ? DISTRICT_BUILDINGS.find((b) => b.id === hoveredId) || null
    : null;
  const inspectedBuilding = selectedBuilding || hoveredBuilding;

  return (
    <div className="min-h-screen bg-[#F3F0E8] text-[#20211F]">
      {/* Minimal Architectural Header */}
      <header className="fixed top-0 inset-x-0 z-40 bg-[#F3F0E8]/88 backdrop-blur-sm border-b border-[#20211F]/12">
        <div className="max-w-[1440px] mx-auto px-5 sm:px-8 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-3 group">
            <img src="/icons/kshan-mark.svg" alt="KSHAN" className="w-8 h-8" />
            <span className="font-display text-xl tracking-[0.14em] font-semibold">KSHAN</span>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-xs uppercase tracking-[0.14em] text-[#30312E]">
            <a href="#ecosystem" className="hover:text-[#C56C45] transition-colors">
              Ecosystem
            </a>
            <a href="#retail" className="hover:text-[#C56C45] transition-colors">
              Retail
            </a>
            <a href="#transactions" className="hover:text-[#C56C45] transition-colors">
              Transactions
            </a>
            <a href="#logistics" className="hover:text-[#C56C45] transition-colors">
              Logistics
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            {user ? (
              <KshanButton
                variant="primary"
                size="sm"
                onClick={() =>
                  navigate(
                    user.global_role === 'SHOP_OWNER' || user.global_role === 'SHOP_STAFF'
                      ? '/shop'
                      : user.global_role === 'SUPPLIER'
                      ? '/supplier'
                      : user.global_role === 'DELIVERY_AGENT'
                      ? '/delivery'
                      : '/customer'
                  )
                }
              >
                Open Workspace <ArrowRight className="w-3.5 h-3.5" />
              </KshanButton>
            ) : (
              <>
                <Link
                  to="/auth/login"
                  className="px-3.5 py-2 text-xs uppercase tracking-[0.12em] font-medium text-[#20211F] hover:text-[#C56C45]"
                >
                  Sign In
                </Link>
                <KshanButton variant="accent" size="sm" onClick={() => navigate('/auth/register')}>
                  Enter KSHAN
                </KshanButton>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Main Scroll-Choreographed 3D Exhibition + Editorial Narrative */}
      <div ref={storyContainerRef} className="relative pt-16">
        {/* Sticky Full-Viewport 3D Architectural Maquette */}
        <div className="sticky top-16 h-[calc(100vh-4rem)] w-full overflow-hidden border-b border-[#20211F]/12">
          <Suspense
            fallback={
              <div className="w-full h-full maquette-grid flex flex-col items-center justify-center p-6 text-center">
                <p className="font-mono-num text-xs uppercase tracking-[0.2em] text-[#526B91]">
                  Preparing Architectural Maquette…
                </p>
                <p className="font-display text-3xl mt-2">KSHAN Commercial District</p>
              </div>
            }
          >
            <DistrictCanvas
              scrollProgress={scrollProgress}
              selectedBuilding={selectedBuilding}
              hoveredId={hoveredId}
              onHover={setHoveredId}
              onSelect={(b) => setSelectedBuilding((prev) => (prev?.id === b.id ? null : b))}
              highlightStage={highlightStage}
            />
          </Suspense>

          {/* Subtle Exhibition Camera Plate Indicator (top-left) */}
          <div className="pointer-events-none absolute top-4 left-4 sm:top-6 sm:left-8 z-10 flex items-center gap-3">
            <span className="px-2.5 py-1 bg-[#FAF8F3]/92 border border-[#20211F]/15 font-mono-num text-[11px] uppercase tracking-widest text-[#30312E]">
              {selectedBuilding ? `Focus · ${selectedBuilding.name}` : `Plate · ${activeFrame.label}`}
            </span>
          </div>

          {/* Interactive Building Selector Bar (bottom-left, touch-friendly for mobile) */}
          <div className="absolute bottom-3 left-3 right-28 z-20 flex items-center gap-1.5 overflow-x-auto pb-1">
            {DISTRICT_BUILDINGS.map((b) => {
              const active = selectedBuilding?.id === b.id;
              return (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => setSelectedBuilding((prev) => (prev?.id === b.id ? null : b))}
                  className={`shrink-0 px-2.5 py-1.5 text-[11px] font-medium border transition-colors cursor-pointer ${
                    active
                      ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                      : 'bg-[#FAF8F3]/92 text-[#20211F] border-[#20211F]/18 hover:border-[#C56C45]'
                  }`}
                >
                  {b.name}
                </button>
              );
            })}
          </div>

          {/* Contextual Architectural Dossier Drawer when hovering or selecting a building */}
          <AnimatePresence>
            {inspectedBuilding && (
              <motion.aside
                key={inspectedBuilding.id}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 8 }}
                transition={{ duration: 0.16 }}
                className="absolute bottom-14 right-4 sm:top-6 sm:bottom-auto sm:right-8 z-40 w-[calc(100%-2rem)] sm:w-84 bg-[#FAF8F3] border border-[#20211F]/22 p-4 sm:p-5 shadow-[10px_10px_0px_rgba(32,33,31,0.08)]"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span
                      className="inline-block w-6 h-1 mb-2"
                      style={{ backgroundColor: inspectedBuilding.accentColor }}
                    />
                    <p className="font-mono-num text-[11px] uppercase tracking-[0.16em] text-[#526B91]">
                      {inspectedBuilding.functionLabel}
                    </p>
                    <h3 className="font-display text-2xl text-[#20211F] mt-0.5">
                      {inspectedBuilding.name}
                    </h3>
                  </div>
                  {selectedBuilding && (
                    <button
                      type="button"
                      aria-label="Close building details"
                      onClick={() => setSelectedBuilding(null)}
                      className="p-1 text-[#30312E] hover:text-[#20211F] cursor-pointer"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  )}
                </div>
                <p className="text-xs sm:text-sm text-[#30312E] leading-relaxed mt-2.5">
                  {inspectedBuilding.description}
                </p>
                <div className="mt-4 pt-3 border-t border-[#20211F]/12 flex items-center justify-between gap-3">
                  <span className="font-mono-num text-[11px] uppercase tracking-wider text-[#30312E]/75">
                    {inspectedBuilding.roleLabel}
                  </span>
                  <KshanButton
                    size="sm"
                    variant="primary"
                    onClick={() => enterDestination(inspectedBuilding.route)}
                  >
                    Open <ArrowRight className="w-3.5 h-3.5" />
                  </KshanButton>
                </div>
              </motion.aside>
            )}
          </AnimatePresence>
        </div>

        {/* Editorial Storytelling Sections Overlaid with Controlled Negative Space */}
        <div className="relative z-20 pointer-events-none md:-mt-[calc(100vh-4rem)]">
          {/* SECTION A — HERO */}
          <section className="md:min-h-[92vh] max-w-[1440px] mx-auto px-4 sm:px-8 pt-6 md:pt-14 pb-10 md:pb-24 flex flex-col justify-between">
            <div className="pointer-events-auto max-w-md bg-[#F3F0E8]/94 backdrop-blur-[2px] border border-[#20211F]/16 p-5 sm:p-7 shadow-[8px_8px_0px_rgba(32,33,31,0.05)]">
              <p className="font-mono-num text-[11px] uppercase tracking-[0.22em] text-[#C56C45] mb-2.5">
                Operating System · Neighbourhood Commerce
              </p>
              <h1 className="font-display text-4xl sm:text-6xl leading-[0.96] text-[#20211F]">
                Commerce,
                <br />
                connected.
              </h1>
              <p className="mt-3.5 text-sm sm:text-base text-[#30312E] leading-relaxed">
                One connected operating system for neighbourhood retail — uniting storefronts,
                customers, wholesale suppliers, and last-mile delivery on a single transactional ledger.
              </p>
              <div className="mt-5 flex flex-wrap items-center gap-2.5">
                <KshanButton
                  size="md"
                  variant="primary"
                  onClick={() => navigate(user ? '/shop' : '/auth/login')}
                >
                  Enter Operating System <ArrowRight className="w-4 h-4" />
                </KshanButton>
                <KshanButton
                  size="md"
                  variant="secondary"
                  onClick={() => navigate('/auth/register')}
                >
                  Create Account
                </KshanButton>
              </div>
              <p className="mt-3 text-xs text-[#30312E]/70">
                Tap any building in the miniature district to inspect its operational role.
              </p>
            </div>
          </section>

          {/* SECTION B — THE ECOSYSTEM */}
          <section
            id="ecosystem"
            className="min-h-[85vh] max-w-[1440px] mx-auto px-5 sm:px-10 py-20 flex items-center justify-end"
          >
            <div className="pointer-events-auto max-w-lg bg-[#FAF8F3]/94 border border-[#20211F]/18 p-7 sm:p-9 shadow-[12px_12px_0px_rgba(32,33,31,0.06)]">
              <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
                01 · The Ecosystem
              </p>
              <h2 className="font-display text-3xl sm:text-4xl mt-2 text-[#20211F]">
                Four participants. One authoritative state.
              </h2>
              <p className="mt-3 text-sm sm:text-base text-[#30312E] leading-relaxed">
                Every kirana, boutique, supplier depot, and rider shares real-time visibility
                without surrendering tenant boundaries or financial truth.
              </p>
              <div className="mt-6 grid grid-cols-2 gap-3">
                {[
                  { label: 'Customer', desc: 'Discover shops, shared basket, live tracking', route: '/customer', icon: Compass },
                  { label: 'Shopkeeper', desc: 'Catalog, stock ledger, split-pay POS', route: '/shop', icon: Building2 },
                  { label: 'Supplier', desc: 'Purchase orders, dispatches, OCR invoices', route: '/supplier', icon: Layers },
                  { label: 'Delivery', desc: '2-opt routing, active GPS, OTP handover', route: '/delivery', icon: Truck },
                ].map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.label}
                      type="button"
                      onClick={() => enterDestination(item.route)}
                      className="text-left p-3.5 bg-[#F3F0E8] border border-[#20211F]/14 hover:border-[#C56C45] transition-colors cursor-pointer"
                    >
                      <Icon className="w-4 h-4 text-[#C56C45] mb-1.5" />
                      <div className="text-sm font-semibold text-[#20211F]">{item.label}</div>
                      <div className="text-xs text-[#30312E]/75 mt-0.5">{item.desc}</div>
                    </button>
                  );
                })}
              </div>
            </div>
          </section>

          {/* SECTION C — INTELLIGENT RETAIL */}
          <section
            id="retail"
            className="min-h-[85vh] max-w-[1440px] mx-auto px-5 sm:px-10 py-20 flex items-center"
          >
            <div className="pointer-events-auto max-w-lg bg-[#FAF8F3]/94 border border-[#20211F]/18 p-7 sm:p-9 shadow-[12px_12px_0px_rgba(32,33,31,0.06)]">
              <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
                02 · Intelligent Retail
              </p>
              <h2 className="font-display text-3xl sm:text-4xl mt-2 text-[#20211F]">
                Unbarcoded goods, loose weights, exact ledgers.
              </h2>
              <p className="mt-3 text-sm sm:text-base text-[#30312E] leading-relaxed">
                Built for real neighbourhood retail: resolve spoken Hinglish requests, barcodes, or
                camera snapshots with explicit confidence gating before touching stock.
              </p>
              <dl className="mt-6 space-y-3 border-t border-[#20211F]/12 pt-4 text-sm">
                <div className="flex justify-between gap-4">
                  <dt className="font-semibold text-[#20211F]">Inventory Formula</dt>
                  <dd className="font-mono-num text-xs text-[#526B91]">AVAILABLE = ON_HAND − RESERVED</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="font-semibold text-[#20211F]">Resolution Engine</dt>
                  <dd className="text-xs text-[#30312E]">Aliases, SKU/QR & OpenCV signatures</dd>
                </div>
                <div className="flex justify-between gap-4">
                  <dt className="font-semibold text-[#20211F]">Persistent Memory</dt>
                  <dd className="text-xs text-[#30312E]">Geniffy cross-session workflow continuity</dd>
                </div>
              </dl>
            </div>
          </section>

          {/* SECTION D — TRANSACTION EXPERIENCE */}
          <section
            id="transactions"
            className="min-h-[85vh] max-w-[1440px] mx-auto px-5 sm:px-10 py-20 flex items-center justify-end"
          >
            <div className="pointer-events-auto max-w-xl bg-[#20211F] text-[#F3F0E8] p-7 sm:p-9 border border-[#30312E]">
              <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
                03 · Transaction Integrity
              </p>
              <h2 className="font-display text-3xl sm:text-4xl mt-2">
                Two-party attestation before stock commits.
              </h2>
              <p className="mt-3 text-sm text-[#B9B5AB] leading-relaxed">
                Customers and shopkeepers collaborate on the same versioned basket. Optimistic
                concurrency prevents silent overwrites; payment confirmation comes strictly from
                authoritative backend webhooks.
              </p>
              <ol className="mt-6 space-y-2.5">
                {TX_LIFECYCLE.map((stage) => (
                  <li
                    key={stage.step}
                    className="flex items-start gap-3.5 border-t border-[#F3F0E8]/12 pt-2.5"
                  >
                    <span className="font-mono-num text-xs text-[#C56C45] pt-0.5">{stage.step}</span>
                    <div>
                      <div className="text-sm font-semibold">{stage.title}</div>
                      <div className="text-xs text-[#B9B5AB]">{stage.detail}</div>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          </section>

          {/* SECTION E — CONNECTED LOGISTICS */}
          <section
            id="logistics"
            className="min-h-[85vh] max-w-[1440px] mx-auto px-5 sm:px-10 py-20 flex items-center"
          >
            <div className="pointer-events-auto max-w-lg bg-[#FAF8F3]/94 border border-[#20211F]/18 p-7 sm:p-9 shadow-[12px_12px_0px_rgba(32,33,31,0.06)]">
              <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
                04 · Connected Logistics
              </p>
              <h2 className="font-display text-3xl sm:text-4xl mt-2 text-[#20211F]">
                From supplier dock to customer doorstep.
              </h2>
              <p className="mt-3 text-sm sm:text-base text-[#30312E] leading-relaxed">
                Only approved received quantities enter sellable inventory. Outbound riders receive
                2-opt multi-stop routes and confirm final handover via customer OTP.
              </p>
              <div className="mt-6 flex flex-wrap gap-2">
                {LOGISTICS_CHAIN.map((node, i) => (
                  <span
                    key={node}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1.5 bg-[#F3F0E8] border border-[#20211F]/14 text-xs font-medium"
                  >
                    <span className="font-mono-num text-[10px] text-[#526B91]">0{i + 1}</span>
                    {node}
                  </span>
                ))}
              </div>
              <div className="mt-6 flex items-center gap-4 text-xs text-[#30312E]/80">
                <span className="inline-flex items-center gap-1.5">
                  <PackageCheck className="w-4 h-4 text-[#89947D]" /> Discrepancy-guarded GRN
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="w-4 h-4 text-[#C56C45]" /> Active-delivery GPS only
                </span>
              </div>
            </div>
          </section>
        </div>
      </div>

      {/* SECTION F — FINAL ENTRY */}
      <section className="relative z-30 bg-[#20211F] text-[#F3F0E8] border-t border-[#30312E]">
        <div className="max-w-[1440px] mx-auto px-5 sm:px-10 py-20 sm:py-28 grid grid-cols-1 lg:grid-cols-12 gap-10 items-end">
          <div className="lg:col-span-8">
            <p className="font-mono-num text-xs uppercase tracking-[0.22em] text-[#89947D] mb-4">
              KSHAN Retail Operating System
            </p>
            <h2 className="font-display text-4xl sm:text-6xl leading-[1.02]">
              Every transaction has a place in the ecosystem.
            </h2>
          </div>
          <div className="lg:col-span-4 flex flex-col sm:flex-row lg:flex-col gap-3">
            <KshanButton
              size="lg"
              variant="accent"
              className="w-full"
              onClick={() => navigate(user ? '/shop' : '/auth/login')}
            >
              <ShieldCheck className="w-4 h-4" />
              {user ? 'Open Your Workspace' : 'Sign In to KSHAN'}
            </KshanButton>
            <KshanButton
              size="lg"
              variant="secondary"
              className="w-full"
              onClick={() => navigate('/auth/register')}
            >
              Create New Account
            </KshanButton>
          </div>
        </div>
      </section>
    </div>
  );
};
