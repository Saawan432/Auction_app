# Aurelia — Enterprise Cross-Platform Auction Marketplace

A production-oriented auction marketplace running across **Web, Android, and iOS** from a single **Ionic React + TypeScript** codebase, powered by a **FastAPI + SQLAlchemy 2.x + PostgreSQL + Redis** backend.

---

## Architecture Overview

- **Frontend (`frontend/`)**: Ionic 8 + React 18 + TypeScript, Ionic React Router, Capacitor 6 (Android & iOS), Tailwind CSS, Zustand, TanStack Query, React Hook Form + Zod, Axios (with automatic refresh-token rotation), and WebSockets.
- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.x ORM, Alembic migrations, PostgreSQL (with `SELECT ... FOR UPDATE` row locking + optimistic `version` concurrency control), Redis (rate limiting & caching with automatic in-memory fallback for local dev), JWT access/refresh tokens, and WebSockets.
- **AI Service Layer (`backend/app/ai/`)**: Provider-agnostic service with a safe deterministic `MockAIProvider` for local development (Listing Assistant, Natural-Language Search over real DB records, Comparable Price Estimates, and Risk Signal flagging).
- **Payments (`backend/app/services/payment_service.py`)**: Provider abstraction with `MockSandboxPaymentProvider`, HMAC-SHA256 webhook signature verification, idempotency keys, and refund workflow.

---

## Quick Start (Docker Compose — Recommended for PostgreSQL + Redis)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL, Redis, FastAPI Backend, and Vite Frontend:
   ```bash
   docker compose -f infrastructure/docker-compose.yml up --build
   ```
3. Open:
   - **Web App**: http://localhost:5173
   - **API Docs (Swagger)**: http://localhost:8000/docs
   - **Health Check**: http://localhost:8000/health

---

## Quick Start (Local Development without Docker)

If you don't have Docker/PostgreSQL/Redis installed locally, the backend automatically supports SQLite + in-memory rate-limiting/caching for local development, while keeping PostgreSQL + Alembic ready for staging/production.

### 1. Backend Setup (Python)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Start FastAPI server (auto-seeds demo data on first boot)
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup (Ionic React)
```bash
cd frontend
npm install
npm run dev
```

---

## Demo Accounts (Seeded Automatically in Development)

| Role | Email | Password |
| :--- | :--- | :--- |
| **Buyer** | `buyer@aurelia.demo` | `BuyerPass123!` |
| **Seller** | `seller@aurelia.demo` | `SellerPass123!` |
| **Admin** | `admin@aurelia.demo` | `AdminPass123!` |

> Note: All seeded listings are prefixed with `[DEMO]` and marked `is_demo=true`.

---

## Database Migrations & Resetting Dev Data

```bash
cd backend
source .venv/bin/activate

# Apply migrations
alembic upgrade head

# Create a new migration after editing SQLAlchemy models
alembic revision --autogenerate -m "describe_change"

# Reset and re-seed local development data
python -m app.utils.seed
```

---

## Running Automated Tests

### Backend (Pytest)
```bash
cd backend
.venv/bin/pytest -v
```
Covers: registration, email verification, refresh-token rotation & reuse detection, login rate limiting, RBAC boundaries, bidding validation, idempotency, anti-sniping extensions, concurrent simultaneous bids, auction closure, order checkout, webhook signature verification, AI services, and WebSockets.

### Frontend (Vitest + TypeScript Build)
```bash
cd frontend
npm test
npm run build
```

---

## Android & iOS Mobile Builds (Capacitor)

The `frontend/android` and `frontend/ios` native projects are pre-configured via Capacitor 6.

```bash
cd frontend
npm run build
npx cap sync

# Open in Android Studio
npx cap open android

# Open in Xcode (macOS with CocoaPods installed)
npx cap open ios
```

> **Mobile API URL Note**: When testing on an Android Emulator, set `VITE_API_BASE_URL=http://10.0.2.2:8000/api/v1` and `VITE_WS_BASE_URL=ws://10.0.2.2:8000/api/v1` before running `npm run build && npx cap sync`.

---

## What is Mocked vs. Production-Ready

- **Mocked / Sandbox in Local Dev**:
  - `LocalConsoleEmailAdapter`: Logs verification/reset emails to stdout instead of sending SMTP/SES.
  - `MockSandboxPaymentProvider`: Simulates checkout & HMAC-signed webhooks without charging cards. Bid deposits, escrow, auto-charging, and payouts remain disabled by default.
  - `MockAIProvider`: Deterministic local AI implementation when `AI_API_KEY` is unset.
- **See [docs/DEPLOYMENT_AND_MOBILE.md](file:///Users/saawan/.gemini/antigravity/scratch/auction-platform/docs/DEPLOYMENT_AND_MOBILE.md)** for the full production launch checklist, security hardening steps, and troubleshooting guide.
# Auction_app
