import { env } from '../config/env';
import type { ApiErrorDetail, ApiResponse } from '../models';
import { useAuthStore } from '../store/useAuthStore';
import { useQuotaStore } from '../store/useQuotaStore';
import { useWorkspaceStore } from '../store/useWorkspaceStore';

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

/** Attach guest/JWT identity headers shared by JSON and raw file downloads. */
export function buildAuthHeaders(extraHeaders?: HeadersInit, isFormData = false): Headers {
  const { guestId, accessToken } = useAuthStore.getState();
  const headers = new Headers(extraHeaders);
  if (!isFormData) {
    headers.set('Content-Type', 'application/json');
  }
  if (guestId) {
    headers.set('X-User-Key', guestId);
  }
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }
  return headers;
}

function handleErrorResponse(status: number, json: { error?: ApiErrorDetail } | null, statusText: string): never {
  if (status === 401) {
    useAuthStore.getState().logout();
  }
  const errDetail: ApiErrorDetail = json?.error || {
    code: `HTTP_${status}`,
    message: statusText || 'Request failed.',
    details: {},
    request_id: 'unknown',
  };
  if (status === 429 && errDetail.code === 'DAILY_QUOTA_EXCEEDED') {
    const limit = Number(errDetail.details?.limit || env.defaultDailyLimit);
    useQuotaStore.getState().setQuota({
      used: limit,
      limit,
      remaining: 0,
      reset_at_utc: String(errDetail.details?.reset_at_utc || ''),
      percentage_remaining: 0,
    });
  }
  throw new ApiError(status, errDetail);
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<ApiResponse<T>> {
  const headers = buildAuthHeaders(options.headers, options.isFormData);
  const body: BodyInit | undefined =
    options.body === undefined
      ? undefined
      : options.isFormData
        ? (options.body as FormData)
        : JSON.stringify(options.body);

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
    handleErrorResponse(res.status, json, res.statusText);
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
