import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MotionConfig } from 'framer-motion';

import { ProtectedRoute } from '@/app/router/ProtectedRoute';
import { AppShell } from '@/app/layouts/AppShell';
import { BackendKeepAliveBanner } from '@/components/feedback/BackendKeepAliveBanner';
import { LandingPage } from '@/pages/landing/LandingPage';
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterPage } from '@/pages/auth/RegisterPage';
import { VerifyOtpPage } from '@/pages/auth/VerifyOtpPage';

const ShopDashboardPage = lazy(() =>
  import('@/pages/shop/ShopDashboardPage').then((m) => ({ default: m.ShopDashboardPage }))
);
const ShopCatalogPage = lazy(() =>
  import('@/pages/shop/ShopCatalogPage').then((m) => ({ default: m.ShopCatalogPage }))
);
const ShopInventoryPage = lazy(() =>
  import('@/pages/shop/ShopInventoryPage').then((m) => ({ default: m.ShopInventoryPage }))
);
const ShopTransactionsPage = lazy(() =>
  import('@/pages/shop/ShopTransactionsPage').then((m) => ({ default: m.ShopTransactionsPage }))
);
const ShopTransactionDetailPage = lazy(() =>
  import('@/pages/shop/ShopTransactionDetailPage').then((m) => ({ default: m.ShopTransactionDetailPage }))
);
const ShopPaymentsPage = lazy(() =>
  import('@/pages/shop/ShopPaymentsPage').then((m) => ({ default: m.ShopPaymentsPage }))
);
const ShopProcurementPage = lazy(() =>
  import('@/pages/shop/ShopProcurementPage').then((m) => ({ default: m.ShopProcurementPage }))
);
const ShopSuppliersPage = lazy(() =>
  import('@/pages/shop/ShopSuppliersPage').then((m) => ({ default: m.ShopSuppliersPage }))
);
const ShopLogisticsPage = lazy(() =>
  import('@/pages/shop/ShopLogisticsPage').then((m) => ({ default: m.ShopLogisticsPage }))
);
const ShopReturnsPage = lazy(() =>
  import('@/pages/shop/ShopReturnsPage').then((m) => ({ default: m.ShopReturnsPage }))
);
const ShopAnalyticsPage = lazy(() =>
  import('@/pages/shop/ShopAnalyticsPage').then((m) => ({ default: m.ShopAnalyticsPage }))
);
const ShopSettingsPage = lazy(() =>
  import('@/pages/shop/ShopSettingsPage').then((m) => ({ default: m.ShopSettingsPage }))
);

const CustomerHomePage = lazy(() =>
  import('@/pages/customer/CustomerHomePage').then((m) => ({ default: m.CustomerHomePage }))
);
const CustomerDiscoverPage = lazy(() =>
  import('@/pages/customer/CustomerDiscoverPage').then((m) => ({ default: m.CustomerDiscoverPage }))
);
const CustomerShopPage = lazy(() =>
  import('@/pages/customer/CustomerShopPage').then((m) => ({ default: m.CustomerShopPage }))
);
const CustomerProductDetailPage = lazy(() =>
  import('@/pages/customer/CustomerProductDetailPage').then((m) => ({ default: m.CustomerProductDetailPage }))
);
const CustomerCartPage = lazy(() =>
  import('@/pages/customer/CustomerCartAndOrders').then((m) => ({ default: m.CustomerCartPage }))
);
const CustomerCheckoutPage = lazy(() =>
  import('@/pages/customer/CustomerCartAndOrders').then((m) => ({ default: m.CustomerCheckoutPage }))
);
const CustomerOrdersPage = lazy(() =>
  import('@/pages/customer/CustomerCartAndOrders').then((m) => ({ default: m.CustomerOrdersPage }))
);
const CustomerOrderDetailPage = lazy(() =>
  import('@/pages/customer/CustomerCartAndOrders').then((m) => ({ default: m.CustomerOrderDetailPage }))
);
const CustomerReturnsPage = lazy(() =>
  import('@/pages/customer/CustomerCartAndOrders').then((m) => ({ default: m.CustomerReturnsPage }))
);

const SupplierDashboardPage = lazy(() =>
  import('@/pages/supplier/SupplierPages').then((m) => ({ default: m.SupplierDashboardPage }))
);
const SupplierOrdersPage = lazy(() =>
  import('@/pages/supplier/SupplierPages').then((m) => ({ default: m.SupplierOrdersPage }))
);
const SupplierShipmentsPage = lazy(() =>
  import('@/pages/supplier/SupplierPages').then((m) => ({ default: m.SupplierShipmentsPage }))
);
const SupplierInvoicesPage = lazy(() =>
  import('@/pages/supplier/SupplierPages').then((m) => ({ default: m.SupplierInvoicesPage }))
);
const SupplierPaymentsPage = lazy(() =>
  import('@/pages/supplier/SupplierPages').then((m) => ({ default: m.SupplierPaymentsPage }))
);

