import { apiRequest } from './client';
import type { AuthTokenResponse, CachedUserProfile, QuotaInfo } from '../models';

export const authApi = {
  getMe: () => apiRequest<CachedUserProfile>('/auth/me'),
  register: (username: string, password: string) =>
    apiRequest<AuthTokenResponse>('/auth/register', { method: 'POST', body: { username, password } }),
  login: (username: string, password: string) =>
    apiRequest<AuthTokenResponse>('/auth/login', { method: 'POST', body: { username, password } }),
};

export const quotaApi = {
  getQuota: () => apiRequest<QuotaInfo>('/quota'),
};
