import React, { useEffect, useState } from 'react';
import { useParams, useHistory } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { IonAlert } from '@ionic/react';
import {
  ArrowLeft,
  CheckCircle2,
  Flag,
  Gavel,
  Heart,
  MapPin,
  Radio,
  ShieldAlert,
  User as UserIcon,
} from 'lucide-react';
import { marketplaceApi } from '@/services/api';
import { AppShell } from '@/layouts/AppShell';
import { CountdownBadge } from '@/components/CountdownBadge';
import { useAuctionWebSocket } from '@/hooks/useAuctionWebSocket';
import { useAuthStore } from '@/store/useAuthStore';
import { formatCurrency } from '@/utils/format';

export const AuctionDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const history = useHistory();
  const queryClient = useQueryClient();
  const { user, addRecentlyViewed } = useAuthStore();

  const [selectedImageIdx, setSelectedImageIdx] = useState(0);
  const [bidAmount, setBidAmount] = useState('');
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [bidError, setBidError] = useState('');
  const [bidSuccess, setBidSuccess] = useState('');
  const [reportOpen, setReportOpen] = useState(false);

  const { connected, antiSnipeNotice } = useAuctionWebSocket(id);

  const detailQuery = useQuery({
    queryKey: ['auction', id],
    queryFn: () => marketplaceApi.getAuctionDetail(id),
    enabled: !!id,
  });

  useEffect(() => {
    if (id) addRecentlyViewed(id);
  }, [id, addRecentlyViewed]);

  useEffect(() => {
    if (detailQuery.data) {
      setBidAmount(String(detailQuery.data.next_minimum_bid));
    }
  }, [detailQuery.data?.next_minimum_bid]);

  const bidMutation = useMutation({
    mutationFn: (amount: number) => {
      const idempotencyKey = `${id}-${user?.id}-${amount}-${Date.now()}`;
      return marketplaceApi.placeBid(id, amount, idempotencyKey);
    },
    onSuccess: () => {
      setBidError('');
      setBidSuccess('Your bid was accepted by the server!');
      queryClient.invalidateQueries({ queryKey: ['auction', id] });
      window.setTimeout(() => setBidSuccess(''), 4000);
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Bid could not be placed. Please check the minimum bid.';
      setBidError(msg);
    },
  });

  const watchMutation = useMutation({
    mutationFn: () =>
      detailQuery.data?.is_watched ? marketplaceApi.unwatch(id) : marketplaceApi.watch(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auction', id] });
      queryClient.invalidateQueries({ queryKey: ['watchlist'] });
    },
  });

  const [reportNotice, setReportNotice] = useState('');
  const reportMutation = useMutation({
    mutationFn: ({ reason, details }: { reason: string; details: string }) =>
      marketplaceApi.reportAuction({ auction_id: id, reason, details }),
    onSuccess: () => {
      setReportNotice('Report submitted for administrator review.');
      window.setTimeout(() => setReportNotice(''), 5000);
    },
    onError: () => {
      setReportNotice('Failed to submit report. Please try again.');
      window.setTimeout(() => setReportNotice(''), 5000);
    },
  });

  const auction = detailQuery.data;

  const handleBidSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setBidError('');
    if (!user) {
      history.push('/login');
      return;
    }
    const parsed = parseFloat(bidAmount);
    if (Number.isNaN(parsed) || (auction && parsed < auction.next_minimum_bid)) {
      setBidError(`Minimum next bid is ${formatCurrency(auction?.next_minimum_bid || 0)}`);
      return;
    }
    setConfirmOpen(true);
  };

  if (detailQuery.isLoading) {
    return (
      <AppShell>
        <div className="h-96 animate-pulse rounded-2xl bg-slate-100 dark:bg-slate-800" />
      </AppShell>
    );
  }

  if (detailQuery.isError || !auction) {
    return (
      <AppShell>
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-8 text-center dark:border-rose-900 dark:bg-rose-950/30">
          <p className="text-base font-semibold text-rose-700 dark:text-rose-300">Auction not found</p>
          <button
            type="button"
            onClick={() => history.push('/marketplace')}
            className="mt-4 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
          >
            Back to Marketplace
          </button>
        </div>
      </AppShell>
    );
  }

  const images = auction.listing.images.length
    ? auction.listing.images
    : [{ id: 'fallback', url: 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=900', alt_text: auction.listing.title, sort_order: 0, is_primary: true }];

  const isSeller = user?.id === auction.seller_id;
  const isWinning = user?.id && auction.winner_id === user.id;

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => history.goBack()}
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-slate-900 dark:text-slate-300"
          >
            <ArrowLeft className="h-4 w-4" />
            Back
          </button>

          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
                connected
                  ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                  : 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300'
              }`}
            >
              <Radio className="h-3.5 w-3.5" />
              {connected ? 'Live Sync Connected' : 'Reconnecting...'}
            </span>

            {user && (
              <button
                type="button"
                onClick={() => setReportOpen(true)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
              >
                <Flag className="h-3.5 w-3.5" />
                Report
              </button>
            )}
          </div>
        </div>

        {antiSnipeNotice && (
          <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-medium text-amber-800 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
            Anti-sniping protection triggered: auction deadline extended by {auction.anti_snipe_extension_seconds}s!
          </div>
        )}

        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          {/* Left: Gallery & Description */}
          <div className="space-y-6 lg:col-span-7">
            <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
              <div className="aspect-[4/3] w-full bg-slate-100 dark:bg-slate-800">
                <img
                  src={images[selectedImageIdx]?.url}
                  alt={auction.listing.title}
                  className="h-full w-full object-cover"
                />
              </div>
              {images.length > 1 && (
                <div className="flex gap-2 overflow-x-auto p-3">
                  {images.map((img, idx) => (
                    <button
                      key={img.id}
                      type="button"
                      onClick={() => setSelectedImageIdx(idx)}
                      className={`h-16 w-20 flex-shrink-0 overflow-hidden rounded-lg border-2 ${
                        idx === selectedImageIdx ? 'border-indigo-600' : 'border-transparent'
                      }`}
                    >
                      <img src={img.url} alt={img.alt_text} className="h-full w-full object-cover" />
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 text-lg font-bold text-slate-900 dark:text-white">Item Description</h2>
              <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                {auction.listing.description}
              </p>

              <div className="mt-6 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 text-sm dark:border-slate-800 sm:grid-cols-3">
                <div>
                  <span className="block text-xs text-slate-500">Condition</span>
                  <span className="font-semibold text-slate-900 dark:text-white">{auction.listing.condition}</span>
                </div>
                <div>
                  <span className="block text-xs text-slate-500">Location</span>
                  <span className="inline-flex items-center gap-1 font-semibold text-slate-900 dark:text-white">
                    <MapPin className="h-3.5 w-3.5 text-indigo-500" />
                    {auction.listing.location}
                  </span>
                </div>
                <div>
                  <span className="block text-xs text-slate-500">Seller</span>
                  <span className="inline-flex items-center gap-1 font-semibold text-slate-900 dark:text-white">
                    <UserIcon className="h-3.5 w-3.5 text-indigo-500" />
                    {auction.listing.seller?.username || 'Seller'}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Right: Bidding Panel & History */}
          <div className="space-y-6 lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <CountdownBadge
                  endsAt={auction.ends_at}
                  startsAt={auction.starts_at}
                  status={auction.status}
                  serverTime={auction.server_time}
                />
                <button
                  type="button"
                  onClick={() => (user ? watchMutation.mutate() : history.push('/login'))}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
                >
                  <Heart className={`h-3.5 w-3.5 ${auction.is_watched ? 'fill-rose-500 text-rose-500' : ''}`} />
                  {auction.is_watched ? 'Watching' : 'Watch'} ({auction.watcher_count})
                </button>
              </div>

              <h1 className="text-xl font-bold text-slate-900 dark:text-white">{auction.listing.title}</h1>

              <div className="mt-5 grid grid-cols-2 gap-4 rounded-xl bg-slate-50 p-4 dark:bg-slate-800/70">
                <div>
                  <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                    {auction.bid_count > 0 ? 'Current Highest Bid' : 'Starting Price'}
                  </p>
                  <p className="text-2xl font-extrabold text-slate-900 dark:text-white tabular-nums">
                    {formatCurrency(auction.current_price)}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Minimum Next Bid</p>
                  <p className="text-lg font-bold text-indigo-600 dark:text-indigo-400 tabular-nums">
                    {formatCurrency(auction.next_minimum_bid)}
                  </p>
                  <p className="text-[11px] text-slate-500">
                    Increment: {formatCurrency(auction.min_increment)}
                  </p>
                </div>
              </div>

              {auction.has_reserve && (
                <p className="mt-2 text-xs font-medium text-slate-500">
                  Reserve price: {auction.reserve_met ? 'Met ✓' : 'Not yet met'}
                </p>
              )}

              {reportNotice && (
                <div className="mt-3 rounded-xl bg-indigo-50 p-3 text-xs font-semibold text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300">
                  {reportNotice}
                </div>
              )}

              {isWinning && auction.status === 'live' && (
                <div className="mt-3 flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                  You are currently the highest bidder!
                </div>
              )}

              {auction.status === 'live' && !isSeller && (
                <form onSubmit={handleBidSubmit} className="mt-5 space-y-3">
                  <div className="flex gap-2">
                    {[0, 1, 2].map((mult) => {
                      const val = Number(auction.next_minimum_bid) + mult * Number(auction.min_increment);
                      return (
                        <button
                          key={mult}
                          type="button"
                          onClick={() => setBidAmount(String(val))}
                          className="flex-1 rounded-lg border border-slate-200 bg-slate-50 py-1.5 text-xs font-semibold text-slate-700 hover:bg-indigo-50 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                        >
                          {formatCurrency(val)}
                        </button>
                      );
                    })}
                  </div>

                  <div className="flex gap-2">
                    <input
                      type="number"
                      step="1"
                      value={bidAmount}
                      onChange={(e) => setBidAmount(e.target.value)}
                      aria-label="Bid amount"
                      className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-3 text-base font-bold text-slate-900 outline-none focus:border-indigo-500 dark:border-slate-700 dark:bg-slate-800 dark:text-white tabular-nums"
                    />
                    <button
                      type="submit"
                      disabled={bidMutation.isPending}
                      className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
                    >
                      <Gavel className="h-4 w-4" />
                      {bidMutation.isPending ? 'Placing...' : 'Place Bid'}
                    </button>
                  </div>

                  {bidError && (
                    <div className="flex items-center gap-2 rounded-xl bg-rose-50 p-3 text-xs font-medium text-rose-700 dark:bg-rose-950/40 dark:text-rose-300">
                      <ShieldAlert className="h-4 w-4 flex-shrink-0" />
                      {bidError}
                    </div>
                  )}
                  {bidSuccess && (
                    <div className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-xs font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
                      <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                      {bidSuccess}
                    </div>
                  )}
                </form>
              )}

              {isSeller && (
                <div className="mt-4 rounded-xl bg-slate-100 p-3 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  You are the seller of this listing. Sellers cannot bid on their own auctions.
                </div>
              )}
            </div>

            {/* Bid History */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-4 text-sm font-bold uppercase tracking-wider text-slate-500">
                Auditable Bid History ({auction.bid_count})
              </h3>
              {auction.bids.length === 0 ? (
                <p className="text-sm text-slate-500">No bids placed yet. Be the first to bid!</p>
              ) : (
                <div className="max-h-72 space-y-2.5 overflow-y-auto pr-1">
                  {auction.bids.map((b, idx) => (
                    <div
                      key={b.id}
                      className={`flex items-center justify-between rounded-xl px-3 py-2 text-sm ${
                        idx === 0
                          ? 'border border-emerald-200 bg-emerald-50/70 dark:border-emerald-900 dark:bg-emerald-950/30'
                          : 'bg-slate-50 dark:bg-slate-800/60'
                      }`}
                    >
                      <div>
                        <span className="font-semibold text-slate-900 dark:text-white">
                          @{b.bidder_username || 'bidder'}
                        </span>
                        {idx === 0 && (
                          <span className="ml-2 rounded bg-emerald-600 px-1.5 py-0.5 text-[10px] font-bold uppercase text-white">
                            Leading
                          </span>
                        )}
                        <span className="block text-[11px] text-slate-500">
                          {new Date(b.created_at).toLocaleString()}
                        </span>
                      </div>
                      <span className="font-bold text-slate-900 dark:text-white tabular-nums">
                        {formatCurrency(b.amount)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      <IonAlert
        isOpen={confirmOpen}
        onDidDismiss={() => setConfirmOpen(false)}
        header="Confirm Your Bid"
        message={`Place a binding bid of ${formatCurrency(parseFloat(bidAmount) || 0)} on "${auction.listing.title}"?`}
        buttons={[
          { text: 'Cancel', role: 'cancel' },
          {
            text: 'Confirm Bid',
            handler: () => {
              bidMutation.mutate(parseFloat(bidAmount));
            },
          },
        ]}
      />

      <IonAlert
        isOpen={reportOpen}
        onDidDismiss={() => setReportOpen(false)}
        header="Report Listing"
        message="Provide a reason and details for administrator review."
        inputs={[
          {
            name: 'reason',
            type: 'text',
            placeholder: 'Reason (e.g., Counterfeit, Shill bidding)',
            value: 'Suspicious listing or bidding activity',
          },
          {
            name: 'details',
            type: 'textarea',
            placeholder: 'Additional details...',
          },
        ]}
        buttons={[
          { text: 'Cancel', role: 'cancel' },
          {
            text: 'Submit Report',
            handler: (data: { reason?: string; details?: string }) => {
              reportMutation.mutate({
                reason: data?.reason?.trim() || 'Suspicious listing or bidding activity',
                details: data?.details?.trim() || 'Reported from auction detail page',
              });
            },
          },
        ]}
      />
    </AppShell>
  );
};
