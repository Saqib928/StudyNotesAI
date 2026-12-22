import { create } from 'zustand';
import { STORAGE_KEYS } from '../config/constants';
import type { CachedUserProfile } from '../models';

type ThemeMode = 'light' | 'dark';

function readStored(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStored(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
}

function applyThemeClass(theme: ThemeMode): void {
  document.documentElement.classList.toggle('dark', theme === 'dark');
}

const initialTheme: ThemeMode = readStored(STORAGE_KEYS.THEME) === 'dark' ? 'dark' : 'light';
applyThemeClass(initialTheme);

interface AuthState {
  guestId: string | null;
  accessToken: string | null;
  profile: CachedUserProfile | null;
  theme: ThemeMode;
  setGuestId: (id: string) => void;
  setSession: (token: string, profile: CachedUserProfile) => void;
  setProfile: (profile: CachedUserProfile) => void;
  logout: () => void;
  toggleTheme: () => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  guestId: readStored(STORAGE_KEYS.GUEST_ID),
  accessToken: readStored(STORAGE_KEYS.ACCESS_TOKEN),
  profile: null,
  theme: initialTheme,

  setGuestId: (id) => {
    writeStored(STORAGE_KEYS.GUEST_ID, id);
    set({ guestId: id });
  },

  setSession: (token, profile) => {
    writeStored(STORAGE_KEYS.ACCESS_TOKEN, token);
    if (profile.is_guest) writeStored(STORAGE_KEYS.GUEST_ID, profile.user_key);
    set({ accessToken: token, profile });
  },

  setProfile: (profile) => {
    if (profile.is_guest) {
      writeStored(STORAGE_KEYS.GUEST_ID, profile.user_key);
      set({ guestId: profile.user_key, profile });
    } else {
      set({ profile });
    }
  },

  logout: () => {
    writeStored(STORAGE_KEYS.ACCESS_TOKEN, null);
    set({ accessToken: null, profile: null });
  },

  toggleTheme: () => {
    const next: ThemeMode = get().theme === 'dark' ? 'light' : 'dark';
    applyThemeClass(next);
    writeStored(STORAGE_KEYS.THEME, next);
    set({ theme: next });
  },
}));
