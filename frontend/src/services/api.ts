import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { useAuthStore } from '@/store/useAuthStore';
import {
  AdminStats,
  AuctionDetail,
  AuctionListResponse,
  AuctionSummary,
  Bid,
  Category,
  NotificationItem,
  Order,
  TokenPairResponse,
  User,
} from '@/types/api';

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';
export const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = useAuthStore.getState().accessToken;
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let refreshPromise: Promise<string | null> | null = null;

apiClient.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const original = error.config as InternalAxiosRequestConfig & { _retry?: boolean };
    if (error.response?.status === 401 && original && !original._retry && !original.url?.includes('/auth/login')) {
      original._retry = true;
      const { refreshToken, setAuth, clearAuth } = useAuthStore.getState();
      if (!refreshToken) {
        clearAuth();
        return Promise.reject(error);
      }

      if (!refreshPromise) {
        refreshPromise = axios
          .post<TokenPairResponse>(`${API_BASE_URL}/auth/refresh`, { refresh_token: refreshToken })
          .then((res) => {
            setAuth(res.data.user, res.data.access_token, res.data.refresh_token);
            return res.data.access_token;
          })
          .catch(() => {
            clearAuth();
            return null;
          })
          .finally(() => {
            refreshPromise = null;
          });
      }

      const newToken = await refreshPromise;
      if (newToken && original.headers) {
        original.headers.Authorization = `Bearer ${newToken}`;
        return apiClient(original);
      }
    }
    return Promise.reject(error);
  }
);

export const authApi = {
  register: (data: {
    email: string;
    username: string;
    password: string;
    full_name: string;
    role: 'buyer' | 'seller';
    location?: string;
  }) => apiClient.post<User>('/auth/register', data).then((r) => r.data),

  login: (data: { email: string; password: string }) =>
    apiClient.post<TokenPairResponse>('/auth/login', data).then((r) => r.data),

  logout: (refreshToken?: string | null) =>
    apiClient.post('/auth/logout', { refresh_token: refreshToken }).then((r) => r.data),

  getMe: () => apiClient.get<User>('/auth/me').then((r) => r.data),

  updateMe: (data: Partial<Pick<User, 'full_name' | 'phone' | 'bio' | 'location' | 'avatar_url'>>) =>
    apiClient.patch<User>('/auth/me', data).then((r) => r.data),

  verifyEmail: (token: string) =>
    apiClient.post<User>('/auth/verify-email', { token }).then((r) => r.data),

  requestPasswordReset: (email: string) =>
    apiClient.post<{ message: string }>('/auth/password-reset/request', { email }).then((r) => r.data),

  confirmPasswordReset: (token: string, newPassword: string) =>
    apiClient.post<{ message: string }>('/auth/password-reset/confirm', { token, new_password: newPassword }).then((r) => r.data),
};

export const marketplaceApi = {
  getCategories: () => apiClient.get<Category[]>('/categories').then((r) => r.data),

  getAuctions: (params: {
    q?: string;
    category?: string;
    status?: string;
    sort?: string;
    page?: number;
    page_size?: number;
  }) => apiClient.get<AuctionListResponse>('/auctions', { params }).then((r) => r.data),

  getAuctionDetail: (id: string) => apiClient.get<AuctionDetail>(`/auctions/${id}`).then((r) => r.data),

  placeBid: (auctionId: string, amount: number, idempotencyKey: string) =>
    apiClient
      .post<Bid>(`/auctions/${auctionId}/bids`, { amount, idempotency_key: idempotencyKey })
      .then((r) => r.data),

  getWatchlist: () => apiClient.get<AuctionSummary[]>('/watchlist').then((r) => r.data),
  watch: (auctionId: string) => apiClient.post(`/auctions/${auctionId}/watch`).then((r) => r.data),
  unwatch: (auctionId: string) => apiClient.delete(`/auctions/${auctionId}/watch`).then((r) => r.data),

  getMyBids: () => apiClient.get<Array<Record<string, unknown>>>('/auctions/my/bids').then((r) => r.data),

  reportAuction: (data: { auction_id: string; reason: string; details: string }) =>
    apiClient.post('/reports', data).then((r) => r.data),
};

