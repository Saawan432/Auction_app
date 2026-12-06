import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, CreditCard, Package } from 'lucide-react';
import { marketplaceApi, ordersApi } from '@/services/api';
import { AppShell } from '@/layouts/AppShell';
import { formatCurrency } from '@/utils/format';
import { useAuthStore } from '@/store/useAuthStore';

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
  }
}

function loadRazorpayScript(): Promise<boolean> {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export const OrdersPage: React.FC = () => {
  const queryClient = useQueryClient();
  const user = useAuthStore((s) => s.user);
  const [tab, setTab] = useState<'orders' | 'bids'>('orders');
  const [addressMap, setAddressMap] = useState<Record<string, string>>({});
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  const ordersQuery = useQuery({ queryKey: ['my-orders'], queryFn: ordersApi.getMyOrders });
  const bidsQuery = useQuery({ queryKey: ['my-bids'], queryFn: marketplaceApi.getMyBids });

  const checkoutMutation = useMutation({
    mutationFn: async ({ orderId, address, title }: { orderId: string; address: string; title: string }) => {
      setErrorMsg('');
      const trimmed = address.trim();
      if (trimmed.length < 5) {
        throw new Error('Please enter a valid shipping address (at least 5 characters).');
      }

      const payment = await ordersApi.initiateCheckout(orderId, trimmed, `chk_${orderId}_${Date.now()}`);

      if (payment.provider === 'razorpay' && payment.razorpay_order_id && payment.razorpay_key_id) {
        const loaded = await loadRazorpayScript();
        if (!loaded || !window.Razorpay) {
          throw new Error('Failed to load Razorpay Checkout SDK. Check your internet connection.');
        }

        await new Promise<void>((resolve, reject) => {
          const rzp = new window.Razorpay!({
            key: payment.razorpay_key_id,
            amount: Math.round(Number(payment.amount) * 100),
            currency: payment.currency || 'INR',
            name: 'Aurelia Auctions',
            description: title || `Order #${orderId.slice(0, 8)}`,
            order_id: payment.razorpay_order_id,
            prefill: {
              name: user?.full_name || '',
              email: user?.email || '',
              contact: user?.phone || '',
            },
            theme: { color: '#4f46e5' },
            handler: async (response: {
              razorpay_order_id: string;
              razorpay_payment_id: string;
              razorpay_signature: string;
            }) => {
              try {
                await ordersApi.verifyRazorpay(orderId, response);
                resolve();
              } catch (err) {
                reject(err);
              }
            },
            modal: {
              ondismiss: () => reject(new Error('Payment cancelled by user.')),
            },
          });
          rzp.open();
        });
        return { mode: 'razorpay' };
      }

      await ordersApi.sandboxConfirm(orderId);
      return { mode: 'sandbox' };
    },
    onSuccess: (res) => {
      setStatusMsg(
        res.mode === 'razorpay'
          ? 'Razorpay payment verified and order confirmed!'
          : 'Sandbox payment confirmed via verified server-side webhook!'
      );
      queryClient.invalidateQueries({ queryKey: ['my-orders'] });
      window.setTimeout(() => setStatusMsg(''), 5000);
    },
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail ||
        (err as { message?: string })?.message ||
        'Payment failed';
      setErrorMsg(msg);
    },
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Orders & Bid History</h1>
            <p className="text-sm text-slate-500">Complete checkout for won auctions and track your bids.</p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setTab('orders')}
              className={`rounded-xl px-4 py-2 text-sm font-semibold ${
                tab === 'orders' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              Won Orders
            </button>
            <button
              type="button"
              onClick={() => setTab('bids')}
              className={`rounded-xl px-4 py-2 text-sm font-semibold ${
                tab === 'bids' ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              My Bids
            </button>
          </div>
        </div>

        {statusMsg && (
          <div className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
            <CheckCircle2 className="h-4 w-4" />
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div className="rounded-xl bg-rose-50 p-3 text-sm font-medium text-rose-700 dark:bg-rose-950/40 dark:text-rose-300">
            {errorMsg}
          </div>
        )}

        {tab === 'orders' ? (
          <div className="space-y-4">
            {ordersQuery.data?.length === 0 && (
              <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
                You have no won orders yet.
              </div>
            )}
            {ordersQuery.data?.map((order) => (
              <div
                key={order.id}
                className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <Package className="h-4 w-4 text-indigo-600" />
                      <h3 className="text-base font-bold text-slate-900 dark:text-white">
                        {order.auction_title || `Order #${order.id.slice(0, 8)}`}
                      </h3>
                      <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold uppercase text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                        {order.status.replace('_', ' ')}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Order ID: {order.id} • Payment Deadline: {new Date(order.payment_deadline).toLocaleString()}
                    </p>
                    {order.tracking_number && (
                      <p className="mt-1 text-xs font-semibold text-emerald-600">
                        Tracking: {order.tracking_number}
                      </p>
                    )}
                  </div>
                  <p className="text-xl font-extrabold text-slate-900 dark:text-white tabular-nums">
                    {formatCurrency(order.amount)}
                  </p>
                </div>

                {order.status === 'pending_payment' && (
                  <div className="mt-4 space-y-3 border-t border-slate-100 pt-4 dark:border-slate-800">
                    <div className="flex flex-col gap-2 sm:flex-row">
                      <input
                        type="text"
                        placeholder="Enter shipping address (e.g., 42 MG Road, Bengaluru 560001)"
                        value={addressMap[order.id] ?? order.shipping_address ?? ''}
                        onChange={(e) => setAddressMap((m) => ({ ...m, [order.id]: e.target.value }))}
                        className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                      />
                      <button
                        type="button"
                        disabled={checkoutMutation.isPending}
                        onClick={() =>
                          checkoutMutation.mutate({
                            orderId: order.id,
                            address: addressMap[order.id] ?? order.shipping_address ?? '',
                            title: order.auction_title || `Order #${order.id.slice(0, 8)}`,
                          })
                        }
                        className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                      >
                        <CreditCard className="h-4 w-4" />
                        {checkoutMutation.isPending ? 'Processing...' : 'Pay Now'}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="space-y-3">
            {bidsQuery.data?.length === 0 && (
              <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
                You haven&apos;t placed any bids yet.
              </div>
            )}
            {bidsQuery.data?.map((b) => (
              <Link
                key={String(b.bid_id)}
                to={`/auctions/${String(b.auction_id)}`}
                className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <p className="font-semibold text-slate-900 dark:text-white">{String(b.auction_title)}</p>
                  <p className="text-xs text-slate-500">
                    Placed {new Date(String(b.created_at)).toLocaleString()} • Status: {String(b.auction_status)}
                  </p>
                </div>
                <div className="text-right">
                  <p className="font-bold text-slate-900 dark:text-white tabular-nums">
                    {formatCurrency(Number(b.amount))}
                  </p>
                  <span className={`text-xs font-semibold ${b.is_winning ? 'text-emerald-600' : 'text-slate-400'}`}>
                    {b.is_winning ? 'Highest Bid' : 'Outbid'}
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
};
