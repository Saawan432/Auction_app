import React, { useEffect, useState } from 'react';
import { Clock } from 'lucide-react';
import { formatTimeRemaining } from '@/utils/format';

interface CountdownBadgeProps {
  endsAt: string;
  startsAt?: string;
  status: string;
  serverTime?: string;
}

export const CountdownBadge: React.FC<CountdownBadgeProps> = ({ endsAt, startsAt, status, serverTime }) => {
  const serverOffsetMs = serverTime ? new Date(serverTime).getTime() - Date.now() : 0;
  const target = status === 'scheduled' && startsAt ? startsAt : endsAt;

  const [remaining, setRemaining] = useState(() => formatTimeRemaining(target, serverOffsetMs));

  useEffect(() => {
    setRemaining(formatTimeRemaining(target, serverOffsetMs));
    const timer = window.setInterval(() => {
      setRemaining(formatTimeRemaining(target, serverOffsetMs));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [target, serverOffsetMs]);

  if (status === 'sold' || status === 'ended' || status === 'unsold' || status === 'cancelled') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
        {status.toUpperCase()}
      </span>
    );
  }

  if (status === 'scheduled') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 tabular-nums">
        <Clock className="h-3 w-3" />
        Starts in {remaining.label}
      </span>
    );
  }

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold tabular-nums ${
        remaining.isUrgent
          ? 'bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300'
          : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
      }`}
    >
      <Clock className="h-3 w-3" />
      {remaining.label}
    </span>
  );
};