const DeliveryDashboardPage = lazy(() =>
  import('@/pages/delivery/DeliveryPages').then((m) => ({ default: m.DeliveryDashboardPage }))
);
const DeliveryTaskDetailPage = lazy(() =>
  import('@/pages/delivery/DeliveryPages').then((m) => ({ default: m.DeliveryTaskDetailPage }))
);
const DeliveryRoutesPage = lazy(() =>
  import('@/pages/delivery/DeliveryPages').then((m) => ({ default: m.DeliveryRoutesPage }))
);
const DeliveryHistoryPage = lazy(() =>
  import('@/pages/delivery/DeliveryPages').then((m) => ({ default: m.DeliveryHistoryPage }))
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
    },
  },
});

const PageFallback = () => (
  <div className="p-8 text-xs font-mono-num uppercase tracking-widest text-[#526B91]">
    Loading KSHAN module…
  </div>
);

export const App: React.FC = () => {
  return (
    <MotionConfig reducedMotion="user">
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <BackendKeepAliveBanner />
          <Suspense fallback={<PageFallback />}>
            <Routes>
              {/* Public Immersive 3D District & Auth */}
              <Route path="/" element={<LandingPage />} />
              <Route path="/auth/login" element={<LoginPage />} />
              <Route path="/auth/register" element={<RegisterPage />} />
              <Route path="/auth/verify" element={<VerifyOtpPage />} />

              {/* Customer Experience */}
              <Route
                path="/customer"
                element={
                  <ProtectedRoute allowedRoles={['CUSTOMER', 'SHOP_OWNER', 'SHOP_STAFF']}>
                    <AppShell section="customer" />
                  </ProtectedRoute>
                }
              >
                <Route index element={<CustomerHomePage />} />
                <Route path="discover" element={<CustomerDiscoverPage />} />
                <Route path="shops/:id" element={<CustomerShopPage />} />
                <Route path="shops/:id/products/:productId" element={<CustomerProductDetailPage />} />
                <Route path="cart" element={<CustomerCartPage />} />
                <Route path="checkout/:id" element={<CustomerCheckoutPage />} />
                <Route path="orders" element={<CustomerOrdersPage />} />
                <Route path="orders/:id" element={<CustomerOrderDetailPage />} />
                <Route path="transactions" element={<CustomerOrdersPage />} />
                <Route path="returns" element={<CustomerReturnsPage />} />
              </Route>

              {/* Shopkeeper Operating System */}
              <Route
                path="/shop"
                element={
                  <ProtectedRoute allowedRoles={['SHOP_OWNER', 'SHOP_STAFF']}>
                    <AppShell section="shop" />
                  </ProtectedRoute>
                }
              >
                <Route index element={<ShopDashboardPage />} />
                <Route path="catalog" element={<ShopCatalogPage />} />
                <Route path="inventory" element={<ShopInventoryPage />} />
                <Route path="transactions" element={<ShopTransactionsPage />} />
                <Route path="transactions/:id" element={<ShopTransactionDetailPage />} />
                <Route path="payments" element={<ShopPaymentsPage />} />
                <Route path="procurement" element={<ShopProcurementPage />} />
                <Route path="suppliers" element={<ShopSuppliersPage />} />
                <Route path="logistics" element={<ShopLogisticsPage />} />
                <Route path="deliveries" element={<ShopLogisticsPage />} />
                <Route path="returns" element={<ShopReturnsPage />} />
                <Route path="analytics" element={<ShopAnalyticsPage />} />
                <Route path="settings" element={<ShopSettingsPage />} />
              </Route>

              {/* Supplier Workspace */}
              <Route
                path="/supplier"
                element={
                  <ProtectedRoute allowedRoles={['SUPPLIER', 'SHOP_OWNER', 'SHOP_STAFF']}>
                    <AppShell section="supplier" />
                  </ProtectedRoute>
                }
              >
                <Route index element={<SupplierDashboardPage />} />
                <Route path="orders" element={<SupplierOrdersPage />} />
                <Route path="shipments" element={<SupplierShipmentsPage />} />
                <Route path="invoices" element={<SupplierInvoicesPage />} />
                <Route path="payments" element={<SupplierPaymentsPage />} />
              </Route>

              {/* Delivery Agent Workspace */}
              <Route
                path="/delivery"
                element={
                  <ProtectedRoute allowedRoles={['DELIVERY_AGENT', 'SHOP_OWNER', 'SHOP_STAFF']}>
                    <AppShell section="delivery" />
                  </ProtectedRoute>
                }
              >
                <Route index element={<DeliveryDashboardPage />} />
                <Route path="tasks" element={<DeliveryDashboardPage />} />
                <Route path="tasks/:id" element={<DeliveryTaskDetailPage />} />
                <Route path="routes" element={<DeliveryRoutesPage />} />
                <Route path="history" element={<DeliveryHistoryPage />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </QueryClientProvider>
    </MotionConfig>
  );
};

export default App;
