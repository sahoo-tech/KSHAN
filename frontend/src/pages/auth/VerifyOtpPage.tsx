import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, ShieldCheck } from 'lucide-react';
import { authApi } from '@/services/api/endpoints';
import { useAuthStore } from '@/stores/authStore';
import { homeRouteForRole } from '@/app/router/ProtectedRoute';
import { FieldLabel, KshanButton, inputClass } from '@/components/ui/Primitives';

export const VerifyOtpPage: React.FC = () => {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const initialPhone = params.get('phone') || '';
  const purpose = (params.get('purpose') as 'login' | 'register' | 'verification') || 'login';
  const devOtpHint = params.get('dev_otp');
  const nextUrl = params.get('next');

  const setSession = useAuthStore((s) => s.setSession);
  const deviceId = useAuthStore((s) => s.deviceId);

  const [phone, setPhone] = useState(initialPhone);
  const [otpCode, setOtpCode] = useState(devOtpHint || '');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const pair = await authApi.verifyOtp({
        phone,
        otp_code: otpCode.trim(),
        purpose,
        device_id: deviceId,
        device_name: 'KSHAN Web Browser',
        platform: 'web',
      });
      setSession(pair);
      navigate(nextUrl || homeRouteForRole(pair.user.global_role), { replace: true });
    } catch (err: any) {
      setError(err?.message || 'OTP verification failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F3F0E8] maquette-grid flex items-center justify-center p-5">
      <div className="max-w-md w-full bg-[#FAF8F3] border border-[#20211F]/18 p-7 shadow-[10px_10px_0px_rgba(32,33,31,0.06)]">
        <Link to="/auth/login" className="text-xs font-mono-num uppercase tracking-wider text-[#526B91]">
          ← Back to Sign In
        </Link>
        <h1 className="font-display text-3xl mt-3">Verify OTP</h1>
        <p className="text-sm text-[#30312E]/80 mt-1">
          Enter the one-time verification code dispatched to your phone.
        </p>

        {devOtpHint && (
          <div className="mt-4 p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs text-[#2F3A26]">
            Sandbox Dev OTP Mode active — preview code: <span className="font-mono-num font-bold">{devOtpHint}</span>
          </div>
        )}

        <form onSubmit={handleVerify} className="mt-5 space-y-4">
          <FieldLabel htmlFor="v-phone" label="Phone">
            <input
              id="v-phone"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className={inputClass}
              required
            />
          </FieldLabel>

          <FieldLabel htmlFor="v-otp" label="OTP Code">
            <input
              id="v-otp"
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value)}
              placeholder="123456"
              className={`${inputClass} font-mono-num tracking-[0.25em] text-center text-lg`}
              required
            />
          </FieldLabel>

          {error && (
            <div role="alert" className="p-3 bg-[#C56C45]/14 border border-[#C56C45]/45 text-xs text-[#8B3E1E] font-medium">
              {error}
            </div>
          )}

          <KshanButton type="submit" variant="primary" size="lg" className="w-full" disabled={loading}>
            <ShieldCheck className="w-4 h-4" />
            {loading ? 'Verifying…' : 'Verify & Enter KSHAN'}
            <ArrowRight className="w-4 h-4" />
          </KshanButton>
        </form>
      </div>
    </div>
  );
};
