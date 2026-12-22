import { useEffect } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { authApi, quotaApi } from '../services/authService';
import { ApiError } from '../services/client';
import { useAuthStore } from '../store/useAuthStore';
import { useQuotaStore } from '../store/useQuotaStore';
import { useWorkspaceStore } from '../store/useWorkspaceStore';

export function useHydrateSession() {
  const setProfile = useAuthStore((s) => s.setProfile);
  const setQuota = useQuotaStore((s) => s.setQuota);

  const meQuery = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: async () => {
      const res = await authApi.getMe();
      setProfile(res.data);
      if (res.meta.quota) setQuota(res.meta.quota);
      return res.data;
    },
    retry: 1,
    staleTime: 60_000,
  });

  // Refresh quota when returning to browser tab so progress bar stays accurate across windows.
  useEffect(() => {
    const onFocus = () => {
      quotaApi.getQuota().catch(() => null);
    };
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, []);

  return meQuery;
}

export function useAuthActions() {
  const queryClient = useQueryClient();
  const setSession = useAuthStore((s) => s.setSession);
  const logoutStore = useAuthStore((s) => s.logout);
  const setAuthModalOpen = useWorkspaceStore((s) => s.setAuthModalOpen);
  const pushToast = useWorkspaceStore((s) => s.pushToast);

  const loginMutation = useMutation({
    mutationFn: ({ username, password }: { username: string; password: string }) =>
      authApi.login(username, password),
    onSuccess: (res) => {
      setSession(res.data.access_token, res.data.profile);
      setAuthModalOpen(false);
      queryClient.invalidateQueries();
      pushToast(
        'success',
        res.data.migrated_sources > 0
          ? `Signed in & linked ${res.data.migrated_sources} lecture(s).`
          : `Welcome back, ${res.data.profile.display_label}.`,
      );
    },
    onError: (err) => {
      pushToast('error', err instanceof ApiError ? err.message : 'Sign in failed.');
    },
  });

  const registerMutation = useMutation({
    mutationFn: ({ username, password }: { username: string; password: string }) =>
      authApi.register(username, password),
    onSuccess: (res) => {
      setSession(res.data.access_token, res.data.profile);
      setAuthModalOpen(false);
      queryClient.invalidateQueries();
      pushToast('success', `Account saved! Welcome, ${res.data.profile.display_label}.`);
    },
    onError: (err) => {
      pushToast('error', err instanceof ApiError ? err.message : 'Could not create account.');
    },
  });

  const logout = () => {
    logoutStore();
    queryClient.invalidateQueries();
    pushToast('info', 'Signed out. Switched back to guest session.');
  };

  return { loginMutation, registerMutation, logout };
}
