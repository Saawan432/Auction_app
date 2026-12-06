import React from 'react';
import { useHistory } from 'react-router-dom';
import { Heart, MapPin, Gavel } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AuctionSummary } from '@/types/api';
import { formatCurrency } from '@/utils/format';
import { CountdownBadge } from './CountdownBadge';
import { marketplaceApi } from '@/services/api';
import { useAuthStore } from '@/store/useAuthStore';

interface AuctionCardProps {
  auction: AuctionSummary;
}

export const AuctionCard: React.FC<AuctionCardProps> = ({ auction }) => {
  const history = useHistory();
  const queryClient = useQueryClient();
  const user = useAuthStore((s) => s.user);
  const primaryImg =
    auction.listing.images.find((i) => i.is_primary)?.url ||
    auction.listing.images[0]?.url ||
    'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800&auto=format&fit=crop';

  const watchMutation = useMutation({
    mutationFn: () => (auction.is_watched ? marketplaceApi.unwatch(auction.id) : marketplaceApi.watch(auction.id)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auctions'] });
      queryClient.invalidateQueries({ queryKey: ['watchlist'] });
    },
  });

  const handleWatch = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!user) {
      history.push('/login');
      return;
    }
    watchMutation.mutate();
  };

  return (
    <div
      onClick={() => history.push(`/auctions/${auction.id}`)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === 'Enter' && history.push(`/auctions/${auction.id}`)}
      className="group cursor-pointer overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-slate-100 dark:bg-slate-800">
        <img
          src={primaryImg}
          alt={auction.listing.title}
          className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
          loading="lazy"
        />
        <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
          <CountdownBadge
            endsAt={auction.ends_at}
            startsAt={auction.starts_at}
            status={auction.status}
            serverTime={auction.server_time}
          />
          {auction.listing.is_demo && (
            <span className="rounded-full bg-slate-900/75 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-white backdrop-blur-sm">
              Demo
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={handleWatch}
          aria-label={auction.is_watched ? 'Remove from watchlist' : 'Add to watchlist'}
          className="absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-full bg-white/90 text-slate-700 shadow-sm backdrop-blur-sm transition hover:bg-white dark:bg-slate-900/90 dark:text-slate-200"
        >
          <Heart className={`h-4 w-4 ${auction.is_watched ? 'fill-rose-500 text-rose-500' : ''}`} />
        </button>
      </div>

      <div className="p-4">
        <div className="mb-1 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
          <span className="font-medium text-indigo-600 dark:text-indigo-400">
            {auction.listing.category?.name || 'Marketplace'}
          </span>
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3 w-3" />
            {auction.listing.location}
          </span>
        </div>

        <h3 className="mb-3 line-clamp-2 min-h-[2.75rem] text-base font-semibold text-slate-900 dark:text-slate-100">
          {auction.listing.title}
        </h3>

        <div className="flex items-end justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
              {auction.bid_count > 0 ? 'Current Bid' : 'Starting Bid'}
            </p>
            <p className="text-lg font-bold text-slate-900 dark:text-white tabular-nums">
              {formatCurrency(auction.current_price)}
            </p>
          </div>
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300">
            <Gavel className="h-3.5 w-3.5 text-indigo-500" />
            <span>{auction.bid_count} {auction.bid_count === 1 ? 'bid' : 'bids'}</span>
          </div>
        </div>
      </div>
    </div>
  );
};
