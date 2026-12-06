import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { IonHeader, IonToolbar, IonContent, IonPage } from '@ionic/react';
import {
  Bell,
  Gavel,
  Heart,
  Moon,
  Package,
  ShieldCheck,
  Store,
  Sun,
  User as UserIcon,
} from 'lucide-react';
import { useAuthStore } from '@/store/useAuthStore';

interface AppShellProps {
  title?: string;
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({ children }) => {
  const location = useLocation();
  const { user, darkMode, toggleDarkMode } = useAuthStore();

  const navItems = [
    { path: '/marketplace', label: 'Explore', icon: Gavel, show: true },
    { path: '/watchlist', label: 'Watchlist', icon: Heart, show: !!user },
    { path: '/orders', label: 'Orders & Bids', icon: Package, show: !!user },
    { path: '/seller', label: 'Seller Hub', icon: Store, show: user?.role === 'seller' || user?.role === 'admin' },
    { path: '/admin', label: 'Admin', icon: ShieldCheck, show: user?.role === 'admin' },
  ].filter((item) => item.show);

  return (
    <IonPage>
      <IonHeader className="shadow-none border-b border-slate-200 dark:border-slate-800">
        <IonToolbar>
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-2">
            <div className="flex items-center gap-6">
              <Link to="/marketplace" className="flex items-center gap-2 text-decoration-none">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
                  <Gavel className="h-5 w-5" />
                </div>
                <div className="leading-tight">
                  <span className="block text-base font-bold tracking-tight text-slate-900 dark:text-white">
                    Aurelia
                  </span>
                  <span className="block text-[10px] font-semibold uppercase tracking-widest text-indigo-600 dark:text-indigo-400">
                    Auctions
                  </span>
                </div>
              </Link>

              <nav className="hidden md:flex items-center gap-1">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const active = location.pathname.startsWith(item.path);
                  return (
                    <Link
                      key={item.path}
                      to={item.path}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                        active
                          ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300'
                          : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                      {item.label}
                    </Link>
                  );
                })}
              </nav>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={toggleDarkMode}
                aria-label="Toggle dark mode"
                className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>

              {user && (
                <Link
                  to="/notifications"
                  aria-label="Notifications"
                  className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  <Bell className="h-4 w-4" />
                </Link>
              )}

              {user ? (
                <Link
                  to="/profile"
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-800 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
                >
                  <UserIcon className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                  <span className="hidden sm:inline">{user.username}</span>
                  <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                    {user.role}
                  </span>
                </Link>
              ) : (
                <div className="flex items-center gap-2">
                  <Link
                    to="/login"
                    className="rounded-lg px-3 py-1.5 text-sm font-semibold text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    Sign In
                  </Link>
                  <Link
                    to="/register"
                    className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-sm font-semibold text-white hover:bg-indigo-700"
                  >
                    Join
                  </Link>
                </div>
              )}
            </div>
          </div>
        </IonToolbar>
      </IonHeader>

      <IonContent>
        <div className="mx-auto min-h-full max-w-7xl px-4 py-6 pb-24 md:pb-10">{children}</div>
      </IonContent>
    </IonPage>
  );
};