export const sellerApi = {
  getMyListings: () => apiClient.get<AuctionSummary[]>('/seller/listings').then((r) => r.data),
  createListing: (data: Record<string, unknown>) =>
    apiClient.post<AuctionSummary>('/seller/listings', data).then((r) => r.data),
  updateListing: (listingId: string, data: Record<string, unknown>) =>
    apiClient.patch<AuctionSummary>(`/seller/listings/${listingId}`, data).then((r) => r.data),
  publishListing: (listingId: string) =>
    apiClient.post<AuctionSummary>(`/seller/listings/${listingId}/publish`).then((r) => r.data),
  uploadImage: (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return apiClient
      .post<{ url: string; filename: string; size: number }>('/seller/uploads', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
  getSellerOrders: () => apiClient.get<Order[]>('/seller/orders').then((r) => r.data),
  updateFulfillment: (orderId: string, data: { status: string; tracking_number?: string }) =>
    apiClient.patch<Order>(`/seller/orders/${orderId}/fulfillment`, data).then((r) => r.data),
};

export const ordersApi = {
  getMyOrders: () => apiClient.get<Order[]>('/orders').then((r) => r.data),
  initiateCheckout: (orderId: string, shippingAddress: string, idempotencyKey: string) =>
    apiClient
      .post<{
        id: string;
        order_id: string;
        provider: string;
        provider_payment_id?: string;
        razorpay_order_id?: string;
        razorpay_key_id?: string;
        amount: number;
        currency: string;
        status: string;
      }>(`/orders/${orderId}/checkout`, { shipping_address: shippingAddress, idempotency_key: idempotencyKey })
      .then((r) => r.data),
  verifyRazorpay: (
    orderId: string,
    payload: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }
  ) => apiClient.post<Order>(`/orders/${orderId}/razorpay-verify`, payload).then((r) => r.data),
  sandboxConfirm: (orderId: string) =>
    apiClient.post<Order>(`/orders/${orderId}/sandbox-confirm`).then((r) => r.data),
};

export const notificationsApi = {
  list: () => apiClient.get<NotificationItem[]>('/notifications').then((r) => r.data),
  markRead: (id: string) => apiClient.post(`/notifications/${id}/read`).then((r) => r.data),
  markAllRead: () => apiClient.post('/notifications/read-all').then((r) => r.data),
};

export const aiApi = {
  search: (query: string) =>
    apiClient
      .post<{
        interpreted_filters: Record<string, unknown>;
        explanation: string;
        provider: string;
        model: string;
        results: AuctionSummary[];
      }>('/ai/search', { query })
      .then((r) => r.data),

  listingAssist: (data: { notes: string; condition: string; image_urls: string[] }) =>
    apiClient
      .post<{
        title: string;
        description: string;
        suggested_category_slug: string;
        keywords: string[];
        provider: string;
        model: string;
        disclaimer: string;
      }>('/ai/listing-assist', data)
      .then((r) => r.data),

  priceEstimate: (data: { title: string; category_slug?: string; condition: string }) =>
    apiClient
      .post<{
        estimated_low: number | null;
        estimated_high: number | null;
        comparable_count: number;
        basis: string;
        limitations: string;
      }>('/ai/price-estimate', data)
      .then((r) => r.data),
};

export const adminApi = {
  getStats: () => apiClient.get<AdminStats>('/admin/stats').then((r) => r.data),
  getUsers: () => apiClient.get<User[]>('/admin/users').then((r) => r.data),
  updateUser: (userId: string, data: { role?: string; status?: string }) =>
    apiClient.patch<User>(`/admin/users/${userId}`, data).then((r) => r.data),
  getModerationQueue: () => apiClient.get<AuctionSummary[]>('/admin/moderation').then((r) => r.data),
  moderateListing: (listingId: string, decision: 'approved' | 'rejected', notes: string) =>
    apiClient.post(`/admin/moderation/${listingId}`, { decision, notes }).then((r) => r.data),
  getReports: () => apiClient.get<Array<Record<string, unknown>>>('/admin/reports').then((r) => r.data),
  resolveReport: (reportId: string, status: string, resolutionNotes: string) =>
    apiClient.patch(`/admin/reports/${reportId}`, { status, resolution_notes: resolutionNotes }).then((r) => r.data),
  getRiskSignals: () => apiClient.get<Array<Record<string, unknown>>>('/admin/risk-signals').then((r) => r.data),
  reviewRiskSignal: (signalId: string, status: 'reviewed_safe' | 'escalated') =>
    apiClient.patch(`/admin/risk-signals/${signalId}`, { status }).then((r) => r.data),
  getAuditLogs: () => apiClient.get<Array<Record<string, unknown>>>('/admin/audit-logs').then((r) => r.data),
  cancelAuction: (auctionId: string) => apiClient.post(`/admin/auctions/${auctionId}/cancel`).then((r) => r.data),
};
