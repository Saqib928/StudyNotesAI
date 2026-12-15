/** Runtime environment config validated from Vite env vars. */
export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') || 'http://localhost:8000/api/v1',
  appName: (import.meta.env.VITE_APP_NAME as string | undefined) || 'StudyNote AI',
  defaultDailyLimit: Number(import.meta.env.VITE_DEFAULT_DAILY_LIMIT || 40),
} as const;
