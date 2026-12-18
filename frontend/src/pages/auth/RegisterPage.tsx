import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { ArrowRight } from 'lucide-react';
import { authApi } from '@/services/api/endpoints';
import { useAuthStore } from '@/stores/authStore';
import { homeRouteForRole } from '@/app/router/ProtectedRoute';
import { FieldLabel, KshanButton, inputClass } from '@/components/ui/Primitives';
import type { UserRole } from '@/types/api';

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name must be at least 2 characters.'),
  phone: z.string().min(8, 'Enter 8–20 phone characters (e.g. +919900000010).'),
  email: z.string().email('Enter a valid email').optional().or(z.literal('')),
  password: z.string().min(8, 'Minimum 8 characters').optional().or(z.literal('')),
  role: z.enum(['CUSTOMER', 'SHOP_OWNER', 'SHOP_STAFF', 'SUPPLIER', 'DELIVERY_AGENT']),
});

type RegisterValues = z.infer<typeof registerSchema>;

export const RegisterPage: React.FC = () => {
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);
  const deviceId = useAuthStore((s) => s.deviceId);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: { role: 'SHOP_OWNER' },
  });

  const onSubmit = async (values: RegisterValues) => {
    setError(null);
    setLoading(true);
    try {
      const pair = await authApi.register({
        phone: values.phone,
        full_name: values.full_name,
        email: values.email || null,
        password: values.password || null,
        role: values.role as UserRole,
        device_id: deviceId,
        device_name: 'KSHAN Web Browser',
        platform: 'web',
      });
      setSession(pair);
      navigate(homeRouteForRole(pair.user.global_role), { replace: true });
    } catch (err: any) {
      setError(err?.message || 'Registration failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F3F0E8] maquette-grid flex flex-col justify-between p-5 sm:p-10">
      <header className="max-w-5xl w-full mx-auto flex items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5">
          <img src="/icons/kshan-mark.svg" alt="KSHAN" className="w-8 h-8" />
          <span className="font-display text-xl tracking-[0.14em] font-semibold">KSHAN</span>
        </Link>
        <Link to="/auth/login" className="text-xs uppercase tracking-[0.14em] font-medium hover:text-[#C56C45]">
          Sign In
        </Link>
      </header>

      <main className="max-w-lg w-full mx-auto my-8 bg-[#FAF8F3] border border-[#20211F]/18 p-6 sm:p-8 shadow-[10px_10px_0px_rgba(32,33,31,0.06)]">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#C56C45]">
          Participant Onboarding
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1.5">Join the District</h1>
        <p className="text-sm text-[#30312E]/80 mt-1.5">
          Register your smartphone or terminal for your primary commercial role.
        </p>

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <FieldLabel htmlFor="role" label="Primary Role" error={errors.role?.message}>
            <select id="role" className={inputClass} {...register('role')}>
              <option value="SHOP_OWNER">Shopkeeper / Store Owner</option>
              <option value="CUSTOMER">Customer</option>
              <option value="SUPPLIER">Supplier / Wholesaler</option>
              <option value="DELIVERY_AGENT">Delivery Agent / Rider</option>
              <option value="SHOP_STAFF">Shop Staff</option>
            </select>
          </FieldLabel>

          <FieldLabel htmlFor="full_name" label="Full Name" error={errors.full_name?.message}>
            <input id="full_name" placeholder="Ramesh Kulkarni" className={inputClass} {...register('full_name')} />
          </FieldLabel>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <FieldLabel htmlFor="phone" label="Phone Number" error={errors.phone?.message}>
              <input id="phone" type="tel" placeholder="+919900000010" className={inputClass} {...register('phone')} />
            </FieldLabel>
            <FieldLabel htmlFor="email" label="Email" hint="Optional" error={errors.email?.message}>
              <input id="email" type="email" placeholder="owner@shop.in" className={inputClass} {...register('email')} />
            </FieldLabel>
          </div>

          <FieldLabel
            htmlFor="password"
            label="Password"
            hint="Min 8 chars (optional if using OTP)"
            error={errors.password?.message}
          >
            <input id="password" type="password" placeholder="••••••••" className={inputClass} {...register('password')} />
          </FieldLabel>

          {error && (
            <div role="alert" className="p-3 bg-[#C56C45]/14 border border-[#C56C45]/45 text-xs text-[#8B3E1E] font-medium">
              {error}
            </div>
          )}

          <KshanButton type="submit" variant="accent" size="lg" className="w-full" disabled={loading}>
            {loading ? 'Creating Account…' : 'Create KSHAN Account'} <ArrowRight className="w-4 h-4" />
          </KshanButton>
        </form>
      </main>

      <div className="max-w-5xl w-full mx-auto text-[11px] font-mono-num text-[#30312E]/65">
        Authoritative tenant & role enforcement via FastAPI backend
      </div>
    </div>
  );
};
