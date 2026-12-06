# Production Deployment, Mobile Builds & Troubleshooting

## 1. Python & PostgreSQL Quick Primer (For React Developers)

- **Virtual Environment (`.venv`)**: Think of `.venv` like `node_modules` isolated per project. Always activate it (`source backend/.venv/bin/activate`) before running `uvicorn`, `alembic`, or `pytest`.
- **SQLAlchemy + Alembic**: SQLAlchemy defines your database tables as Python classes (`backend/app/models/`). Alembic is the migration tool (similar to Prisma Migrate). Run `alembic upgrade head` whenever pulling schema changes.
- **Pydantic Schemas (`backend/app/schemas/`)**: Similar to Zod in TypeScript — they validate incoming JSON payloads and serialize outgoing responses.

---

## 2. Production Launch Checklist & Security Limitations

Before deploying to production, complete the following:

1. **Secrets & Environment**:
   - Set `ENVIRONMENT=production` and `DEBUG=false`.
   - Generate a strong random `SECRET_KEY` (`openssl rand -hex 32`).
   - Configure a managed PostgreSQL 16+ instance (`DATABASE_URL=postgresql+psycopg://...`) and Redis (`REDIS_URL=redis://...`).
2. **Payments**:
   - Replace `mock_sandbox` with a verified production provider (e.g., Stripe) in `backend/app/services/payment_service.py`.
   - Note that `/orders/{order_id}/sandbox-confirm` is automatically disabled when `ENVIRONMENT=production`.
   - Keep `ENABLE_BID_DEPOSITS`, `ENABLE_ESCROW`, `ENABLE_AUTO_CHARGING`, and `ENABLE_PAYOUTS` set to `false` until legal/compliance and KYC workflows are configured.
3. **Email & Object Storage**:
   - Swap `LocalConsoleEmailAdapter` for SMTP/SES/SendGrid.
   - Replace local `./uploads` storage with S3/GCS signed uploads for multi-instance deployments.
4. **Cross-Instance WebSockets**:
   - In multi-replica deployments, connect `AuctionWebSocketManager` to Redis Pub/Sub so `bid_accepted` events fan out across all backend pods.
5. **TLS & Reverse Proxy**:
   - Terminate HTTPS/WSS at Nginx or your cloud load balancer (`infrastructure/nginx/default.conf` includes WebSocket `Upgrade` headers).

---

## 3. Capacitor Android & iOS Build Guide

### Android
1. Install Android Studio and Android SDK 34+.
2. Build web assets & sync:
   ```bash
   cd frontend
   npm run cap:sync
   npx cap open android
   ```
3. Click **Run** in Android Studio to launch on an emulator or physical device.

### iOS (macOS)
1. Install Xcode and CocoaPods (`sudo gem install cocoapods`).
2. Install pods and sync:
   ```bash
   cd frontend
   npm run build
   npx cap sync ios
   cd ios/App && pod install
   npx cap open ios
   ```

---

## 4. Troubleshooting

- **`401 Unauthorized` on API calls**: Check that `VITE_API_BASE_URL` matches your running backend URL and your access token hasn't expired (the Axios interceptor will auto-refresh using `refresh_token`).
- **WebSocket shows `Reconnecting...`**: Ensure the backend is running on port `8000` and `VITE_WS_BASE_URL` uses `ws://` (local) or `wss://` (HTTPS production).
- **`429 Too Many Requests` on Login**: You exceeded 5 failed login attempts in 5 minutes. Wait 5 minutes or restart Redis/backend in local dev.
