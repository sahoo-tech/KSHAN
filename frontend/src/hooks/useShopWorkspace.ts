import { useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { shopsApi } from '@/services/api/endpoints';
import { kshanDb } from '@/services/storage/kshanDb';
import { useAuthStore } from '@/stores/authStore';
import type { AccessibleShopItem, ShopRead } from '@/types/api';

export function useShopWorkspace() {
  const activeShopId = useAuthStore((s) => s.activeShopId);
  const setActiveShopId = useAuthStore((s) => s.setActiveShopId);
  const user = useAuthStore((s) => s.user);
  const qc = useQueryClient();

  const accessibleQuery = useQuery({
    queryKey: ['accessible-shops', user?.id],
    queryFn: async () => {
      const res = await shopsApi.accessible();
      return res.items;
    },
    enabled: Boolean(user),
    staleTime: 30_000,
  });

  const accessibleShops: AccessibleShopItem[] = accessibleQuery.data ?? [];

  // Auto-select an authorized shop matching the user's role if activeShopId is unset or unauthorized
  useEffect(() => {
    if (!user || accessibleQuery.isLoading || accessibleQuery.isFetching) return;
    if (accessibleShops.length === 0) {
      if (activeShopId && accessibleQuery.isFetchedAfterMount) {
        // Validate whether activeShopId is still reachable; clear if user switched accounts
        const isSavedInAccessible = accessibleShops.some((s) => s.shop_id === activeShopId);
        if (!isSavedInAccessible && user.global_role !== 'PLATFORM_ADMIN') {
          setActiveShopId(null);
        }
      }
      return;
    }

    const currentValid = accessibleShops.some((s) => s.shop_id === activeShopId);
    if (!activeShopId || !currentValid) {
      const preferred =
        accessibleShops.find((s) => s.role === user.global_role) || accessibleShops[0];
      if (preferred) {
        setActiveShopId(preferred.shop_id);
      }
    }
  }, [
    user,
    accessibleShops,
    accessibleQuery.isLoading,
    accessibleQuery.isFetching,
    accessibleQuery.isFetchedAfterMount,
    activeShopId,
    setActiveShopId,
  ]);

  const currentAccessible = accessibleShops.find((s) => s.shop_id === activeShopId) ?? null;

  const shopQuery = useQuery({
    queryKey: ['shop', activeShopId, user?.id],
    queryFn: async () => {
      if (!activeShopId) return null;
      const shop = await shopsApi.get(activeShopId);
      await kshanDb.saveShop(shop);
      return shop;
    },
    enabled: Boolean(
      activeShopId &&
        user &&
        currentAccessible &&
        ['SHOP_OWNER', 'SHOP_STAFF', 'PLATFORM_ADMIN', 'SUPPLIER', 'DELIVERY_AGENT', 'CUSTOMER'].includes(
          currentAccessible.role
        )
    ),
    retry: 1,
  });

  const connectShopById = async (shopId: string): Promise<ShopRead> => {
    const clean = shopId.trim();
    const shop = await shopsApi.get(clean);
    await kshanDb.saveShop(shop);
    qc.setQueryData(['shop', shop.id, user?.id], shop);
    qc.setQueryData<AccessibleShopItem[]>(['accessible-shops', user?.id], (prev = []) => {
      if (prev.some((item) => item.shop_id === shop.id)) return prev;
      return [
        ...prev,
        {
          shop_id: shop.id,
          name: shop.name,
          category: shop.category,
          city: shop.city,
          address: shop.address,
          currency: shop.currency,
          is_active: shop.is_active,
          role: user?.global_role || 'SHOP_OWNER',
        },
      ];
    });
    setActiveShopId(shop.id);
    await qc.invalidateQueries({ queryKey: ['accessible-shops', user?.id] });
    return shop;
  };

  const registerCreatedShop = async (shop: ShopRead): Promise<void> => {
    await kshanDb.saveShop(shop);
    qc.setQueryData(['shop', shop.id, user?.id], shop);
    qc.setQueryData<AccessibleShopItem[]>(['accessible-shops', user?.id], (prev = []) => {
      if (prev.some((item) => item.shop_id === shop.id)) return prev;
      return [
        {
          shop_id: shop.id,
          name: shop.name,
          category: shop.category,
          city: shop.city,
          address: shop.address,
          currency: shop.currency,
          is_active: shop.is_active,
          role: 'SHOP_OWNER',
        },
        ...prev,
      ];
    });
    setActiveShopId(shop.id);
    await qc.invalidateQueries({ queryKey: ['accessible-shops', user?.id] });
  };

  return {
    activeShopId,
    setActiveShopId,
    activeShop: shopQuery.data ?? null,
    activeShopRole: currentAccessible?.role ?? null,
    accessibleShops,
    accessibleLoading: accessibleQuery.isLoading,
    shopLoading: shopQuery.isLoading,
    shopError: shopQuery.error,
    connectShopById,
    registerCreatedShop,
  };
}
