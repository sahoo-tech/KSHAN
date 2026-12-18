import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { TokenPairResponse, UserRead } from '@/types/api';

function getOrCreateDeviceId(): string {
  const key = 'kshan_device_id';
  try {
    const existing = localStorage.getItem(key);
    if (existing) return existing;
    const generated = `kshan-web-${crypto.randomUUID().slice(0, 8)}`;
    localStorage.setItem(key, generated);
    return generated;
  } catch {
    return 'kshan-web-device';
  }
}

interface AuthState {
  accessToken: string | null;
  refreshToken: string | null;
  expiresAt: string | null;
  sessionId: string | null;
  user: UserRead | null;
  activeShopId: string | null;
  deviceId: string;
  setSession: (pair: TokenPairResponse) => void;
  setUser: (user: UserRead) => void;
  setActiveShopId: (shopId: string | null) => void;
  clearSession: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      expiresAt: null,
      sessionId: null,
      user: null,
      activeShopId: null,
      deviceId: getOrCreateDeviceId(),
      setSession: (pair) =>
        set((prev) => ({
          accessToken: pair.access_token,
          refreshToken: pair.refresh_token,
          expiresAt: pair.expires_at,
          sessionId: pair.session_id,
          user: pair.user,
          activeShopId: prev.user?.id === pair.user.id ? prev.activeShopId : null,
        })),
      setUser: (user) => set({ user }),
      setActiveShopId: (activeShopId) => set({ activeShopId }),
      clearSession: () =>
        set({
          accessToken: null,
          refreshToken: null,
          expiresAt: null,
          sessionId: null,
          user: null,
          activeShopId: null,
        }),
    }),
    {
      name: 'kshan-auth-session',
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        expiresAt: state.expiresAt,
        sessionId: state.sessionId,
        user: state.user,
        activeShopId: state.activeShopId,
        deviceId: state.deviceId,
      }),
    }
  )
);
