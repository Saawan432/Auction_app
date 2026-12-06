import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Search, Sparkles, SlidersHorizontal, RefreshCw, Gavel } from 'lucide-react';
import { marketplaceApi } from '@/services/api';
import { AppShell } from '@/layouts/AppShell';
import { AuctionCard } from '@/components/AuctionCard';
import { AISearchModal } from '@/components/AISearchModal';
import { useMarketplaceWebSocket } from '@/hooks/useLiveSockets';

const STATUS_TABS = [
  { key: 'live', label: 'Live Now' },
  { key: 'ending_soon', label: 'Ending Soon' },
  { key: 'upcoming', label: 'Upcoming' },
  { key: 'ended', label: 'Completed' },
];

export const HomePage: React.FC = () => {
  useMarketplaceWebSocket();
  const [searchInput, setSearchInput] = useState('');
  const [appliedQuery, setAppliedQuery] = useState('');
  const [category, setCategory] = useState('');
  const [statusFilter, setStatusFilter] = useState('live');
  const [sort, setSort] = useState('ending_soon');
  const [page, setPage] = useState(1);
  const [aiOpen, setAiOpen] = useState(false);

  const categoriesQuery = useQuery({
    queryKey: ['categories'],
    queryFn: marketplaceApi.getCategories,
  });

  const auctionsQuery = useQuery({
    queryKey: ['auctions', { q: appliedQuery, category, status: statusFilter, sort, page }],
    queryFn: () =>
      marketplaceApi.getAuctions({
        q: appliedQuery || undefined,
        category: category || undefined,
        status: statusFilter,
        sort,
        page,
        page_size: 12,
      }),
    refetchInterval: 30000,
  });

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedQuery(searchInput.trim());
  };

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Hero / Search Header */}
        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-8">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-2 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                <Gavel className="h-3.5 w-3.5" />
                Real-Time Server-Authoritative Auctions
              </div>
              <h1 className="text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                Curated Auctions Across Tech, Timepieces & Collectibles
              </h1>
              <p className="text-sm text-slate-600 dark:text-slate-400">
                Live WebSocket bidding, anti-sniping protection, verified seller listings, and AI-powered discovery.
              </p>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row">
              <button
                type="button"
                onClick={() => setAiOpen(true)}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
              >
                <Sparkles className="h-4 w-4" />
                Ask AI Auction Assistant
              </button>
            </div>
          </div>

          <form onSubmit={handleSearchSubmit} className="mt-6 flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search laptops, watches, cameras, keywords..."
                className="w-full rounded-xl border border-slate-300 bg-slate-50 py-2.5 pl-10 pr-4 text-sm text-slate-900 outline-none focus:border-indigo-500 focus:bg-white dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>

            <div className="flex items-center gap-2">
              <SlidersHorizontal className="h-4 w-4 text-slate-400" />
              <select
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value);
                  setPage(1);
                }}
                aria-label="Sort auctions"
                className="rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm font-medium text-slate-700 outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                <option value="ending_soon">Ending Soonest</option>
                <option value="newest">Newest Listed</option>
                <option value="popular">Most Popular</option>
                <option value="price_asc">Price: Low to High</option>
                <option value="price_desc">Price: High to Low</option>
              </select>

              <button
                type="submit"
                className="rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 dark:bg-slate-100 dark:text-slate-900"
              >
                Filter
              </button>
            </div>
          </form>

          {/* Category Chips */}
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                setCategory('');
                setPage(1);
              }}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                category === ''
                  ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-900'
                  : 'bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              All Categories
            </button>
            {categoriesQuery.data?.map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => {
                  setCategory(cat.slug);
                  setPage(1);
                }}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  category === cat.slug
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300'
                }`}
              >
                {cat.name}
              </button>
            ))}
          </div>
        </section>

        {/* Status Tabs */}
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          <div className="flex gap-2 overflow-x-auto pb-2">
            {STATUS_TABS.map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => {
                  setStatusFilter(tab.key);
                  setPage(1);
                }}
                className={`whitespace-nowrap rounded-lg px-4 py-2 text-sm font-semibold transition ${
                  statusFilter === tab.key
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
          {auctionsQuery.data && (
            <span className="hidden text-xs font-medium text-slate-500 sm:inline">
              {auctionsQuery.data.total} listing(s)
            </span>
          )}
        </div>

        {/* Loading Skeletons */}
        {auctionsQuery.isLoading && (
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <div
                key={n}
                className="h-80 animate-pulse rounded-2xl border border-slate-200 bg-slate-100 dark:border-slate-800 dark:bg-slate-800/60"
              />
            ))}
          </div>
        )}

        {/* Error State */}
        {auctionsQuery.isError && (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center dark:border-rose-900 dark:bg-rose-950/30">
            <p className="text-sm font-medium text-rose-700 dark:text-rose-300">
              Unable to load marketplace auctions. Make sure the FastAPI backend is running.
            </p>
            <button
              type="button"
              onClick={() => auctionsQuery.refetch()}
              className="mt-3 inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </button>
          </div>
        )}

        {/* Empty State */}
        {auctionsQuery.data && auctionsQuery.data.items.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-300 p-12 text-center dark:border-slate-700">
            <p className="text-base font-semibold text-slate-700 dark:text-slate-300">No auctions match your filters</p>
            <p className="mt-1 text-sm text-slate-500">Try clearing your search or switching status tabs.</p>
            <button
              type="button"
              onClick={() => {
                setSearchInput('');
                setAppliedQuery('');
                setCategory('');
                setStatusFilter('live');
              }}
              className="mt-4 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
            >
              Reset Filters
            </button>
          </div>
        )}

        {/* Auction Grid */}
        {auctionsQuery.data && auctionsQuery.data.items.length > 0 && (
          <>
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {auctionsQuery.data.items.map((auction) => (
                <AuctionCard key={auction.id} auction={auction} />
              ))}
            </div>

            {auctionsQuery.data.total > auctionsQuery.data.page_size && (
              <div className="flex items-center justify-center gap-3 pt-4">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold disabled:opacity-40 dark:border-slate-700"
                >
                  Previous
                </button>
                <span className="text-sm text-slate-600 dark:text-slate-400">Page {page}</span>
                <button
                  type="button"
                  disabled={page * auctionsQuery.data.page_size >= auctionsQuery.data.total}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold disabled:opacity-40 dark:border-slate-700"
                >
                  Next
                </button>
              </div>
            )}
          </>
        )}
      </div>

      <AISearchModal isOpen={aiOpen} onClose={() => setAiOpen(false)} />
    </AppShell>
  );
};
