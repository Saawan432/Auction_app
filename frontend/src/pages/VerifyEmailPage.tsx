import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { CheckCircle2, MailCheck } from 'lucide-react';
import { AppShell } from '@/layouts/AppShell';
import { authApi } from '@/services/api';
import { useAuthStore } from '@/store/useAuthStore';

export const VerifyEmailPage: React.FC = () => {
  const location = useLocation();
  const user = useAuthStore((s) => s.user);
  const updateUser = useAuthStore((s) => s.updateUser);
  const params = new URLSearchParams(location.search);
  const initialToken = params.get('token') || '';

  const [token, setToken] = useState(initialToken);
  const [status, setStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');
  const [message, setMessage] = useState('');

  const handleVerify = async (t: string) => {
    if (!t.trim()) return;
    setStatus('loading');
    setMessage('');
    try {
      const updatedUser = await authApi.verifyEmail(t.trim());
      if (user && user.id === updatedUser.id) {
        updateUser(updatedUser);
      }
      setStatus('success');
      setMessage('Your email address has been verified.');
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Verification failed. Check that your token is valid and not expired.';
      setStatus('error');
      setMessage(msg);
    }
  };

  useEffect(() => {
    if (initialToken) {
      handleVerify(initialToken);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialToken]);

  return (
    <AppShell>
      <div className="mx-auto max-w-md py-8">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400">
            {status === 'success' ? <CheckCircle2 className="h-6 w-6 text-emerald-600" /> : <MailCheck className="h-6 w-6" />}
          </div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Verify Email</h1>
          <p className="mt-1 text-sm text-slate-500">
            Enter the verification token sent to your email (check backend console logs in local dev).
          </p>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleVerify(token);
            }}
            className="mt-6 space-y-4"
          >
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Verification Token</label>
              <input
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Paste verification token"
                className="w-full rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>

            {status === 'success' && (
              <div className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
                {message}
              </div>
            )}
            {status === 'error' && (
              <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
                {message}
              </div>
            )}

            <button
              type="submit"
              disabled={status === 'loading' || !token.trim()}
              className="w-full rounded-xl bg-indigo-600 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {status === 'loading' ? 'Verifying...' : 'Verify Email'}
            </button>
          </form>

          <div className="mt-6 flex justify-between text-sm">
            <Link to="/marketplace" className="font-semibold text-indigo-600 hover:underline">
              Back to Marketplace
            </Link>
            <Link to="/login" className="text-slate-500 hover:underline">
              Sign In
            </Link>
          </div>
        </div>
      </div>
    </AppShell>
  );
};
