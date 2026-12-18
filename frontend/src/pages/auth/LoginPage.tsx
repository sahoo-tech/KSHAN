import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';
import { ArrowRight, KeyRound, Smartphone } from 'lucide-react';
import { authApi } from '@/services/api/endpoints';
import { useAuthStore } from '@/stores/authStore';
import { homeRouteForRole } from '@/app/router/ProtectedRoute';
import { FieldLabel, KshanButton, inputClass } from '@/components/ui/Primitives';

const loginSchema = z.object({
  phone: z.string().min(8, 'Enter a valid phone number (8–20 digits, e.g. +919900000001).'),
  password: z.string().optional(),
});

type LoginValues = z.infer<typeof loginSchema>;

const DEMO_ACCOUNTS = [
  { label: 'Shopkeeper', phone: '+919900000001', pass: 'KshanOwner123!' },
  { label: 'Customer', phone: '+919900000002', pass: 'KshanCust123!' },
  { label: 'Delivery', phone: '+919900000003', pass: 'KshanRider123!' },
  { label: 'Supplier', phone: '+919900000099', pass: 'KshanSupp123!' },
] as const;

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const nextUrl = params.get('next');
  const setSession = useAuthStore((s) => s.setSession);
  const deviceId = useAuthStore((s) => s.deviceId);

  const [mode, setMode] = useState<'password' | 'otp'>('password');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { phone: '', password: '' },
  });

  const onSubmit = async (values: LoginValues) => {
    setError(null);
    setLoading(true);
    try {
      if (mode === 'password') {
        if (!values.password) {
          setError('Password is required for password sign-in.');
          setLoading(false);
          return;
        }
        const pair = await authApi.login({
          phone: values.phone,
          password: values.password,
          device_id: deviceId,
          device_name: navigator.userAgent.slice(0, 48) || 'KSHAN Web',
          platform: 'web',
        });
        setSession(pair);
        navigate(nextUrl || homeRouteForRole(pair.user.global_role), { replace: true });
      } else {
        const otpRes = await authApi.sendOtp({ phone: values.phone, purpose: 'login' });
        navigate(
          `/auth/verify?phone=${encodeURIComponent(values.phone)}&purpose=login${
            otpRes.dev_otp_preview ? `&dev_otp=${encodeURIComponent(otpRes.dev_otp_preview)}` : ''
          }${nextUrl ? `&next=${encodeURIComponent(nextUrl)}` : ''}`
        );
      }
    } catch (err: any) {
      setError(err?.message || 'Sign-in failed. Please verify your credentials.');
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
        <Link to="/auth/register" className="text-xs uppercase tracking-[0.14em] font-medium hover:text-[#C56C45]">
          Create Account
        </Link>
      </header>

      <main className="max-w-md w-full mx-auto my-10 bg-[#FAF8F3] border border-[#20211F]/18 p-6 sm:p-8 shadow-[10px_10px_0px_rgba(32,33,31,0.06)]">
        <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
          Identity & Device Session
        </p>
        <h1 className="font-display text-3xl sm:text-4xl mt-1.5 text-[#20211F]">Sign in to KSHAN</h1>
        <p className="text-sm text-[#30312E]/80 mt-1.5">
          Access your shopkeeper, customer, supplier, or delivery workspace.
        </p>

        <div className="grid grid-cols-2 gap-2 mt-6 p-1 bg-[#EAE5D9] border border-[#20211F]/12">
          <button
            type="button"
            onClick={() => setMode('password')}
            className={`py-2 text-xs font-semibold uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer ${
              mode === 'password' ? 'bg-[#20211F] text-[#F3F0E8]' : 'text-[#30312E]'
            }`}
          >
            <KeyRound className="w-3.5 h-3.5" /> Password
          </button>
          <button
            type="button"
            onClick={() => setMode('otp')}
            className={`py-2 text-xs font-semibold uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer ${
              mode === 'otp' ? 'bg-[#20211F] text-[#F3F0E8]' : 'text-[#30312E]'
            }`}
          >
            <Smartphone className="w-3.5 h-3.5" /> Phone OTP
          </button>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <FieldLabel htmlFor="phone" label="Phone Number" hint="Include country code" error={errors.phone?.message}>
            <input
              id="phone"
              type="tel"
              placeholder="+919900000001"
              className={inputClass}
              {...register('phone')}
            />
          </FieldLabel>

          {mode === 'password' && (
            <FieldLabel htmlFor="password" label="Password" error={errors.password?.message}>
              <input
                id="password"
                type="password"
                placeholder="••••••••"
                className={inputClass}
                {...register('password')}
              />
            </FieldLabel>
          )}

          {error && (
            <div role="alert" className="p-3 bg-[#C56C45]/14 border border-[#C56C45]/45 text-xs text-[#8B3E1E] font-medium">
              {error}
            </div>
          )}

          <KshanButton type="submit" variant="primary" size="lg" className="w-full" disabled={loading}>
            {loading
              ? mode === 'password'
                ? 'Signing In…'
                : 'Sending OTP…'
              : mode === 'password'
              ? 'Sign In'
              : 'Send Verification OTP'}
            <ArrowRight className="w-4 h-4" />
          </KshanButton>
        </form>

        <div className="mt-5 pt-4 border-t border-[#20211F]/12 space-y-2">
          <p className="font-mono-num text-[10px] uppercase tracking-[0.18em] text-[#30312E]/65">
            Seeded Demo Accounts (Fill Credentials)
          </p>
          <div className="grid grid-cols-2 gap-1.5">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.label}
                type="button"
                onClick={() => {
                  setMode('password');
                  setValue('phone', acc.phone, { shouldValidate: true });
                  setValue('password', acc.pass, { shouldValidate: true });
                  setError(null);
                }}
                className="px-2.5 py-1.5 text-left bg-[#F3F0E8] border border-[#20211F]/14 hover:border-[#C56C45] text-[11px] cursor-pointer"
              >
                <div className="font-semibold text-[#20211F]">{acc.label}</div>
                <div className="font-mono-num text-[10px] text-[#30312E]/70">{acc.phone}</div>
              </button>
            ))}
          </div>
        </div>

        <p className="mt-5 text-xs text-[#30312E]/75 text-center">
          New to KSHAN?{' '}
          <Link to="/auth/register" className="font-semibold text-[#C56C45] underline underline-offset-4">
            Register an account
          </Link>
        </p>
      </main>

      <footer className="max-w-5xl w-full mx-auto text-[11px] font-mono-num text-[#30312E]/65 flex justify-between">
        <span>KSHAN OS · JWT + Rotating Refresh Session</span>
        <span>Device: {deviceId}</span>
      </footer>
    </div>
  );
};
