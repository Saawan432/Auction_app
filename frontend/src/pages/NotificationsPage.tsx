import React from 'react';
import { useHistory } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck } from 'lucide-react';
import { notificationsApi } from '@/services/api';
import { AppShell } from '@/layouts/AppShell';

export const NotificationsPage: React.FC = () => {
  const history = useHistory();
  const queryClient = useQueryClient();
  const notifQuery = useQuery({ queryKey: ['notifications'], queryFn: notificationsApi.list });

  const markAllMutation = useMutation({
    mutationFn: notificationsApi.markAllRead,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const markOneMutation = useMutation({
    mutationFn: notificationsApi.markRead,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Notifications</h1>
            <p className="text-sm text-slate-500">Outbid alerts, auction wins, and order updates.</p>
          </div>
          <button
            type="button"
            onClick={() => markAllMutation.mutate()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
          >
            <CheckCheck className="h-4 w-4" />
            Mark all read
          </button>
        </div>

        <div className="space-y-3">
          {notifQuery.data?.length === 0 && (
            <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500">
              No notifications yet.
            </div>
          )}
          {notifQuery.data?.map((n) => (
            <div
              key={n.id}
              onClick={() => {
                if (!n.is_read) markOneMutation.mutate(n.id);
                if (n.link) history.push(n.link);
              }}
              className={`cursor-pointer rounded-2xl border p-4 transition ${
                n.is_read
                  ? 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
                  : 'border-indigo-200 bg-indigo-50/60 dark:border-indigo-900 dark:bg-indigo-950/30'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <Bell className="mt-0.5 h-4 w-4 text-indigo-600" />
                  <div>
                    <p className="text-sm font-bold text-slate-900 dark:text-white">{n.title}</p>
                    <p className="mt-0.5 text-sm text-slate-600 dark:text-slate-300">{n.message}</p>
                    <p className="mt-1 text-xs text-slate-400">{new Date(n.created_at).toLocaleString()}</p>
                  </div>
                </div>
                {!n.is_read && <span className="h-2.5 w-2.5 rounded-full bg-indigo-600" />}
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
};
