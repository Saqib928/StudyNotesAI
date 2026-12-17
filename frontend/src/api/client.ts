import { env } from '../config/env';
import { useAuthStore } from '../store/useAuthStore';
import { useQuotaStore } from '../store/useQuotaStore';
import { useWorkspaceStore } from '../store/useWorkspaceStore';
import type { ApiErrorDetail, ApiResponse } from '../types';

export class ApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details: Record<string, unknown>;
  public readonly requestId: string;

  constructor(status: number, detail: ApiErrorDetail) {
    super(detail.message);
    this.name = 'ApiError';
    this.status = status;
    this.code = detail.code;
    this.details = detail.details;
    this.requestId = detail.request_id;
  }
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  isFormData?: boolean;
  notifyOnCacheHit?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<ApiResponse<T>> {
  const { guestId, accessToken } = useAuthStore.getState();
  const headers = new Headers(options.headers);

  if (!options.isFormData) {
    headers.set('Content-Type', 'application/json');
  }
  if (guestId) {
    headers.set('X-User-Key', guestId);
  }
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }

  let body: BodyInit | undefined;
  if (options.body !== undefined) {
    body = options.isFormData ? (options.body as FormData) : JSON.stringify(options.body);
  }

  let res: Response;
  try {
    res = await fetch(`${env.apiBaseUrl}${path}`, {
      ...options,
      headers,
      body,
      credentials: 'include',
    });
  } catch {
    throw new ApiError(0, {
      code: 'NETWORK_ERROR',
      message: 'Could not reach StudyNote AI server. Check your connection or backend status.',
      details: {},
      request_id: 'client',
    });
  }

  const json = await res.json().catch(() => null);

  if (!res.ok || !json || json.success === false) {
    if (res.status === 401) {
      useAuthStore.getState().logout();
    }
    const errDetail: ApiErrorDetail = json?.error || {
      code: `HTTP_${res.status}`,
      message: res.statusText || 'Request failed.',
      details: {},
      request_id: 'unknown',
    };
    if (res.status === 429 && errDetail.code === 'DAILY_QUOTA_EXCEEDED') {
      const limit = Number(errDetail.details?.limit || env.defaultDailyLimit);
      useQuotaStore.getState().setQuota({
        used: limit,
        limit,
        remaining: 0,
        reset_at_utc: String(errDetail.details?.reset_at_utc || ''),
        percentage_remaining: 0,
      });
    }
    throw new ApiError(res.status, errDetail);
  }

  const envelope = json as ApiResponse<T>;
  if (envelope.meta?.quota) {
    useQuotaStore.getState().setQuota(envelope.meta.quota);
  }
  if (options.notifyOnCacheHit && envelope.meta?.cached) {
    useWorkspaceStore.getState().pushToast('info', 'Served from cache • 0 quota used');
  }
  return envelope;
}
