import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Boxes,
  Building2,
  Compass,
  CreditCard,
  FileText,
  Home,
  LogOut,
  Menu,
  Package,
  Plus,
  Receipt,
  RefreshCw,
  RotateCcw,
  Route,
  Settings,
  ShoppingBag,
  ShoppingCart,
  Store,
  Truck,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { authApi, shopsApi } from '@/services/api/endpoints';
import { useNetworkStatus } from '@/hooks/useNetworkStatus';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { kshanDb } from '@/services/storage/kshanDb';
import { KshanButton, StatusPill, inputClass } from '@/components/ui/Primitives';
import type { ShopCategory } from '@/types/api';

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  end?: boolean;
}

function getNavForSection(section: 'shop' | 'customer' | 'supplier' | 'delivery'): NavItem[] {
  switch (section) {
    case 'shop':
      return [
        { to: '/shop', label: 'Overview', icon: Home, end: true },
        { to: '/shop/transactions', label: 'POS & Baskets', icon: Receipt },
        { to: '/shop/catalog', label: 'Catalogue', icon: Package },
        { to: '/shop/inventory', label: 'Inventory', icon: Boxes },
        { to: '/shop/payments', label: 'Payments', icon: CreditCard },
        { to: '/shop/procurement', label: 'Procurement', icon: ShoppingBag },
        { to: '/shop/suppliers', label: 'Suppliers', icon: Building2 },
        { to: '/shop/logistics', label: 'Logistics', icon: Route },
        { to: '/shop/deliveries', label: 'Deliveries', icon: Truck },
        { to: '/shop/returns', label: 'Returns', icon: RotateCcw },
        { to: '/shop/analytics', label: 'Analytics', icon: BarChart3 },
        { to: '/shop/settings', label: 'Settings', icon: Settings },
      ];
    case 'customer':
      return [
        { to: '/customer', label: 'Home', icon: Home, end: true },
        { to: '/customer/discover', label: 'Shops', icon: Compass },
        { to: '/customer/cart', label: 'Cart', icon: ShoppingCart },
        { to: '/customer/orders', label: 'Orders', icon: Truck },
        { to: '/customer/returns', label: 'Returns', icon: RotateCcw },
      ];
    case 'supplier':
      return [
        { to: '/supplier', label: 'Overview', icon: Home, end: true },
        { to: '/supplier/orders', label: 'Purchase Orders', icon: ShoppingBag },
        { to: '/supplier/shipments', label: 'Shipments', icon: Truck },
        { to: '/supplier/invoices', label: 'Invoices', icon: FileText },
        { to: '/supplier/payments', label: 'Payments', icon: CreditCard },
      ];
    case 'delivery':
      return [
        { to: '/delivery', label: 'Console', icon: Home, end: true },
        { to: '/delivery/tasks', label: 'Assignments', icon: Truck },
        { to: '/delivery/routes', label: 'Routes', icon: Route },
        { to: '/delivery/history', label: 'History', icon: RefreshCw },
      ];
  }
}

