import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { PlusCircle, Sparkles, TrendingUp, Truck } from 'lucide-react';
import { aiApi, marketplaceApi, sellerApi } from '@/services/api';
import { AppShell } from '@/layouts/AppShell';
import { formatCurrency } from '@/utils/format';

export const SellerDashboardPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<'listings' | 'create' | 'orders'>('listings');

  // Form state
  const [notes, setNotes] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [condition, setCondition] = useState('Like New');
  const [location, setLocation] = useState('Mumbai, IN');
  const [keywords, setKeywords] = useState('');
  const [imageUrl, setImageUrl] = useState('https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=900&auto=format&fit=crop');
  const [startingPrice, setStartingPrice] = useState('5000');
  const [reservePrice, setReservePrice] = useState('');
  const [minIncrement, setMinIncrement] = useState('250');
  const [startsAt, setStartsAt] = useState('');
  const [durationHours, setDurationHours] = useState('48');
  const [uploadingImg, setUploadingImg] = useState(false);
  const [aiBanner, setAiBanner] = useState('');
  const [priceEstimateMsg, setPriceEstimateMsg] = useState('');
  const [formError, setFormError] = useState('');
  const [trackingMap, setTrackingMap] = useState<Record<string, string>>({});

  const categoriesQuery = useQuery({ queryKey: ['categories'], queryFn: marketplaceApi.getCategories });
  const listingsQuery = useQuery({ queryKey: ['seller-listings'], queryFn: sellerApi.getMyListings });
  const ordersQuery = useQuery({ queryKey: ['seller-orders'], queryFn: sellerApi.getSellerOrders });

  const aiAssistMutation = useMutation({
    mutationFn: () => aiApi.listingAssist({ notes, condition, image_urls: imageUrl ? [imageUrl] : [] }),
    onSuccess: (res) => {
      setTitle(res.title);
      setDescription(res.description);
      setKeywords(res.keywords.join(', '));
      const matchedCat = categoriesQuery.data?.find((c) => c.slug === res.suggested_category_slug);
      if (matchedCat) setCategoryId(matchedCat.id);
      setAiBanner(`${res.disclaimer} (${res.provider}/${res.model})`);
    },
  });

  const priceEstMutation = useMutation({
    mutationFn: () => {
      const cat = categoriesQuery.data?.find((c) => c.id === categoryId);
      return aiApi.priceEstimate({ title: title || notes || 'Item', category_slug: cat?.slug, condition });
    },
    onSuccess: (res) => {
      if (res.estimated_low !== null && res.estimated_high !== null) {
        setPriceEstimateMsg(
          `Estimated range: ${formatCurrency(res.estimated_low)} – ${formatCurrency(res.estimated_high)} (${res.comparable_count} comparables). ${res.basis}`
        );
      } else {
        setPriceEstimateMsg(`${res.basis} ${res.limitations}`);
      }
    },
  });

  const createMutation = useMutation({
    mutationFn: (submitForPublish: boolean) => {
      const start = startsAt ? new Date(startsAt) : new Date();
      const ends = new Date(start.getTime() + Number(durationHours || 48) * 3600 * 1000);
      const selectedCatId = categoryId || categoriesQuery.data?.[0]?.id;
      return sellerApi.createListing({
        title,
        description,
        category_id: selectedCatId,
        condition,
        location,
        keywords,
        images: imageUrl ? [{ url: imageUrl, alt_text: title, is_primary: true }] : [],
        starting_price: parseFloat(startingPrice),
        reserve_price: reservePrice ? parseFloat(reservePrice) : null,
        min_increment: parseFloat(minIncrement),
        starts_at: start.toISOString(),
        ends_at: ends.toISOString(),
        submit_for_publish: submitForPublish,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['seller-listings'] });
      queryClient.invalidateQueries({ queryKey: ['auctions'] });
      setTab('listings');
      setTitle('');
      setDescription('');
      setNotes('');
      setFormError('');
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Failed to create listing. Check all fields.';
      setFormError(msg);
    },
  });

  const publishMutation = useMutation({
    mutationFn: sellerApi.publishListing,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['seller-listings'] });
      queryClient.invalidateQueries({ queryKey: ['auctions'] });
    },
  });

  const fulfillmentMutation = useMutation({
    mutationFn: ({ orderId, status, tracking }: { orderId: string; status: string; tracking?: string }) =>
      sellerApi.updateFulfillment(orderId, { status, tracking_number: tracking }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['seller-orders'] }),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Seller Hub</h1>
            <p className="text-sm text-slate-500">Create auctions with AI assistance, track bids, and fulfill orders.</p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setTab('listings')}
              className={`rounded-xl px-4 py-2 text-sm font-semibold ${
                tab === 'listings' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              My Listings ({listingsQuery.data?.length || 0})
            </button>
            <button
              type="button"
              onClick={() => setTab('create')}
              className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold ${
                tab === 'create' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              <PlusCircle className="h-4 w-4" />
              New Auction
            </button>
            <button
              type="button"
              onClick={() => setTab('orders')}
              className={`rounded-xl px-4 py-2 text-sm font-semibold ${
                tab === 'orders' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              Sales & Shipping ({ordersQuery.data?.length || 0})
            </button>
          </div>
        </div>

        {tab === 'create' && (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
            <div className="mb-6 rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 dark:border-indigo-900 dark:bg-indigo-950/30">
              <div className="flex items-center gap-2 text-sm font-bold text-indigo-800 dark:text-indigo-300">
                <Sparkles className="h-4 w-4" />
                AI Listing Assistant
              </div>
              <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                Enter brief notes about your item and let AI draft a title, description, category, and keywords for your review.
              </p>
              <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="e.g., Sony WH-1000XM5 headphones, matte black, 6 months old with case"
                  className="flex-1 rounded-xl border border-indigo-200 bg-white px-4 py-2 text-sm dark:border-indigo-800 dark:bg-slate-900 dark:text-white"
                />
                <button
                  type="button"
                  disabled={!notes.trim() || aiAssistMutation.isPending}
                  onClick={() => aiAssistMutation.mutate()}
                  className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {aiAssistMutation.isPending ? 'Generating...' : 'Draft with AI'}
                </button>
              </div>
              {aiBanner && <p className="mt-2 text-xs font-semibold text-indigo-700 dark:text-indigo-300">{aiBanner}</p>}
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="md:col-span-2">
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Listing Title</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div className="md:col-span-2">
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Description</label>
                <textarea
                  rows={4}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Category</label>
                <select
                  value={categoryId || categoriesQuery.data?.[0]?.id || ''}
                  onChange={(e) => setCategoryId(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                >
                  {categoriesQuery.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Condition</label>
                <select
                  value={condition}
                  onChange={(e) => setCondition(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                >
                  <option>New</option>
                  <option>Like New</option>
                  <option>Used - Excellent</option>
                  <option>Used - Good</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Image URL or Upload</label>
                <div className="flex gap-2">
                  <input
                    value={imageUrl}
                    onChange={(e) => setImageUrl(e.target.value)}
                    className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                  />
                  <label className="cursor-pointer rounded-xl border border-slate-300 px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200">
                    {uploadingImg ? 'Uploading...' : 'Upload'}
                    <input
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={async (e) => {
                        const file = e.target.files?.[0];
                        if (!file) return;
                        setUploadingImg(true);
                        try {
                          const res = await sellerApi.uploadImage(file);
                          setImageUrl(res.url);
                        } catch {
                          setFormError('Image upload failed');
                        } finally {
                          setUploadingImg(false);
                        }
                      }}
                    />
                  </label>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Keywords (comma-separated)</label>
                <input
                  value={keywords}
                  onChange={(e) => setKeywords(e.target.value)}
                  placeholder="watch, vintage, luxury"
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Start Time (Optional)</label>
                <input
                  type="datetime-local"
                  value={startsAt}
                  onChange={(e) => setStartsAt(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Location</label>
                <input
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Starting Price (₹)</label>
                <input
                  type="number"
                  value={startingPrice}
                  onChange={(e) => setStartingPrice(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">
                  Reserve Price (Optional ₹)
                </label>
                <input
                  type="number"
                  value={reservePrice}
                  onChange={(e) => setReservePrice(e.target.value)}
                  placeholder="Optional"
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Min Bid Increment (₹)</label>
                <input
                  type="number"
                  value={minIncrement}
                  onChange={(e) => setMinIncrement(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-slate-500">Duration (Hours)</label>
                <input
                  type="number"
                  value={durationHours}
                  onChange={(e) => setDurationHours(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => priceEstMutation.mutate()}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
              >
                <TrendingUp className="h-3.5 w-3.5 text-indigo-500" />
                Check AI Price Comparables
              </button>
              {priceEstimateMsg && <span className="text-xs text-slate-600 dark:text-slate-400">{priceEstimateMsg}</span>}
            </div>

            {formError && <p className="mt-3 text-xs font-medium text-rose-600">{formError}</p>}

            <div className="mt-6 flex flex-wrap justify-end gap-3">
              <button
                type="button"
                disabled={createMutation.isPending}
                onClick={() => createMutation.mutate(false)}
                className="rounded-xl border border-slate-300 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
              >
                Save Draft
              </button>
              <button
                type="button"
                disabled={createMutation.isPending}
                onClick={() => createMutation.mutate(true)}
                className="rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {createMutation.isPending ? 'Publishing...' : 'Approve & Publish Auction'}
              </button>
            </div>
          </div>
        )}

        {tab === 'listings' && (
          <div className="space-y-3">
            {listingsQuery.data?.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <Link to={`/auctions/${a.id}`} className="font-bold text-slate-900 hover:text-indigo-600 dark:text-white">
                      {a.listing.title}
                    </Link>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {a.listing.status} / {a.status}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Current: {formatCurrency(a.current_price)} • {a.bid_count} bids • {a.watcher_count} watchers
                  </p>
                </div>
                {a.listing.status === 'draft' && (
                  <button
                    type="button"
                    onClick={() => publishMutation.mutate(a.listing_id)}
                    className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    Publish Now
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {tab === 'orders' && (
          <div className="space-y-4">
            {ordersQuery.data?.map((o) => (
              <div key={o.id} className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-bold text-slate-900 dark:text-white">{o.auction_title || o.id}</p>
                    <p className="text-xs text-slate-500">
                      Status: <span className="font-semibold uppercase">{o.status}</span> • Ship to: {o.shipping_address || 'Pending address'}
                    </p>
                  </div>
                  <span className="text-lg font-bold text-slate-900 dark:text-white">{formatCurrency(o.amount)}</span>
                </div>
                {['paid', 'processing', 'shipped'].includes(o.status) && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <input
                      placeholder="Tracking number"
                      value={trackingMap[o.id] ?? o.tracking_number}
                      onChange={(e) => setTrackingMap((m) => ({ ...m, [o.id]: e.target.value }))}
                      className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                    />
                    <button
                      type="button"
                      onClick={() => fulfillmentMutation.mutate({ orderId: o.id, status: 'shipped', tracking: trackingMap[o.id] })}
                      className="inline-flex items-center gap-1 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      <Truck className="h-3.5 w-3.5" />
                      Mark Shipped
                    </button>
                    <button
                      type="button"
                      onClick={() => fulfillmentMutation.mutate({ orderId: o.id, status: 'delivered', tracking: trackingMap[o.id] })}
                      className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      Mark Delivered
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
};
