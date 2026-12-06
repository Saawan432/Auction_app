export type UserRole = 'guest' | 'buyer' | 'seller' | 'admin';

export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string;
  role: UserRole;
  status: string;
  email_verified: boolean;
  avatar_url: string;
  phone: string;
  bio: string;
  location: string;
  created_at: string;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  description: string;
  icon: string;
}

export interface ListingImage {
  id: string;
  url: string;
  alt_text: string;
  sort_order: number;
  is_primary: boolean;
}

export interface PublicSeller {
  id: string;
  username: string;
  full_name: string;
  avatar_url: string;
  location: string;
}

export interface Listing {
  id: string;
  seller_id: string;
  category_id: string;
  title: string;
  description: string;
  condition: string;
  location: string;
  keywords: string;
  status: string;
  moderation_notes: string;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  category?: Category;
  images: ListingImage[];
  seller?: PublicSeller;
}

export interface AuctionSummary {
  id: string;
  listing_id: string;
  seller_id: string;
  starting_price: number;
  min_increment: number;
  current_price: number;
  next_minimum_bid: number;
  bid_count: number;
  watcher_count: number;
  status: 'scheduled' | 'live' | 'ended' | 'sold' | 'unsold' | 'cancelled';
  starts_at: string;
  ends_at: string;
  reserve_met: boolean;
  has_reserve: boolean;
  winner_id?: string | null;
  server_time: string;
  is_watched: boolean;
  listing: Listing;
}

export interface Bid {
  id: string;
  auction_id: string;
  bidder_id: string;
  bidder_username?: string;
  amount: number;
  is_winning: boolean;
  created_at: string;
}

export interface AuctionDetail extends AuctionSummary {
  anti_snipe_window_seconds: number;
  anti_snipe_extension_seconds: number;
  bids: Bid[];
}

export interface AuctionListResponse {
  items: AuctionSummary[];
  total: number;
  page: number;
  page_size: number;
  server_time: string;
}

export interface Payment {
  id: string;
  order_id: string;
  provider: string;
  provider_payment_id?: string;
  amount: number;
  currency: string;
  status: string;
  created_at: string;
}

export interface Order {
  id: string;
  auction_id: string;
  buyer_id: string;
  seller_id: string;
  amount: number;
  currency: string;
  status: string;
  shipping_address: string;
  tracking_number: string;
  payment_deadline: string;
  paid_at?: string;
  created_at: string;
  payments: Payment[];
  auction_title?: string;
  is_sandbox_payment: boolean;
}

export interface NotificationItem {
  id: string;
  type: string;
  title: string;
  message: string;
  link: string;
  is_read: boolean;
  created_at: string;
}

export interface AdminStats {
  total_users: number;
  total_sellers: number;
  live_auctions: number;
  scheduled_auctions: number;
  ended_auctions: number;
  pending_moderation: number;
  open_reports: number;
  flagged_risk_signals: number;
  total_orders: number;
  gmv_total: number;
}
