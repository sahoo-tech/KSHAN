import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ProtectedRoute } from '@/app/router/ProtectedRoute';
import { AppShell } from '@/app/layouts/AppShell';
import { useAuthStore } from '@/stores/authStore';
import { DistrictFallbackView } from '@/scenes/district/DistrictFallbackView';
import { DISTRICT_BUILDINGS } from '@/scenes/district/districtLayout';
import { apiRequest, KshanApiError } from '@/services/api/client';

describe('KSHAN Frontend Core Tests', () => {
  beforeEach(() => {
    useAuthStore.getState().clearSession();
    vi.restoreAllMocks();
  });

  it('redirects unauthenticated users from protected routes to login', () => {
    render(
      <MemoryRouter initialEntries={['/shop']}>
        <Routes>
          <Route
            path="/shop"
            element={
              <ProtectedRoute allowedRoles={['SHOP_OWNER']}>
                <div>Shop Dashboard</div>
              </ProtectedRoute>
            }
          />
          <Route path="/auth/login" element={<div>Login Page</div>} />
        </Routes>
      </MemoryRouter>
    );
    expect(screen.getByText('Login Page')).toBeTruthy();
  });

  it('enforces role boundaries on protected routes', () => {
    useAuthStore.getState().setSession({
      access_token: 'tok-cust',
      refresh_token: 'ref-cust',
      token_type: 'bearer',
      expires_at: new Date(Date.now() + 60000).toISOString(),
      session_id: 'sess-1',
      user: {
        id: 'u-1',
        phone: '+919900000002',
        full_name: 'Asha',
        email: null,
        global_role: 'CUSTOMER',
        phone_verified: true,
        is_active: true,
      },
    });

    render(
      <MemoryRouter initialEntries={['/shop']}>
        <Routes>
          <Route
            path="/shop"
            element={
              <ProtectedRoute allowedRoles={['SHOP_OWNER']}>
                <div>Shop Dashboard</div>
              </ProtectedRoute>
            }
          />
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText('Role Authorization Required')).toBeTruthy();
    expect(screen.queryByText('Shop Dashboard')).toBeNull();
  });

  it('renders separate customer ivory navigation vs shopkeeper charcoal shell', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ items: [], total: 0 }), { status: 200 })
      )
    );

    useAuthStore.getState().setSession({
      access_token: 'tok-cust',
      refresh_token: 'ref-cust',
      token_type: 'bearer',
      expires_at: new Date(Date.now() + 60000).toISOString(),
      session_id: 'sess-1',
      user: {
        id: 'u-c',
        phone: '+919900000002',
        full_name: 'Asha Customer',
        email: null,
        global_role: 'CUSTOMER',
        phone_verified: true,
        is_active: true,
      },
    });

    const { unmount } = render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/customer']}>
          <Routes>
            <Route path="/customer" element={<AppShell section="customer" />}>
              <Route index element={<div>Customer Home Content</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(screen.getByText('Customer Home Content')).toBeTruthy();
    expect(screen.getAllByText('Shops').length).toBeGreaterThan(0);
    expect(screen.queryByText('Transaction Ledger')).toBeNull();
    expect(screen.queryByText(/Procurement/i)).toBeNull();
    unmount();

    useAuthStore.getState().setSession({
      access_token: 'tok-owner',
      refresh_token: 'ref-owner',
      token_type: 'bearer',
      expires_at: new Date(Date.now() + 60000).toISOString(),
      session_id: 'sess-2',
      user: {
        id: 'u-o',
        phone: '+919900000001',
        full_name: 'Ramesh Owner',
        email: null,
        global_role: 'SHOP_OWNER',
        phone_verified: true,
        is_active: true,
      },
    });

    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/shop']}>
          <Routes>
            <Route path="/shop" element={<AppShell section="shop" />}>
              <Route index element={<div>Shop Console Content</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(screen.getByText('Shop Console Content')).toBeTruthy();
    expect(screen.getAllByText('Inventory').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Procurement').length).toBeGreaterThan(0);
  });

  it('renders interactive architectural fallback district and selects buildings', () => {
    const onSelect = vi.fn();
    render(
      <DistrictFallbackView
        selectedBuilding={null}
        hoveredId={null}
        onHover={vi.fn()}
        onSelect={onSelect}
      />
    );

    const kirana = screen.getByText('Annapurna Kirana');
    fireEvent.click(kirana);
    expect(onSelect).toHaveBeenCalledWith(
      expect.objectContaining({ id: DISTRICT_BUILDINGS[0].id })
    );
  });

  it('parses structured KshanApiError and rotates token on 401', async () => {
    useAuthStore.getState().setSession({
      access_token: 'expired-tok',
      refresh_token: 'valid-refresh',
      token_type: 'bearer',
      expires_at: new Date().toISOString(),
      session_id: 'sess-1',
      user: {
        id: 'u-1',
        phone: '+919900000001',
        full_name: 'Ramesh',
        email: null,
        global_role: 'SHOP_OWNER',
        phone_verified: true,
        is_active: true,
      },
    });

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ error: { code: 'expired', message: 'expired' } }), { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: 'fresh-tok',
            refresh_token: 'fresh-refresh',
            token_type: 'bearer',
            expires_at: new Date().toISOString(),
            session_id: 'sess-1',
            user: useAuthStore.getState().user,
          }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: true }), { status: 200 }));

    vi.stubGlobal('fetch', fetchMock);

    const res = await apiRequest<{ ok: boolean }>('/api/v1/auth/me');
    expect(res.ok).toBe(true);
    expect(useAuthStore.getState().accessToken).toBe('fresh-tok');

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            error: { code: 'conflict', message: 'Version mismatch', details: { expected: 1 } },
          }),
          { status: 409 }
        )
      )
    );

    await expect(apiRequest('/api/v1/transactions/1/approve', { method: 'POST', body: {} })).rejects.toBeInstanceOf(
      KshanApiError
    );
  });
});
