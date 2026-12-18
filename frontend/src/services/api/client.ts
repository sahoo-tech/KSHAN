import { useAuthStore } from '@/stores/authStore';
import type { ApiErrorBody, TokenPairResponse } from '@/types/api';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') || '';

export class KshanApiError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown>;
  requestId?: string | null;

  constructor(
    message: string,
    status: number,
    code = 'api_error',
    details: Record<string, unknown> = {},
    requestId?: string | null
  ) {
    super(message);
    this.name = 'KshanApiError';
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

export function buildApiUrl(path: string): string {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE}${normalized}`;
}

export function createIdempotencyKey(prefix = 'kshan'): string {
  return `${prefix}-${crypto.randomUUID()}`;
}

let refreshInFlight: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken, setSession, clearSession } = useAuthStore.getState();
  if (!refreshToken) return null;

  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const res = await fetch(buildApiUrl('/api/v1/auth/refresh'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          clearSession();
          return null;
        }
        const pair = (await res.json()) as TokenPairResponse;
        setSession(pair);
        return pair.access_token;
      } catch {
        return null;
      } finally {
        refreshInFlight = null;
      }
    })();
  }
  return refreshInFlight;
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  idempotencyKey?: string;
  skipAuth?: boolean;
  isMultipart?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    headers = {},
    signal,
    idempotencyKey,
    skipAuth = false,
    isMultipart = false,
  } = options;

  const makeHeaders = (token: string | null): HeadersInit => {
    const h: Record<string, string> = {
      'X-Request-ID': crypto.randomUUID(),
      ...headers,
    };
    if (!isMultipart && body !== undefined && !h['Content-Type']) {
      h['Content-Type'] = 'application/json';
    }
    if (idempotencyKey) {
      h['Idempotency-Key'] = idempotencyKey;
    }
    if (!skipAuth && token) {
      h['Authorization'] = `Bearer ${token}`;
    }
    return h;
  };

  const state = useAuthStore.getState();
  const payload =
    body === undefined ? undefined : isMultipart ? (body as BodyInit) : JSON.stringify(body);

  let response = await fetch(buildApiUrl(path), {
    method,
    headers: makeHeaders(state.accessToken),
    body: payload,
    signal,
  });

  if (response.status === 401 && !skipAuth && state.refreshToken) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      response = await fetch(buildApiUrl(path), {
        method,
        headers: makeHeaders(newToken),
        body: payload,
        signal,
      });
    }
  }

  if (!response.ok) {
    let parsed: ApiErrorBody | null = null;
    try {
      parsed = (await response.json()) as ApiErrorBody;
    } catch {
      // Non-JSON response
    }
    const err = parsed?.error;
    throw new KshanApiError(
      err?.message || `Request failed with status ${response.status}`,
      response.status,
      err?.code || 'http_error',
      err?.details || {},
      err?.request_id
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
