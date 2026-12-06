import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck, AlertTriangle, Users, FileText } from 'lucide-react';
import { adminApi } from '@/services/api';
import { AppShell } from '@/layouts/AppShell';
import { formatCurrency } from '@/utils/format';

export const AdminDashboardPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<'moderation' | 'users' | 'risk' | 'reports' | 'audit'>('moderation');

  const statsQuery = useQuery({ queryKey: ['admin-stats'], queryFn: adminApi.getStats });
  const modQuery = useQuery({ queryKey: ['admin-mod'], queryFn: adminApi.getModerationQueue });
  const usersQuery = useQuery({ queryKey: ['admin-users'], queryFn: adminApi.getUsers });
  const riskQuery = useQuery({ queryKey: ['admin-risk'], queryFn: adminApi.getRiskSignals });
  const reportsQuery = useQuery({ queryKey: ['admin-reports'], queryFn: adminApi.getReports });
  const auditQuery = useQuery({ queryKey: ['admin-audit'], queryFn: adminApi.getAuditLogs });

  const modMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: 'approved' | 'rejected' }) =>
      adminApi.moderateListing(id, decision, `Reviewed by admin (${decision})`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-mod'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
    },
  });

  const userMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => adminApi.updateUser(id, { status }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin-users'] }),
  });

  const riskMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: 'reviewed_safe' | 'escalated' }) =>
      adminApi.reviewRiskSignal(id, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-risk'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
    },
  });

  const reportMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: 'resolved' | 'dismissed' }) =>
      adminApi.resolveReport(id, status, `Marked ${status} by admin`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin-reports'] });
      queryClient.invalidateQueries({ queryKey: ['admin-stats'] });
    },
  });

  const stats = statsQuery.data;

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Platform Administration</h1>
          <p className="text-sm text-slate-500">Moderation, user governance, AI risk signal review, and audit logs.</p>
        </div>

        {stats && (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <p className="text-xs text-slate-500">Total Users</p>
              <p className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{stats.total_users}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <p className="text-xs text-slate-500">Live Auctions</p>
              <p className="mt-1 text-2xl font-bold text-emerald-600">{stats.live_auctions}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <p className="text-xs text-slate-500">Pending Review</p>
              <p className="mt-1 text-2xl font-bold text-amber-600">{stats.pending_moderation}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <p className="text-xs text-slate-500">Flagged Risk Signals</p>
              <p className="mt-1 text-2xl font-bold text-rose-600">{stats.flagged_risk_signals}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <p className="text-xs text-slate-500">Total GMV</p>
              <p className="mt-1 text-2xl font-bold text-indigo-600">{formatCurrency(stats.gmv_total)}</p>
            </div>
          </div>
        )}

        <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
          {[
            { key: 'moderation', label: 'Moderation', icon: ShieldCheck },
            { key: 'users', label: 'Users', icon: Users },
            { key: 'risk', label: 'AI Risk Signals', icon: AlertTriangle },
            { key: 'reports', label: 'Reports', icon: FileText },
            { key: 'audit', label: 'Audit Logs', icon: FileText },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key as typeof tab)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold ${
                  tab === t.key ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                <Icon className="h-4 w-4" />
                {t.label}
              </button>
            );
          })}
        </div>

        {tab === 'moderation' && (
          <div className="space-y-3">
            {modQuery.data?.length === 0 && (
              <p className="text-sm text-slate-500">No listings pending moderation.</p>
            )}
            {modQuery.data?.map((a) => (
              <div key={a.id} className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div>
                  <p className="font-bold text-slate-900 dark:text-white">{a.listing.title}</p>
                  <p className="text-xs text-slate-500">Seller: {a.listing.seller?.username}</p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => modMutation.mutate({ id: a.listing_id, decision: 'approved' })}
                    className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => modMutation.mutate({ id: a.listing_id, decision: 'rejected' })}
                    className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === 'users' && (
          <div className="space-y-2">
            {usersQuery.data?.map((u) => (
              <div key={u.id} className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div>
                  <p className="font-bold text-slate-900 dark:text-white">
                    {u.full_name} <span className="text-xs font-normal text-slate-500">(@{u.username})</span>
                  </p>
                  <p className="text-xs text-slate-500">
                    {u.email} • Role: <span className="uppercase font-semibold">{u.role}</span> • Status: {u.status}
                  </p>
                </div>
                {u.role !== 'admin' && (
                  <button
                    type="button"
                    onClick={() =>
                      userMutation.mutate({
                        id: u.id,
                        status: u.status === 'active' ? 'suspended' : 'active',
                      })
                    }
                    className={`rounded-xl px-3 py-1.5 text-xs font-semibold text-white ${
                      u.status === 'active' ? 'bg-rose-600' : 'bg-emerald-600'
                    }`}
                  >
                    {u.status === 'active' ? 'Suspend' : 'Reactivate'}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {tab === 'risk' && (
          <div className="space-y-3">
            {riskQuery.data?.length === 0 && <p className="text-sm text-slate-500">No risk signals flagged.</p>}
            {riskQuery.data?.map((r) => (
              <div key={String(r.id)} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-bold text-rose-600">
                    {String(r.signal_type)} (Score: {String(r.risk_score)})
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold uppercase dark:bg-slate-800">
                    {String(r.status)}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{String(r.explanation)}</p>
                {r.status === 'flagged' && (
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      onClick={() => riskMutation.mutate({ id: String(r.id), status: 'reviewed_safe' })}
                      className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      Mark Safe
                    </button>
                    <button
                      type="button"
                      onClick={() => riskMutation.mutate({ id: String(r.id), status: 'escalated' })}
                      className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      Escalate
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {tab === 'reports' && (
          <div className="space-y-3">
            {reportsQuery.data?.length === 0 && <p className="text-sm text-slate-500">No user reports.</p>}
            {reportsQuery.data?.map((rep) => (
              <div key={String(rep.id)} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-bold text-slate-900 dark:text-white">{String(rep.reason)}</p>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold uppercase dark:bg-slate-800">
                    {String(rep.status)}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">{String(rep.details)}</p>
                {rep.status === 'open' && (
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      onClick={() => reportMutation.mutate({ id: String(rep.id), status: 'resolved' })}
                      className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      Resolve
                    </button>
                    <button
                      type="button"
                      onClick={() => reportMutation.mutate({ id: String(rep.id), status: 'dismissed' })}
                      className="rounded-xl bg-slate-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      Dismiss
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {tab === 'audit' && (
          <div className="space-y-2">
            {auditQuery.data?.map((log) => (
              <div key={String(log.id)} className="rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
                <span className="font-mono font-bold text-indigo-600">{String(log.action)}</span> •{' '}
                <span>{String(log.target_type)}:{String(log.target_id).slice(0, 8)}</span> •{' '}
                <span className="text-slate-400">{new Date(String(log.created_at)).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
};
