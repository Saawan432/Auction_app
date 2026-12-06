# Aurelia Auction Marketplace — Complete Project Documentation

Welcome to the **Aurelia Auction Marketplace** documentation. This guide is written for both beginners and experienced engineers and covers the entire codebase, architecture, database schema, APIs, setup, Docker, mobile builds (Android & iOS), testing, debugging, maintenance, deployment, and currently incomplete/mocked features.

---

## Table of Contents

1. [Project Overview & Implemented Features](#1-project-overview--implemented-features)
2. [Tech Stack](#2-tech-stack)
3. [Project Architecture & Directory Structure](#3-project-architecture--directory-structure)
4. [Database Schema & Migrations](#4-database-schema--migrations)
5. [Backend API & WebSocket Reference](#5-backend-api--websocket-reference)
6. [Frontend Architecture](#6-frontend-architecture)
7. [Environment Configuration](#7-environment-configuration)
8. [Step-by-Step Installation & Running (Beginner Guide)](#8-step-by-step-installation--running-beginner-guide)
9. [Docker Setup](#9-docker-setup)
10. [Testing Guide](#10-testing-guide)
11. [Debugging & Maintenance](#11-debugging--maintenance)
12. [Deployment](#12-deployment)
13. [Incomplete, Mocked & Placeholder Features](#13-incomplete-mocked--placeholder-features)

---

## 1. Project Overview & Implemented Features

**Aurelia** is a cross-platform online auction marketplace running on **Web, Android, and iOS** from a single **Ionic React + TypeScript** frontend backed by a **FastAPI + SQLAlchemy 2.x** backend.

### What Is This App About?
Aurelia is a digital marketplace where **sellers** list unique, collectible, or high-value items for timed online auctions and **buyers** compete in real time by placing bids until the countdown ends. When an auction closes with a winning bid (meeting any reserve price), Aurelia automatically generates an order for the winner to pay and for the seller to ship.

### Why Do We Need It?
Fixed-price e-commerce stores don't work well for rare, vintage, limited-edition, or second-hand items whose true market value depends on demand. At the same time, naive auction apps suffer from race conditions (two users bidding the exact same amount at the same millisecond), "sniping" (last-second bids that don't give others a fair chance to respond), and fragmented codebases across Web, Android, and iOS.

Aurelia solves this by providing:
- **Fair, race-condition-free bidding**: Server-side locking (`SELECT ... FOR UPDATE` + optimistic versioning) and idempotency keys ensure only valid, strictly ordered bids are accepted.
- **Anti-sniping protection**: Last-minute bids automatically extend the auction timer so genuine buyers have time to counter-bid.
- **Real-time transparency**: Live WebSocket updates push new bids, countdown extensions, and auction closures to all viewers instantly without refreshing.
- **One codebase, three platforms**: Built with Ionic + Capacitor so Web, Android, and iOS share the same UI and business logic.

### What Does This App Do? (User Flows)
- **For Buyers**: Browse or search auctions (including natural-language AI search), save items to a Watchlist, watch live countdowns, place bids with instant WebSocket updates, receive outbid/win notifications, and pay for & track won orders.
- **For Sellers**: Create auction listings (with AI-assisted descriptions and comparable price estimates), set starting/reserve prices and auction duration, publish items, and manage shipping & tracking numbers for sold orders.
- **For Admins**: Monitor platform KPIs and GMV, moderate pending listings, manage user roles/statuses, review flagged fraud/risk signals and user reports, and inspect immutable audit logs.

### Implemented Features
- **Authentication & RBAC (`backend/app/services/auth_service.py`)**:
  - User registration (`buyer` or `seller`), login, logout, profile viewing/editing (`GET/PATCH /api/v1/auth/me`).
  - JWT access tokens (`30` min default) and rotating refresh tokens (`7` days default) backed by `user_sessions` with reuse detection (if a revoked refresh token is reused, all active sessions for that user are revoked).
  - Login rate limiting (`5` attempts per `300` seconds by default) via Redis or in-memory fallback.
  - Email verification and password-reset token endpoints (backend API implemented).
  - Role-Based Access Control (`guest`, `buyer`, `seller`, `admin`).
- **Marketplace & Discovery (`frontend/src/pages/HomePage.tsx`, `backend/app/api/v1/endpoints/auctions.py`)**:
  - Browse approved auctions by status (`live`, `ending_soon`, `upcoming`, `ended`, `all`), category, keyword search, and sort order (`ending_soon`, `newest`, `popular`, `price_asc`, `price_desc`) with pagination.
  - Watchlist add/remove and recently viewed tracking.
- **Authoritative Bidding Engine & Anti-Sniping (`backend/app/services/bidding_engine.py`)**:
  - Server-authoritative bid validation (prevents seller self-bidding, validates minimum increment and auction status/window).
  - Concurrency control using database row locking (`SELECT ... FOR UPDATE` on PostgreSQL) plus optimistic locking (`Auction.version`).
  - Idempotent bid placement via `idempotency_key`.
  - Anti-sniping protection: bids placed within `anti_snipe_window_seconds` (default `120s`) extend `ends_at` by `anti_snipe_extension_seconds` (default `120s`).
  - Automatic outbid notifications and heuristic `RiskSignal` flagging for unusual bid jumps (`> 10x min_increment`).
  - Background auction reconciler (`backend/app/tasks/reconciler.py`) running every `15s` to activate `scheduled` auctions and close expired auctions as `sold` (creating an `Order`) or `unsold`.
- **Real-Time Updates (`backend/app/websocket/manager.py`, `frontend/src/hooks/useAuctionWebSocket.ts`)**:
  - Per-auction WebSocket rooms (`WS /api/v1/ws/auctions/{auction_id}`) broadcasting `bid_accepted` and `auction_closed` events with heartbeat `ping`/`pong` and automatic client reconnect.
- **Seller Studio (`frontend/src/pages/SellerDashboardPage.tsx`, `backend/app/api/v1/endpoints/seller.py`)**:
  - Create draft listings with auction pricing/duration, publish listings, upload images locally (`POST /api/v1/seller/uploads`), and update order fulfillment (`processing`, `shipped`, `delivered`, `tracking_number`).
- **Orders & Sandbox Checkout (`frontend/src/pages/OrdersPage.tsx`, `backend/app/api/v1/endpoints/orders.py`)**:
  - View won orders and bid history, initiate checkout, confirm sandbox payment (`POST /api/v1/orders/{order_id}/sandbox-confirm` in non-production), HMAC-SHA256 webhook verification, and refund workflow.
- **AI Service Layer (`backend/app/ai/service.py`, `backend/app/api/v1/endpoints/ai.py`)**:
  - Rate-limited AI endpoints (`30` requests/user/hour): Listing Assistant, Natural-Language Search over real DB records, and Comparable Price Estimates (interquartile range over `sold` auctions). Currently backed by `MockAIProvider`.
- **Admin & Governance (`frontend/src/pages/AdminDashboardPage.tsx`, `backend/app/api/v1/endpoints/admin.py`)**:
  - Platform KPI stats, user role/status management, listing moderation queue, auction cancellation, risk signal review, report listing, and immutable `audit_logs`.

---

## 2. Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend UI** | React 18.3, Ionic React 8.4 (`mode: 'ios'`), TypeScript 5.6, Tailwind CSS 3.4 |
| **Routing & State** | React Router v5 (`@ionic/react-router`), Zustand 5 (`persist` to `localStorage`), TanStack Query 5 |
| **Forms & Validation** | React Hook Form 7, Zod 3, Axios 1.7 (with automatic refresh-token rotation) |
| **Mobile Wrapper** | Capacitor 6 (`@capacitor/app`, `haptics`, `keyboard`, `status-bar`, `android`, `ios`) |
| **Backend API** | Python 3.11+, FastAPI 0.115+, Uvicorn, Pydantic 2, Pydantic Settings |
| **Database & ORM** | SQLAlchemy 2.0, Alembic 1.13, PostgreSQL (`psycopg` v3) / SQLite (local dev & tests) |
| **Auth & Security** | `python-jose` (HS256 JWT), `passlib` + `bcrypt`, HMAC-SHA256 webhook signatures |
| **Cache & Realtime** | Redis 7 (with automatic `InMemoryCacheStore` fallback), FastAPI WebSockets |
| **Testing** | Pytest + `pytest-asyncio` + `httpx` (Backend), Vitest + Testing Library + `jsdom` (Frontend) |
| **Infrastructure** | Docker, Docker Compose, Nginx (`infrastructure/nginx/default.conf`) |

---

## 3. Project Architecture & Directory Structure

```mermaid
flowchart LR
    Web["Web Browser (Vite :5173)"] --> API
    Android["Android App (Capacitor)"] --> API
    iOS["iOS App (Capacitor)"] --> API
    API["FastAPI Backend (:8000)"] --> DB[("PostgreSQL / SQLite")]
    API --> Redis[("Redis / In-Memory Cache")]
    API --> Uploads["Local Disk (./uploads)"]
    API <--> WS["WebSocket Rooms (ws_manager)"]
    Reconciler["Background Reconciler (15s)"] --> DB
    Reconciler --> WS
```

### Repository Layout
```text
auction-platform/
├── .env.example                     # Environment variable template
├── README.md                        # Quick-start overview
├── docs/
│   ├── DEPLOYMENT_AND_MOBILE.md     # Production & Capacitor checklist
│   └── PROJECT_DOCUMENTATION.md     # This complete reference guide
├── infrastructure/
│   ├── docker-compose.yml           # postgres, redis, backend, frontend services
│   └── nginx/default.conf           # Reverse proxy config (HTTP + WebSockets)
├── backend/
│   ├── Dockerfile
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/versions/            # Database migrations (d0ae8ddb1e80_initial_schema.py)
│   ├── tests/                       # Pytest test suite
│   └── app/
│       ├── main.py                  # FastAPI app, CORS, /health, /ws/auctions/{id}, lifespan
│       ├── core/                    # config.py, database.py, security.py, redis_client.py, logging.py
│       ├── models/                  # SQLAlchemy ORM models (user, auction, order, governance)
│       ├── schemas/                 # Pydantic request/response schemas
│       ├── api/                     # deps.py + v1/router.py + v1/endpoints/*
│       ├── services/                # auth, bidding_engine, payment, email, notification, audit
│       ├── ai/service.py            # AI provider abstraction + MockAIProvider
│       ├── tasks/reconciler.py      # 15s background auction lifecycle loop
│       ├── websocket/manager.py     # In-memory WebSocket room manager
│       ├── utils/                   # serializers.py, seed.py
│       └── repositories/            # (Currently empty; queries live in services/endpoints)
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── vite.config.ts               # Dev server (:5173), '@' alias, Vitest config
    ├── capacitor.config.ts          # Capacitor 6 config (com.aurelia.auctions)
    ├── android/                     # Native Android Gradle project
    ├── ios/                         # Native iOS Xcode/CocoaPods project
    └── src/
        ├── main.tsx                 # React entry point
        ├── App.tsx                  # Ionic router, tabs, role-protected routes
        ├── index.css / theme/       # Tailwind + Ionic CSS variables
        ├── types/api.ts             # TypeScript API models
        ├── services/api.ts          # Axios client + refresh interceptor + API modules
        ├── store/useAuthStore.ts    # Zustand auth, theme, recentlyViewed state
        ├── hooks/                   # useAuctionWebSocket.ts
        ├── layouts/AppShell.tsx     # Top navigation bar & shell
        ├── components/              # AuctionCard, CountdownBadge, AISearchModal
        ├── pages/                   # 10 page components
        ├── utils/format.ts          # Currency & countdown formatting helpers
        ├── test/                    # Vitest setup & unit tests
        ├── routes/                  # (Currently empty)
        └── assets/                  # (Currently empty)
```

---

## 4. Database Schema & Migrations

All SQLAlchemy 2.x models live in `backend/app/models/` and use `String(36)` UUID primary keys and timezone-aware `DateTime(timezone=True)` timestamps.

### Tables Overview (13 Tables)

| Module | Table | Purpose | Key Constraints / Relationships |
| :--- | :--- | :--- | :--- |
| `user.py` | `users` | Accounts (`guest`, `buyer`, `seller`, `admin`) | Unique `email`, `username`; has many `sessions`, `listings`, `bids`, `notifications` |
| `user.py` | `user_sessions` | Refresh-token sessions | FK `user_id -> users.id` (`CASCADE`); stores `refresh_token_hash`, `revoked`, `expires_at` |
| `user.py` | `verification_tokens` | Email verify & password reset tokens | FK `user_id -> users.id` (`CASCADE`); composite index `(purpose, token_hash)` |
| `auction.py` | `categories` | Item categories | Unique `name`, `slug` |
| `auction.py` | `listings` | Item catalog details & moderation status | FKs `seller_id -> users.id`, `category_id -> categories.id`; status: `draft`, `pending_review`, `approved`, `rejected`, `archived` |
| `auction.py` | `listing_images` | Ordered images for a listing | FK `listing_id -> listings.id` (`CASCADE`); `sort_order`, `is_primary` |
| `auction.py` | `auctions` | Auction pricing, timing & concurrency state | Unique FK `listing_id -> listings.id`; checks: `starting_price > 0`, `min_increment > 0`, `current_price >= starting_price`, `ends_at > starts_at`; index `(status, ends_at)`; `version` for optimistic locking |
| `auction.py` | `bids` | Bid ledger | FKs `auction_id -> auctions.id`, `bidder_id -> users.id`; unique `idempotency_key`; check `amount > 0`; index `(auction_id, amount)` |
| `auction.py` | `watchlists` | Saved auctions per user | Unique `(user_id, auction_id)` |
| `order.py` | `orders` | Post-auction purchase & shipping order | Unique FK `auction_id -> auctions.id`; FKs `buyer_id`, `seller_id -> users.id`; default currency `"INR"` |
| `order.py` | `payments` | Payment attempts & provider payloads | FK `order_id -> orders.id`; unique `provider_payment_id`, `idempotency_key` |
| `order.py` | `refunds` | Refund records | FKs `payment_id -> payments.id`, `order_id -> orders.id` |
| `governance.py` | `notifications` | In-app user notifications | FK `user_id -> users.id`; `is_read` indexed |
| `governance.py` | `reports` | User-submitted abuse/listing reports | FKs `reporter_id`, `auction_id`, `reported_user_id`, `resolved_by` |
| `governance.py` | `audit_logs` | Admin & system audit trail | FK `actor_id -> users.id` (`SET NULL`); `action`, `created_at` indexed |
| `governance.py` | `ai_suggestions` | Persisted AI assistant outputs | FKs `user_id`, `listing_id` (`SET NULL`) |
| `governance.py` | `risk_signals` | Anti-fraud/anomaly flags on bids | FKs `auction_id`, `user_id`, `bid_id`, `reviewed_by` |

### Running & Creating Migrations (Alembic)
```bash
cd backend
source .venv/bin/activate

# Apply all migrations
alembic upgrade head

# Generate a new migration after editing models in app/models/
alembic revision --autogenerate -m "describe_your_change"
```

---

## 5. Backend API & WebSocket Reference

All REST endpoints are prefixed with `/api/v1` (except `GET /health`). Interactive Swagger docs are available at `http://localhost:8000/docs`.

### Health & WebSockets (`backend/app/main.py`)
| Method / Protocol | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Verifies DB (`SELECT 1`), Redis/in-memory cache, AI & payment providers |
| `WS` | `/api/v1/ws/auctions/{auction_id}` | Public | Real-time auction room; sends `connected`, `bid_accepted`, `auction_closed`; replies `pong` to `"ping"` |

### Authentication (`backend/app/api/v1/endpoints/auth.py`)
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Create `buyer` or `seller` account & dispatch verification email |
| `POST` | `/api/v1/auth/login` | Public | Rate-limited login; returns `access_token`, `refresh_token`, and `user` |
| `POST` | `/api/v1/auth/refresh` | Public | Rotate refresh token (revokes all sessions on reuse) |
| `POST` | `/api/v1/auth/logout` | User | Revoke current session or all user sessions |
| `POST` | `/api/v1/auth/verify-email` | Public | Verify email using token |
| `POST` | `/api/v1/auth/password-reset/request` | Public | Generate password-reset token & dispatch email |
| `POST` | `/api/v1/auth/password-reset/confirm` | Public | Reset password & revoke all active sessions |
| `GET` | `/api/v1/auth/me` | User | Fetch current user profile |
| `PATCH` | `/api/v1/auth/me` | User | Update `full_name`, `phone`, `bio`, `location`, `avatar_url` |

### Marketplace, Bidding & Watchlist (`backend/app/api/v1/endpoints/auctions.py`)
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/categories` | Public | List all categories |
| `GET` | `/api/v1/auctions` | Optional | Filter/sort/paginate approved auctions (`status`, `category`, `q`, `sort`) |
| `GET` | `/api/v1/auctions/my/bids` | User | Current user's latest 50 bids |
| `GET` | `/api/v1/auctions/{auction_id}` | Optional | Full auction detail, images, seller info, and bid history |
| `POST` | `/api/v1/auctions/{auction_id}/bids` | Buyer/Seller/Admin | Place authoritative bid; triggers anti-snipe & WS broadcast |
| `GET` | `/api/v1/watchlist` | User | List watched auctions |
| `POST` | `/api/v1/auctions/{auction_id}/watch` | User | Add auction to watchlist |
| `DELETE` | `/api/v1/auctions/{auction_id}/watch` | User | Remove auction from watchlist |
| `POST` | `/api/v1/reports` | User | Submit moderation report |

### Seller Studio (`backend/app/api/v1/endpoints/seller.py`)
All endpoints require `seller` or `admin` role.
| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/seller/listings` | List seller's own listings & auctions |
| `POST` | `/api/v1/seller/listings` | Create listing + images + auction |
| `PATCH` | `/api/v1/seller/listings/{listing_id}` | Update listing/auction (blocked if `bid_count > 0`) |
| `POST` | `/api/v1/seller/listings/{listing_id}/publish` | Publish draft (`approved` or `pending_review` per config) |
| `POST` | `/api/v1/seller/uploads` | Upload image (`image/*`, max `MAX_UPLOAD_SIZE_MB`) to `./uploads` |
| `GET` | `/api/v1/seller/orders` | List orders for seller's sold auctions |
| `PATCH` | `/api/v1/seller/orders/{order_id}/fulfillment` | Update shipping status & `tracking_number` |

### Orders & Payments (`backend/app/api/v1/endpoints/orders.py`)
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/orders` | User | List buyer's won orders |
| `POST` | `/api/v1/orders/{order_id}/checkout` | Buyer | Initiate checkout for won order |
| `POST` | `/api/v1/orders/webhook/provider` | HMAC Header | Process payment provider webhook (`x-webhook-signature`) |
| `POST` | `/api/v1/orders/{order_id}/sandbox-confirm` | Buyer | Dev-only shortcut to confirm `mock_sandbox` payment |
| `POST` | `/api/v1/orders/{order_id}/refund` | Seller/Admin | Issue refund for a paid order |

### AI & Notifications (`backend/app/api/v1/endpoints/ai.py`, `notifications.py`)
| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/ai/listing-assist` | Seller/Admin | Generate title, description, category & keywords |
| `POST` | `/api/v1/ai/search` | Optional | Natural-language search over approved auctions |
| `POST` | `/api/v1/ai/price-estimate` | Seller/Admin | Interquartile price estimate from `sold` auctions (`>= 2` comparables) |
| `GET` | `/api/v1/notifications` | User | List latest 50 notifications |
| `POST` | `/api/v1/notifications/{notification_id}/read` | User | Mark single notification read |
| `POST` | `/api/v1/notifications/read-all` | User | Mark all notifications read |

### Admin & Governance (`backend/app/api/v1/endpoints/admin.py`)
All endpoints require `admin` role.
- `GET /api/v1/admin/stats` — Platform KPIs & GMV
- `GET /api/v1/admin/users` & `PATCH /api/v1/admin/users/{user_id}` — Manage users
- `GET /api/v1/admin/moderation` & `POST /api/v1/admin/moderation/{listing_id}` — Approve/reject listings
- `POST /api/v1/admin/auctions/{auction_id}/cancel` — Cancel auction
- `GET /api/v1/admin/reports` & `PATCH /api/v1/admin/reports/{report_id}` — View/resolve reports
- `GET /api/v1/admin/risk-signals` & `PATCH /api/v1/admin/risk-signals/{signal_id}` — Review risk signals
- `GET /api/v1/admin/orders` & `GET /api/v1/admin/audit-logs` — Inspect orders and audit trail

---

## 6. Frontend Architecture

- **Routing (`frontend/src/App.tsx`)**:
  - Public: `/marketplace`, `/auctions/:id`, `/login`, `/register` (`/` redirects to `/marketplace`).
  - Authenticated: `/watchlist`, `/orders`, `/notifications`, `/profile`.
  - Role-restricted: `/seller` (`seller`/`admin`), `/admin` (`admin`).
  - Mobile bottom tab bar (`IonTabBar`) appears on small screens (`md:hidden`); desktop navigation lives in `AppShell.tsx`.
- **API Client (`frontend/src/services/api.ts`)**:
  - Reads `VITE_API_BASE_URL` (default `http://localhost:8000/api/v1`) and `VITE_WS_BASE_URL` (default `ws://localhost:8000/api/v1`).
  - Attaches `Authorization: Bearer <accessToken>` on every request.
  - On `401`, queues concurrent requests behind a single `POST /auth/refresh` call and retries automatically; clears auth state if refresh fails.
- **State (`frontend/src/store/useAuthStore.ts`)**:
  - Persists `user`, `accessToken`, `refreshToken`, `darkMode`, and `recentlyViewedIds` (up to 8) in `localStorage`.
- **WebSockets (`frontend/src/hooks/useAuctionWebSocket.ts`)**:
  - Connects per auction detail view, sends `"ping"` every 20s, updates TanStack Query cache on `bid_accepted` / `auction_closed`, displays a 6-second anti-snipe banner, and reconnects with exponential backoff (max 10s).

---

## 7. Environment Configuration

Copy `.env.example` to `.env` at the repository root when running Docker Compose or overriding defaults:

| Variable | Default (`config.py` / `.env.example`) | Purpose |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `development` | `development`, `test`, or `production` |
| `DATABASE_URL` | `sqlite:///./auction_dev.db` (local) / PostgreSQL (Docker) | SQLAlchemy connection string |
| `REDIS_URL` | `None` (local) / `redis://redis:6379/0` (Docker) | Optional Redis URL; falls back to in-memory cache |
| `BACKEND_CORS_ORIGINS` | `http://localhost:5173,http://localhost:8100,capacitor://localhost,http://localhost,https://localhost` | Allowed CORS origins (includes web + iOS/Android Capacitor) |
| `SECRET_KEY` | Dev insecure default in `config.py` | **Must** be replaced with a strong random hex key in production |
| `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` | `30` / `7` | JWT lifetimes |
| `MODERATION_REQUIRED_BEFORE_PUBLISH` | `false` | If `true`, published seller listings go to `pending_review` |
| `PAYMENT_PROVIDER` / `PAYMENT_WEBHOOK_SECRET` | `mock_sandbox` / `whsec_mock_secret_replace_in_prod` | Payment provider and HMAC secret |
| `AI_PROVIDER` / `AI_MODEL` / `AI_API_KEY` | `mock` / `mock-auction-v1` / `""` | AI service configuration |
| `VITE_API_BASE_URL` / `VITE_WS_BASE_URL` | `http://localhost:8000/api/v1` / `ws://localhost:8000/api/v1` | Baked into Vite frontend at build time |

---

## 8. Step-by-Step Installation & Running (Beginner Guide)

### Option A: Local Development (No Docker Required)

#### 1. Start the Backend (Terminal 1)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- On first startup, the backend automatically creates SQLite (`backend/auction_dev.db`) and seeds demo data.
- API docs: **http://localhost:8000/docs** | Health: **http://localhost:8000/health**

#### 2. Start the Frontend Web App (Terminal 2)
```bash
cd frontend
npm install
npm run dev
```
- Open **http://localhost:5173** in your browser.

### Demo Accounts (Auto-Seeded in Development)
| Role | Email | Password |
| :--- | :--- | :--- |
| **Buyer** | `buyer@aurelia.demo` | `BuyerPass123!` |
| **Seller** | `seller@aurelia.demo` | `SellerPass123!` |
| **Admin** | `admin@aurelia.demo` | `AdminPass123!` |

### Option B: Running on Android & iOS (Capacitor)

> **Important:** Vite bakes `VITE_API_BASE_URL` and `VITE_WS_BASE_URL` into `frontend/dist/` at **build time**. Keep backend running with `--host 0.0.0.0 --port 8000`.

- **Android Emulator** (`10.0.2.2` maps to your host Mac's `localhost`):
  1. Ensure Android Studio & an AVD (Device Manager) are installed and `ANDROID_HOME` is set.
  2. Build and sync with the emulator URL:
     ```bash
     cd frontend
     VITE_API_BASE_URL=http://10.0.2.2:8000/api/v1 VITE_WS_BASE_URL=ws://10.0.2.2:8000/api/v1 npm run build
     npx cap sync android
     npx cap open android
     ```
  3. Click **Run (▶)** in Android Studio.
  *(Note: `frontend/android/app/src/main/AndroidManifest.xml` has `android:usesCleartextTraffic="true"` and `frontend/capacitor.config.ts` uses `androidScheme: 'http'` so local HTTP requests are permitted.)*

- **iOS Simulator (macOS)**:
  1. Ensure **Xcode** (with iOS Simulator runtime) and **CocoaPods** (`brew install cocoapods` or `sudo gem install cocoapods`) are installed.
  2. Build and copy web assets with `localhost`:
     ```bash
     cd frontend
     npm run build
     npx cap copy ios
     npx cap open ios
     ```
  3. Select an iPhone simulator in Xcode and click **Run (▶)**.
  *(Note: `frontend/ios/App/App/Info.plist` includes `NSAppTransportSecurity` -> `NSAllowsArbitraryLoads: true` and `UIApplicationSceneManifest` for iOS 27.2+ `UIScene` lifecycle compatibility, and `IPHONEOS_DEPLOYMENT_TARGET` is set to `15.0`.)*

- **Physical iPhone over USB**:
  1. Enable **Developer Mode** on the iPhone and select your Apple ID under **Signing & Capabilities** in Xcode.
  2. Find your Mac's Wi-Fi IP (`ipconfig getifaddr en0`) and build with that IP:
     ```bash
     cd frontend
     VITE_API_BASE_URL=http://<MAC_IP>:8000/api/v1 VITE_WS_BASE_URL=ws://<MAC_IP>:8000/api/v1 npm run build
     npx cap copy ios
     ```

---

## 9. Docker Setup

`infrastructure/docker-compose.yml` defines 4 services:
- **`postgres`** (`postgres:16-alpine`, port `5432`) with healthcheck (`pg_isready`) and persistent volume `postgres_data`.
- **`redis`** (`redis:7-alpine`, port `6379`) with healthcheck (`redis-cli ping`).
- **`backend`** (builds `backend/Dockerfile`, port `8000`, runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000`).
- **`frontend`** (builds `frontend/Dockerfile`, port `5173`, runs Vite dev server).

```bash
cp .env.example .env
docker compose -f infrastructure/docker-compose.yml up --build
```

*(Note: `infrastructure/nginx/default.conf` is provided as a reverse-proxy template for `/api/`, `/api/v1/ws/`, `/uploads/`, and `/`, but an `nginx` service is not currently wired into `docker-compose.yml`.)*

---

## 10. Testing Guide

### Backend Tests (Pytest)
Configured in `backend/pytest.ini` and `backend/tests/conftest.py` (uses isolated in-memory SQLite per test):
```bash
cd backend
.venv/bin/pytest -v
```
Test coverage across 3 files:
- `tests/test_auth_rbac.py`: Registration, email verification, refresh-token rotation & reuse revocation, login 429 rate limiting, RBAC boundaries.
- `tests/test_bidding_engine.py`: Self-bid rejection, minimum increment validation, idempotency deduplication, anti-sniping extension, auction closure (`sold`), and 2-thread concurrent bid integrity.
- `tests/test_orders_ai_admin.py`: End-to-end listing -> bid -> close -> checkout -> webhook signature check -> sandbox confirm -> fulfillment; AI listing assist, search, price estimate; WebSocket connect & ping/pong.

### Frontend Tests & TypeScript Build (Vitest)
```bash
cd frontend
npm test        # Runs Vitest (currently 5 unit tests in src/test/format.test.tsx)
npm run build   # Runs TypeScript check (tsc) + Vite production bundle
```

---

## 11. Debugging & Maintenance

- **Android app can't reach backend / network error on register**:
  - Verify `10.0.2.2:8000` (not `localhost:8000`) was baked into `frontend/android/app/src/main/assets/public/assets/*.js`.
  - Never run `npm run cap:android` without `VITE_API_BASE_URL=http://10.0.2.2:8000/api/v1`, or it will overwrite the emulator URL with `localhost`.
- **iOS `EXC_BREAKPOINT` on launch or `IPHONEOS_DEPLOYMENT_TARGET` errors**:
  - Ensure `UIApplicationSceneManifest` is in `Info.plist`, `SceneDelegate` is in `AppDelegate.swift`, and `IPHONEOS_DEPLOYMENT_TARGET = 15.0` in `Podfile`, `App.xcodeproj`, and `Pods.xcodeproj`.
- **CORS errors**:
  - Check `BACKEND_CORS_ORIGINS` in `backend/app/core/config.py` or `.env`.
- **`429 Too Many Requests` during login testing**:
  - Wait `RATE_LIMIT_LOGIN_WINDOW_SECONDS` (`300s`) or restart the backend if using the in-memory cache.
- **Reset & Re-seed Local Dev Database**:
  ```bash
  cd backend
  source .venv/bin/activate
  python -m app.utils.seed
  ```

---

## 12. Deployment

Before deploying to production (see also [DEPLOYMENT_AND_MOBILE.md](file:///Users/saawan/.gemini/antigravity/scratch/auction-platform/docs/DEPLOYMENT_AND_MOBILE.md)):
1. Set `ENVIRONMENT=production`, `DEBUG=false`, and a strong random `SECRET_KEY`.
2. Use managed **PostgreSQL** and **Redis** (do not rely on SQLite or in-memory cache in production).
3. Build the frontend as static files (`npm run build` -> `frontend/dist`) and serve behind **Nginx** or a CDN rather than `frontend/Dockerfile`'s Vite dev server.
4. Configure **TLS/HTTPS** on Nginx (see `infrastructure/nginx/default.conf` for WebSocket `Upgrade` headers).
5. Replace mock/local adapters (Stripe, SMTP/SES, S3/GCS, Redis Pub/Sub for multi-worker WebSockets, real LLM provider).

---

## 13. Incomplete, Mocked & Placeholder Features

The following features are currently mocked, stubbed, or missing in the codebase and must be completed before a real production launch:

### Backend Gaps
1. **Payments (`backend/app/services/payment_service.py`)**: `get_payment_provider()` always returns `MockSandboxPaymentProvider`. Stripe integration, bid deposits (`ENABLE_BID_DEPOSITS`), escrow (`ENABLE_ESCROW`), auto-charging (`ENABLE_AUTO_CHARGING`), and seller payouts (`ENABLE_PAYOUTS`) are not implemented.
2. **AI Providers (`backend/app/ai/service.py`)**: `get_ai_provider()` always returns `MockAIProvider` (deterministic regex/keyword logic); OpenAI and Gemini integrations are not implemented even if `AI_API_KEY` is provided.
3. **Email Delivery (`backend/app/services/email_service.py`)**: Only `LocalConsoleEmailAdapter` (logs to stdout + in-memory `outbox`) is implemented; `SMTP_*` settings are unused.
4. **Object Storage (`backend/app/api/v1/endpoints/seller.py`)**: Uploads are saved to local `./uploads` disk; no S3/GCS cloud storage adapter exists.
5. **Multi-Worker WebSockets (`backend/app/websocket/manager.py`)**: Rooms are stored in-process in memory; no Redis Pub/Sub fanout exists for horizontal scaling.
6. **Order Expiration Automation**: `Order.payment_deadline` is only checked lazily during `initiate_checkout`, not proactively expired by `run_auction_reconciler`.
7. **Empty `backend/app/repositories/`**: No repository classes exist; DB queries reside in services and endpoints.

### Frontend Gaps
1. **Missing Auth UI Routes (`frontend/src/App.tsx`)**: No `/verify-email` page, no forgot-password / password-reset UI, and no 404/fallback route. (`frontend/src/routes/` and `frontend/src/assets/` are empty.)
2. **Admin Reports Resolution (`frontend/src/pages/AdminDashboardPage.tsx`)**: Reports are displayed read-only; `adminApi.resolveReport` in `api.ts` is not wired to any UI control.
3. **Seller Listing Form Limitations (`frontend/src/pages/SellerDashboardPage.tsx`)**: Uses a single `imageUrl` text input instead of file upload (`/seller/uploads`) or multi-image management; `starts_at` is hardcoded to `now`; `keywords` has no manual input; no edit/cancel listing UI.
4. **Profile Editing (`frontend/src/pages/ProfilePage.tsx`)**: Does not expose `phone`, `avatar_url`, `email_verified` badge, or error feedback on save.
5. **Notifications & Reporting UX**: Clicking a notification in `NotificationsPage.tsx` marks it read without navigating to `n.link`; `AuctionDetailPage.tsx` sends a hardcoded report reason/details without user input or confirmation toast; `OrdersPage.tsx` silently falls back to a hardcoded shipping address if left blank.
6. **Test Coverage (`frontend/src/test/`)**: Only `format.test.tsx` (5 tests) exists; pages, stores, WebSocket hooks, and API interceptors have no automated frontend tests.
