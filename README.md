# SALMAN PREMIUM STORE

Telegram Mini App + Flask backend + MySQL database + manual admin-managed service fulfilment.

## Included in this starter
- Mobile-first dark green storefront with Home, Service, Orders, Funds and Settings tabs
- Telegram WebApp `initData` HMAC verification
- Local demo login for preview (disable before deployment)
- Admin login, category/service creation, manual order status updates
- Deposit requests with manual admin approval and wallet credit
- Wallet balance deduction when an order is placed; refund when admin marks an order Cancelled
- MySQL-ready SQLAlchemy configuration (SQLite fallback for local preview)

This is a starter project, not a copy of the original bot's private source code. Add only legitimate services that you are authorized to provide. It does not automate actions on third-party social platforms.

## 1. Run locally
1. Install Python 3.10+.
2. Copy `.env.example` to `.env`.
3. Set a strong `SECRET_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD`.
4. For a quick local browser preview, leave `ALLOW_DEMO_LOGIN=1`.
5. Run:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python seed.py
python app.py
```

Open `http://127.0.0.1:5000`. Admin login is available from Settings → Admin Panel Login.

## 2. Connect Telegram
1. Create a bot using Telegram's official @BotFather.
2. Put its token in `BOT_TOKEN`.
3. Host this app on HTTPS.
4. Configure the bot's Main Mini App URL in @BotFather to your deployed HTTPS URL.
5. Set `WEBAPP_URL` to your deployed HTTPS URL and set a random `TELEGRAM_WEBHOOK_SECRET`.
6. Set the bot webhook to `https://YOUR-APP.onrender.com/telegram/webhook` using Telegram Bot API `setWebhook`, including `secret_token` equal to `TELEGRAM_WEBHOOK_SECRET`.
7. Send `/start` to the bot and tap **Open Store**. Telegram identity is verified on the server using `initData`.

## 3. MySQL
Create a MySQL database and set `DATABASE_URL` in the hosting environment:

```text
mysql+pymysql://DB_USER:DB_PASSWORD@DB_HOST:3306/DB_NAME?charset=utf8mb4
```

Do not commit `.env` or publish your bot token/password.

## 4. Deploy on Render
- Push this folder to a GitHub repository.
- Create a Render **Web Service** connected to that repository.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Add environment variables: `BOT_TOKEN`, `DATABASE_URL`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `SECRET_KEY`, `WEBAPP_URL`, `TELEGRAM_WEBHOOK_SECRET`.
- Set `ALLOW_DEMO_LOGIN=0` for production.
- Add a persistent MySQL provider/database and use its connection URL. The app's SQLite fallback is only for local testing; ephemeral hosting filesystems are not a production database.

## 5. Important before accepting real payments
- This starter records payment references; it does not verify payments automatically.
- Admin must verify each transaction in the official payment account before approving a deposit.
- Add your own payment instructions and support contacts before launch.
- Test order cancellation/refunds and admin permissions before real use.

## Current API
- `POST /api/login/telegram`
- `GET /api/catalog`, `GET /api/me`, `GET /api/orders`
- `POST /api/orders`, `POST /api/deposits`
- `POST /api/admin/login`, `GET /api/admin/summary`
- `POST /api/admin/categories`, `POST /api/admin/services`
- `POST /api/admin/orders/<id>/status`
- `POST /api/admin/deposits/<id>/approve`

## Next development steps
1. Configure payment instructions per method in Admin Panel.
2. Add service edit/delete and user search tools.
3. Add notification messages through Telegram Bot API.
4. Add proper CSRF/rate limiting, audit logs, database migrations and automated tests before public launch.
