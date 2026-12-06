import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { marketplaceApi } from '@/services/api';
import { AppShell } from '@/layouts/AppShell';
import { AuctionCard } from '@/components/AuctionCard';
import { useAuthStore } from '@/store/useAuthStore';

export const WatchlistPage: React.FC = () => {
  const recentlyViewedIds = useAuthStore((s) => s.recentlyViewedIds);
  const watchlistQuery = useQuery({
    queryKey: ['watchlist'],
    queryFn: marketplaceApi.getWatchlist,
  });

  const allAuctionsQuery = useQuery({
    queryKey: ['auctions', 'recent-lookup'],
    queryFn: () => marketplaceApi.getAuctions({ status: 'all', page_size: 50 }),
    enabled: recentlyViewedIds.length > 0,
  });

  const recentlyViewed = (allAuctionsQuery.data?.items || []).filter((a) => recentlyViewedIds.includes(a.id));

  return (
    <AppShell>
      <div className="space-y-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Your Watchlist</h1>
          <p className="text-sm text-slate-500">Track live auctions and receive outbid or closing alerts.</p>
        </div>

        {watchlistQuery.isLoading ? (
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-72 animate-pulse rounded-2xl bg-slate-100 dark:bg-slate-800" />
            ))}
          </div>
        ) : watchlistQuery.data && watchlistQuery.data.length > 0 ? (
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {watchlistQuery.data.map((auction) => (
              <AuctionCard key={auction.id} auction={auction} />
            ))}
          </div>
        ) : (
          <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
            Your watchlist is empty. Tap the heart icon on any auction to follow it.
          </div>
        )}

        {recentlyViewed.length > 0 && (
          <div className="space-y-4">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">Recently Viewed</h2>
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {recentlyViewed.map((auction) => (
                <AuctionCard key={auction.id} auction={auction} />
              ))}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
};
