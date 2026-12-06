import { create } from 'zustand';
import { User } from '@/types/api';

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  darkMode: boolean;
  recentlyViewedIds: string[];
  setAuth: (user: User, accessToken: string, refreshToken: string) => void;
  updateUser: (user: User) => void;
  clearAuth: () => void;
  toggleDarkMode: () => void;
  addRecentlyViewed: (auctionId: string) => void;
}

const STORAGE_KEY = 'aurelia_auth_v1';
const THEME_KEY = 'aurelia_theme_v1';
const RECENT_KEY = 'aurelia_recent_v1';

function loadInitialAuth(): { user: User | null; accessToken: string | null; refreshToken: string | null } {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { user: null, accessToken: null, refreshToken: null };
    return JSON.parse(raw);
  } catch {
    return { user: null, accessToken: null, refreshToken: null };
  }
}

function loadInitialTheme(): boolean {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    const isDark = saved === 'dark';
    if (isDark) document.body.classList.add('dark');
    return isDark;
  } catch {
    return false;
  }
}

function loadRecent(): string[] {
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

const initial = loadInitialAuth();

export const useAuthStore = create<AuthState>((set, get) => ({
  user: initial.user,
  accessToken: initial.accessToken,
  refreshToken: initial.refreshToken,
  darkMode: loadInitialTheme(),
  recentlyViewedIds: loadRecent(),

  setAuth: (user, accessToken, refreshToken) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ user, accessToken, refreshToken }));
    set({ user, accessToken, refreshToken });
  },

  updateUser: (user) => {
    const { accessToken, refreshToken } = get();
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ user, accessToken, refreshToken }));
    set({ user });
  },

  clearAuth: () => {
    localStorage.removeItem(STORAGE_KEY);
    set({ user: null, accessToken: null, refreshToken: null });
  },

  toggleDarkMode: () => {
    const next = !get().darkMode;
    if (next) {
      document.body.classList.add('dark');
      localStorage.setItem(THEME_KEY, 'dark');
    } else {
      document.body.classList.remove('dark');
      localStorage.setItem(THEME_KEY, 'light');
    }
    set({ darkMode: next });
  },

  addRecentlyViewed: (auctionId) => {
    const current = get().recentlyViewedIds.filter((id) => id !== auctionId);
    const next = [auctionId, ...current].slice(0, 8);
    localStorage.setItem(RECENT_KEY, JSON.stringify(next));
    set({ recentlyViewedIds: next });
  },
}));