export const AppShell: React.FC<{ section: 'shop' | 'customer' | 'supplier' | 'delivery' }> = ({
  section,
}) => {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const clearSession = useAuthStore((s) => s.clearSession);
  const { online } = useNetworkStatus();
  const {
    activeShopId,
    setActiveShopId,
    activeShop,
    accessibleShops,
    connectShopById,
    registerCreatedShop,
  } = useShopWorkspace();

  const [pendingOpsCount, setPendingOpsCount] = useState(0);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [shopModalOpen, setShopModalOpen] = useState(false);
  const [showUuidFallback, setShowUuidFallback] = useState(false);
  const [connectIdInput, setConnectIdInput] = useState('');
  const [connectError, setConnectError] = useState<string | null>(null);
  const [newShopName, setNewShopName] = useState('');
  const [newShopCategory, setNewShopCategory] = useState<ShopCategory>('GROCERY_KIRANA');
  const [newShopCity, setNewShopCity] = useState('Bengaluru');
  const [creatingShop, setCreatingShop] = useState(false);

  useEffect(() => {
    const refreshOps = () => {
      kshanDb
        .listOfflineOps()
        .then((ops) => setPendingOpsCount(ops.filter((o) => o.sync_state !== 'SYNCED').length))
        .catch(() => {});
    };
    refreshOps();
    const id = window.setInterval(refreshOps, 4000);
    return () => window.clearInterval(id);
  }, []);

  const navItems = getNavForSection(section);

  const handleLogout = async () => {
    try {
      await authApi.logout(false);
    } catch {
      // Clear local session regardless
    }
    clearSession();
    navigate('/auth/login');
  };

  // Distinct, approachable, visually lighter Consumer Layout for Customer role
  if (section === 'customer') {
    return (
      <div className="min-h-screen bg-[#F3F0E8] text-[#20211F] flex flex-col pb-20 md:pb-0">
        <header className="sticky top-0 z-30 bg-[#FAF8F3]/95 backdrop-blur-sm border-b border-[#20211F]/12">
          <div className="max-w-[1200px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
            <div className="flex items-center gap-6">
              <Link to="/customer" className="flex items-center gap-2.5">
                <img src="/icons/kshan-mark.svg" alt="KSHAN" className="w-7 h-7" />
                <span className="font-display text-lg tracking-[0.12em]">KSHAN</span>
              </Link>
              <nav className="hidden md:flex items-center gap-1" aria-label="Customer Navigation">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) =>
                        `inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium transition-colors ${
                          isActive
                            ? 'bg-[#20211F] text-[#F3F0E8]'
                            : 'text-[#30312E] hover:bg-[#EAE5D9]'
                        }`
                      }
                    >
                      <Icon className="w-3.5 h-3.5" />
                      {item.label}
                    </NavLink>
                  );
                })}
              </nav>
            </div>

            <div className="flex items-center gap-2.5">
              {!online && (
                <span className="inline-flex items-center gap-1 px-2 py-1 bg-[#C56C45]/14 text-[#8B3E1E] text-[11px]">
                  <WifiOff className="w-3 h-3" /> Offline
                </span>
              )}
              <Link
                to="/"
                className="hidden sm:inline-flex items-center gap-1 px-2.5 py-1.5 text-xs border border-[#20211F]/15 hover:border-[#20211F]"
              >
                <Store className="w-3.5 h-3.5 text-[#C56C45]" /> District
              </Link>
              <span className="hidden sm:inline text-xs text-[#30312E]/80 px-2">
                {user?.full_name}
              </span>
              <button
                type="button"
                onClick={handleLogout}
                aria-label="Sign out"
                className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs border border-[#20211F]/15 hover:bg-[#EAE5D9] cursor-pointer"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Sign Out</span>
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 max-w-[1200px] w-full mx-auto px-4 sm:px-6 py-6 sm:py-8">
          <Outlet />
        </main>

        <nav
          className="md:hidden fixed bottom-0 inset-x-0 z-30 bg-[#FAF8F3] border-t border-[#20211F]/14 grid grid-cols-5 h-16"
          aria-label="Customer Mobile Navigation"
        >
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex flex-col items-center justify-center gap-0.5 text-[10px] ${
                    isActive ? 'text-[#C56C45] font-semibold' : 'text-[#30312E]/80'
                  }`
                }
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>
    );
  }

  // Operational Charcoal Rail Layout for Shopkeeper, Supplier, and Delivery Agent
  const mobilePrimary = navItems.slice(0, 5);
  const currentAccessible = accessibleShops.find((s) => s.shop_id === activeShopId);

  const handleConnectShop = async (e: React.FormEvent) => {
    e.preventDefault();
    setConnectError(null);
    if (!connectIdInput.trim()) return;
    try {
      await connectShopById(connectIdInput.trim());
      setConnectIdInput('');
      setShopModalOpen(false);
    } catch (err: any) {
      setConnectError(err?.message || 'Unable to access shop with that ID.');
    }
  };

  const handleCreateShop = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newShopName.trim() || !user) return;
    setCreatingShop(true);
    setConnectError(null);
    try {
      const created = await shopsApi.create({
        name: newShopName.trim(),
        category: newShopCategory,
        phone: user.phone,
        city: newShopCity.trim() || 'Bengaluru',
        address: 'Neighbourhood Commercial District',
        latitude: 12.9716,
        longitude: 77.5946,
      });
      await registerCreatedShop(created);
      setNewShopName('');
      setShopModalOpen(false);
    } catch (err: any) {
      setConnectError(err?.message || 'Could not create shop.');
    } finally {
      setCreatingShop(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F3F0E8] text-[#20211F] flex flex-col lg:flex-row">
      {/* Desktop Left Architectural Rail */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 bg-[#20211F] text-[#F3F0E8] border-r border-[#30312E]">
        <div className="h-16 px-5 flex items-center justify-between border-b border-[#F3F0E8]/12">
          <Link to="/" className="flex items-center gap-2.5">
            <img src="/icons/kshan-mark.svg" alt="KSHAN" className="w-7 h-7" />
            <span className="font-display text-lg tracking-[0.14em]">KSHAN</span>
          </Link>
          <span className="font-mono-num text-[10px] uppercase tracking-widest px-2 py-0.5 bg-[#30312E] text-[#B9B5AB]">
            {section}
          </span>
        </div>

        {/* Authorised Shop Switcher */}
        <div className="p-4 border-b border-[#F3F0E8]/12">
          <p className="text-[10px] font-mono-num uppercase tracking-[0.18em] text-[#B9B5AB] mb-1.5">
            Authorised Workspace
          </p>
          <button
            type="button"
            onClick={() => setShopModalOpen(true)}
            className="w-full text-left p-2.5 bg-[#30312E] hover:bg-[#3A3B37] border border-[#F3F0E8]/14 transition-colors cursor-pointer"
          >
            <div className="text-xs font-semibold truncate">
              {activeShop?.name || currentAccessible?.name || 'Select or Create Shop'}
            </div>
            <div className="font-mono-num text-[10px] text-[#B9B5AB] truncate mt-0.5">
              {currentAccessible
                ? `${currentAccessible.role} · ${currentAccessible.city || 'Active'}`
                : accessibleShops.length > 0
                ? `${accessibleShops.length} accessible workspace(s)`
                : 'No shop linked yet'}
            </div>
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-3 space-y-0.5" aria-label="Workspace Navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 text-sm transition-colors ${
                    isActive
                      ? 'bg-[#C56C45] text-[#FAF8F3] font-medium'
                      : 'text-[#F3F0E8]/80 hover:bg-[#30312E] hover:text-[#F3F0E8]'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[#F3F0E8]/12 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="inline-flex items-center gap-1.5">
              {online ? (
                <>
                  <Wifi className="w-3.5 h-3.5 text-[#89947D]" /> Online
                </>
              ) : (
                <>
                  <WifiOff className="w-3.5 h-3.5 text-[#C56C45]" /> Offline Mode
                </>
              )}
            </span>
            {pendingOpsCount > 0 && (
              <span className="font-mono-num text-[10px] px-1.5 py-0.5 bg-[#C56C45] text-[#FAF8F3]">
                {pendingOpsCount} queued
              </span>
            )}
          </div>
          <div className="flex items-center justify-between gap-2 pt-1">
            <div className="min-w-0">
              <div className="text-xs font-medium truncate">{user?.full_name}</div>
              <div className="font-mono-num text-[10px] text-[#B9B5AB] truncate">
                {user?.global_role}
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign out"
              className="p-2 text-[#B9B5AB] hover:text-[#F3F0E8] hover:bg-[#30312E] cursor-pointer"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-64 flex flex-col min-h-screen pb-20 lg:pb-0">
        <header className="sticky top-0 z-30 h-14 bg-[#F3F0E8]/94 backdrop-blur-sm border-b border-[#20211F]/14 px-4 sm:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              className="lg:hidden p-2 -ml-2 text-[#20211F]"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <button
              type="button"
              onClick={() => setShopModalOpen(true)}
              className="inline-flex items-center gap-2 px-2.5 py-1.5 bg-[#FAF8F3] border border-[#20211F]/15 text-xs max-w-[210px] sm:max-w-xs truncate cursor-pointer"
            >
              <Building2 className="w-3.5 h-3.5 text-[#C56C45] shrink-0" />
              <span className="truncate font-medium">
                {activeShop?.name || currentAccessible?.name || 'Select Shop'}
              </span>
            </button>
          </div>

          <div className="flex items-center gap-2.5">
            {!online && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 bg-[#C56C45]/16 border border-[#C56C45]/40 text-[#8B3E1E] text-[11px] font-mono-num">
                <WifiOff className="w-3 h-3" /> OFFLINE
              </span>
            )}
            {pendingOpsCount > 0 && (
              <span className="hidden sm:inline-flex items-center px-2.5 py-1 bg-[#526B91]/14 text-[#2F4566] border border-[#526B91]/30 text-[11px] font-mono-num">
                {pendingOpsCount} pending sync
              </span>
            )}
            <Link
              to="/"
              className="text-xs font-mono-num uppercase tracking-wider px-2.5 py-1.5 border border-[#20211F]/16 hover:border-[#20211F] transition-colors"
            >
              District 3D
            </Link>
          </div>
        </header>

        <main className="flex-1 max-w-[1360px] w-full mx-auto p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-[#FAF8F3] border-t border-[#20211F]/16 grid grid-cols-5 h-16"
        aria-label="Mobile Navigation"
      >
        {mobilePrimary.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-0.5 text-[10px] ${
                  isActive ? 'text-[#C56C45] font-semibold' : 'text-[#30312E]/80'
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span className="truncate max-w-[64px]">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* Mobile Full Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-[#20211F]/50" onClick={() => setMobileMenuOpen(false)} />
          <div className="relative w-72 max-w-[85vw] bg-[#20211F] text-[#F3F0E8] h-full flex flex-col p-4">
            <div className="flex items-center justify-between pb-4 border-b border-[#F3F0E8]/12">
              <span className="font-display text-lg tracking-[0.14em]">KSHAN</span>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close menu"
                className="p-1.5"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto py-3 space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2.5 text-sm ${
                        isActive ? 'bg-[#C56C45] text-[#FAF8F3]' : 'text-[#F3F0E8]/85'
                      }`
                    }
                  >
                    <Icon className="w-4 h-4" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
            <button
              type="button"
              onClick={handleLogout}
              className="mt-3 flex items-center gap-2 px-3 py-2.5 text-sm text-[#B9B5AB] border-t border-[#F3F0E8]/12"
            >
              <LogOut className="w-4 h-4" /> Sign Out
            </button>
          </div>
        </div>
      )}

      {/* Authorised Workspace Selector Modal */}
      {shopModalOpen && (
        <div className="fixed inset-0 z-50 bg-[#20211F]/55 flex items-center justify-center p-4">
          <div className="bg-[#FAF8F3] border border-[#20211F]/25 max-w-lg w-full p-6 space-y-5 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between">
              <div>
                <p className="font-mono-num text-[11px] uppercase tracking-[0.18em] text-[#526B91]">
                  Authorised Workspaces
                </p>
                <h2 className="font-display text-2xl">Select Shop</h2>
              </div>
              <button
                type="button"
                onClick={() => setShopModalOpen(false)}
                aria-label="Close modal"
                className="p-1.5"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {accessibleShops.length > 0 ? (
              <div className="space-y-2">
                {accessibleShops.map((s) => (
                  <button
                    key={s.shop_id}
                    type="button"
                    onClick={() => {
                      setActiveShopId(s.shop_id);
                      setShopModalOpen(false);
                    }}
                    className={`w-full text-left p-3 border flex items-center justify-between cursor-pointer ${
                      s.shop_id === activeShopId
                        ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                        : 'bg-[#F3F0E8] border-[#20211F]/16 hover:border-[#C56C45]'
                    }`}
                  >
                    <div>
                      <div className="text-sm font-semibold">{s.name}</div>
                      <div className="font-mono-num text-[10px] opacity-75">
                        {s.category} · {s.city || 'District'}
                      </div>
                    </div>
                    <StatusPill status={s.role} />
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-sm text-[#30312E]/75">
                No shops are currently linked to your account.
              </p>
            )}

            {(user?.global_role === 'SHOP_OWNER' || user?.global_role === 'PLATFORM_ADMIN') && (
              <form onSubmit={handleCreateShop} className="space-y-3 pt-3 border-t border-[#20211F]/12">
                <p className="text-xs font-semibold uppercase tracking-wider text-[#30312E]">
                  Register New Shop
                </p>
                <input
                  value={newShopName}
                  onChange={(e) => setNewShopName(e.target.value)}
                  placeholder="Shop name (e.g. Annapurna Kirana)"
                  className={inputClass}
                  required
                />
                <div className="grid grid-cols-2 gap-2">
                  <select
                    value={newShopCategory}
                    onChange={(e) => setNewShopCategory(e.target.value as ShopCategory)}
                    className={inputClass}
                  >
                    <option value="GROCERY_KIRANA">Grocery / Kirana</option>
                    <option value="CLOTHING">Clothing</option>
                    <option value="ELECTRONICS">Electronics</option>
                    <option value="HARDWARE">Hardware</option>
                    <option value="STATIONERY">Stationery</option>
                    <option value="GENERAL">General Retail</option>
                  </select>
                  <input
                    value={newShopCity}
                    onChange={(e) => setNewShopCity(e.target.value)}
                    placeholder="City"
                    className={inputClass}
                  />
                </div>
                <KshanButton type="submit" variant="accent" disabled={creatingShop} className="w-full">
                  <Plus className="w-4 h-4" /> {creatingShop ? 'Creating Shop…' : 'Create Shop'}
                </KshanButton>
              </form>
            )}

            {/* Admin / Dev UUID Fallback */}
            <div className="pt-2 border-t border-[#20211F]/12">
              <button
                type="button"
                onClick={() => setShowUuidFallback((v) => !v)}
                className="text-xs font-mono-num text-[#526B91] underline cursor-pointer"
              >
                {showUuidFallback ? 'Hide manual shop ID fallback' : 'Admin / Dev: Connect by Shop UUID'}
              </button>
              {showUuidFallback && (
                <form onSubmit={handleConnectShop} className="mt-2.5 flex gap-2">
                  <input
                    value={connectIdInput}
                    onChange={(e) => setConnectIdInput(e.target.value)}
                    placeholder="Shop UUID"
                    className={`${inputClass} font-mono-num text-xs`}
                  />
                  <KshanButton type="submit" variant="secondary">
                    Connect
                  </KshanButton>
                </form>
              )}
            </div>

            {connectError && (
              <p role="alert" className="text-xs text-[#9E3F33] font-medium">
                {connectError}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
