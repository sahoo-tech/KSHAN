import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuthStore } from '@/stores/authStore';
import type { UserRole } from '@/types/api';
import { ArchitecturalPanel, KshanButton } from '@/components/ui/Primitives';
import { Link } from 'react-router-dom';

export function homeRouteForRole(role: UserRole): string {
  switch (role) {
    case 'SHOP_OWNER':
    case 'SHOP_STAFF':
    case 'PLATFORM_ADMIN':
      return '/shop';
    case 'SUPPLIER':
      return '/supplier';
    case 'DELIVERY_AGENT':
      return '/delivery';
    case 'CUSTOMER':
    default:
      return '/customer';
  }
}

export const ProtectedRoute: React.FC<{
  allowedRoles?: UserRole[];
  children: React.ReactNode;
}> = ({ allowedRoles, children }) => {
  const user = useAuthStore((s) => s.user);
  const accessToken = useAuthStore((s) => s.accessToken);
  const location = useLocation();

  if (!user || !accessToken) {
    return <Navigate to={`/auth/login?next=${encodeURIComponent(location.pathname)}`} replace />;
  }

  if (
    allowedRoles &&
    user.global_role !== 'PLATFORM_ADMIN' &&
    !allowedRoles.includes(user.global_role)
  ) {
    return (
      <div className="min-h-screen bg-[#F3F0E8] flex items-center justify-center p-6">
        <div className="max-w-md w-full">
          <ArchitecturalPanel eyebrow="Access Boundary" title="Role Authorization Required">
            <p className="text-sm text-[#30312E] leading-relaxed">
              Signed in as <span className="font-semibold">{user.full_name}</span> (
              <span className="font-mono-num text-xs">{user.global_role}</span>). This workspace
              requires one of:{' '}
              <span className="font-mono-num text-xs">{allowedRoles.join(', ')}</span>.
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link to={homeRouteForRole(user.global_role)}>
                <KshanButton variant="primary">Go to My Workspace</KshanButton>
              </Link>
              <Link to="/">
                <KshanButton variant="secondary">Return to District</KshanButton>
              </Link>
            </div>
          </ArchitecturalPanel>
        </div>
      </div>
    );
  }

  return <>{children}</>;
};
