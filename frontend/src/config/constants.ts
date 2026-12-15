export const STORAGE_KEYS = {
  GUEST_ID: 'studynote_guest_id',
  ACCESS_TOKEN: 'studynote_access_token',
  THEME: 'studynote_theme',
  QUOTA_SNAPSHOT: 'studynote_quota_snapshot',
} as const;

export const ROUTES = {
  WORKSPACE: '/',
  LIBRARY: '/library',
  REVIEW: '/review',
} as const;

export const QUOTA_CHANNEL = 'studynote-quota-sync';
