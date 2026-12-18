import React, { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Loader2, RefreshCw, WifiOff } from 'lucide-react';
import { buildApiUrl } from '@/services/api/client';

type BackendStatus = 'IDLE' | 'WAKING' | 'READY' | 'ERROR';

const KEEP_ALIVE_INTERVAL_MS = 4 * 60 * 1000; // 4 minutes keeps Render Free tier awake (sleeps at 15 min)
const WAKE_RETRY_MS = 4_000;
const SLOW_WAKE_THRESHOLD_MS = 1_200;
const MAX_WAKE_ATTEMPTS = 18; // ~72s for cold start

export const BackendKeepAliveBanner: React.FC = () => {
  const [status, setStatus] = useState<BackendStatus>('IDLE');
  const [attempt, setAttempt] = useState(0);
  const statusRef = useRef<BackendStatus>('IDLE');
  const retryTimerRef = useRef<number | null>(null);
  const hideTimerRef = useRef<number | null>(null);
  const mountedRef = useRef(true);

  const updateStatus = (next: BackendStatus) => {
    statusRef.current = next;
    if (mountedRef.current) setStatus(next);
  };

  const clearTimers = () => {
    if (retryTimerRef.current) {
      window.clearTimeout(retryTimerRef.current);
      retryTimerRef.current = null;
    }
    if (hideTimerRef.current) {
      window.clearTimeout(hideTimerRef.current);
      hideTimerRef.current = null;
    }
  };

  const pingHealth = useCallback(async (currentAttempt = 1) => {
    if (!mountedRef.current) return;

    let slowTimer: number | null = window.setTimeout(() => {
      if (mountedRef.current && statusRef.current === 'IDLE') {
        setAttempt(currentAttempt);
        updateStatus('WAKING');
      }
    }, SLOW_WAKE_THRESHOLD_MS);

    try {
      const controller = new AbortController();
      const timeoutId = window.setTimeout(() => controller.abort(), 8_000);
      const res = await fetch(buildApiUrl('/health'), {
        method: 'GET',
        cache: 'no-store',
        signal: controller.signal,
      });
      window.clearTimeout(timeoutId);
      if (slowTimer) {
        window.clearTimeout(slowTimer);
        slowTimer = null;
      }

      if (res.ok) {
        const wasWaiting = statusRef.current === 'WAKING' || statusRef.current === 'ERROR';
        setAttempt(0);
        if (wasWaiting) {
          updateStatus('READY');
          hideTimerRef.current = window.setTimeout(() => {
            updateStatus('IDLE');
          }, 3_500);
        } else {
          updateStatus('IDLE');
        }
        return;
      }
      throw new Error(`HTTP ${res.status}`);
    } catch {
      if (slowTimer) {
        window.clearTimeout(slowTimer);
        slowTimer = null;
      }
      if (!mountedRef.current) return;

      if (currentAttempt < MAX_WAKE_ATTEMPTS) {
        setAttempt(currentAttempt);
        updateStatus('WAKING');
        retryTimerRef.current = window.setTimeout(() => {
          pingHealth(currentAttempt + 1);
        }, WAKE_RETRY_MS);
      } else {
        setAttempt(currentAttempt);
        updateStatus('ERROR');
      }
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    pingHealth(1);

    const keepAliveId = window.setInterval(() => {
      if (!document.hidden && statusRef.current !== 'WAKING') {
        pingHealth(1);
      }
    }, KEEP_ALIVE_INTERVAL_MS);

    const onVisibilityChange = () => {
      if (!document.hidden && statusRef.current !== 'WAKING') {
        pingHealth(1);
      }
    };
    document.addEventListener('visibilitychange', onVisibilityChange);

    return () => {
      mountedRef.current = false;
      clearTimers();
      window.clearInterval(keepAliveId);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [pingHealth]);

  if (status === 'IDLE') return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 max-w-sm w-[calc(100%-2rem)] sm:w-auto bg-[#FAF8F3] border border-[#20211F]/25 shadow-[6px_6px_0px_rgba(32,33,31,0.12)] p-3.5 text-xs"
    >
      {status === 'WAKING' && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 font-semibold text-[#20211F]">
            <Loader2 className="w-4 h-4 animate-spin text-[#526B91] shrink-0" />
            <span>Backend is starting, please wait…</span>
          </div>
          <p className="text-[11px] text-[#30312E]/75">
            Waking up server (attempt {attempt}/{MAX_WAKE_ATTEMPTS}).
          </p>
          <div className="w-full h-1 bg-[#EAE5D9] overflow-hidden">
            <div
              className="h-full bg-[#526B91] transition-all duration-500"
              style={{ width: `${Math.min(95, Math.max(12, Math.round((attempt / MAX_WAKE_ATTEMPTS) * 100)))}%` }}
            />
          </div>
        </div>
      )}

      {status === 'READY' && (
        <div className="flex items-center gap-2 font-semibold text-[#2F3A26]">
          <CheckCircle2 className="w-4 h-4 text-[#4F6842] shrink-0" />
          <span>Backend connected and ready.</span>
        </div>
      )}

      {status === 'ERROR' && (
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-[#8B3E1E] font-medium">
            <WifiOff className="w-4 h-4 shrink-0" />
            <span>Backend is still waking up or unreachable.</span>
          </div>
          <button
            type="button"
            onClick={() => {
              clearTimers();
              pingHealth(1);
            }}
            className="inline-flex items-center gap-1 px-2.5 py-1 bg-[#20211F] text-[#F3F0E8] text-[11px] font-medium cursor-pointer shrink-0"
          >
            <RefreshCw className="w-3 h-3" /> Retry
          </button>
        </div>
      )}
    </div>
  );
};
