# BookIt — Service Booking & Order Management System

A full-stack mini booking platform. **Customers** browse services, book a time slot, track their bookings and cancel eligible ones. **Admins** manage the service catalogue and move every booking through its lifecycle.

Built for the Fourteen Zones Technology Full-Stack Developer assessment.

| | |
|---|---|
| **Backend** | Python 3.11+, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, PostgreSQL, JWT + RBAC |
| **Frontend** | React 19, TypeScript (strict), Vite, Tailwind CSS v4, React Router, react-hook-form + zod |
| **Infra** | Docker / Docker Compose, GitHub Actions CI |
| **Docs** | Swagger UI at `/docs`, [ER diagram](docs/ER_DIAGRAM.md), [architecture & decisions](docs/ARCHITECTURE.md), [OpenAPI JSON](docs/openapi.json) |

## Quick start (Docker — recommended)

```bash
git clone <repo-url> booking-system && cd booking-system
docker compose up --build
```

| What | URL |
|---|---|
| Web app | http://localhost:5173 |
| API + Swagger UI | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

On first start the backend container applies the Alembic migrations, creates the admin account and loads demo data (8 services, 2 customers, 6 sample bookings in different states). No `.env` is needed; copy `.env.example` to `.env` only to change values.

### Demo credentials

| Role | Email | Password |
|---|---|---|
| Admin | `admin@example.com` | `Admin@12345` |
| Customer | `customer@example.com` | `Customer@123` |
| Customer | `sita@example.com` | `Customer@123` |

New sign-ups are always customers. (Change the admin credentials via `ADMIN_EMAIL` / `ADMIN_PASSWORD` for any real deployment.)

## Running without Docker

Requires Python 3.11+, Node 20+, and a PostgreSQL 14+ database.

```bash
cp .env.example .env            # DATABASE_URL points at localhost:5432 by default

# --- backend ---
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head            # create the schema
python -m app.scripts.seed      # admin user (+ demo data when SEED_DEMO_DATA=true)
uvicorn app.main:app --reload   # http://localhost:8000/docs

# --- frontend (new terminal) ---
cd frontend
npm install
npm run dev                     # http://localhost:5173  (API URL: VITE_API_URL, default http://localhost:8000/api/v1)
```

A throw-away database for local use: `docker run -d -p 5432:5432 -e POSTGRES_USER=booking -e POSTGRES_PASSWORD=booking -e POSTGRES_DB=booking postgres:16-alpine`

## Tests

```bash
cd backend
pytest                                   # 92 tests, SQLite, no setup needed
pytest --cov=app                         # coverage (≈92 %)
TEST_DATABASE_URL=postgresql+psycopg://booking:booking@localhost:5432/booking_test pytest   # same suite on PostgreSQL
ruff check app tests                     # lint

cd ../frontend
npm test                                 # Vitest unit tests
npm run typecheck && npm run build
```

End-to-end browser test (needs the stack running with demo data): `pip install playwright && playwright install chromium && python scripts/e2e_screenshots.py` — drives register → book → slot-full → cancel → admin CRUD → status changes → mobile layout, and regenerates the screenshots below.

## Features

**Authentication & authorisation** — registration, login (bcrypt hashing, JWT access tokens with expiry), role-based access (`CUSTOMER` / `ADMIN`) on every protected endpoint and on every frontend route. Expired/tampered tokens are rejected with distinct error codes; roles are re-read from the DB on each request.

**Customers** — browse/search/filter/sort services (public), view details, book a service with date/time + contact details + notes, see their booking history with status filter and pagination, view a booking's status history, cancel eligible bookings, dashboard with counts and upcoming bookings.

**Admins** — create / edit / pause / deactivate services and manage pricing & availability; see **all** bookings with filters (status, date range, free-text customer/service search), sorting and pagination; move bookings through valid status transitions with an optional note; dashboard with revenue and status breakdown; list users.

### Booking status rules

```
PENDING ──► CONFIRMED ──► IN_PROGRESS ──► COMPLETED
   │            │
   └────────────┴────────► CANCELLED
```

Anything else (e.g. `PENDING → COMPLETED`, or re-opening a `CANCELLED`/`COMPLETED` booking) is rejected with `409 invalid_status_transition`. Other rules enforced by the API:

* Start time must be ≥ 30 min ahead, ≤ 180 days ahead, on a 15-minute boundary, and carry a timezone offset.
* Each service has a capacity per time slot; the slot count is checked under a row lock so concurrent requests can't over-book. A customer can't book the same service/time twice.
* Customers can cancel only `PENDING`/`CONFIRMED` bookings, at least 2 h before the start (configurable). Other customers' bookings look like `404`.
* The price is snapshotted onto the booking; every status change is recorded in an audit history.

(All thresholds are env-configurable — see `.env.example`.)

## API overview

Full interactive docs: **http://localhost:8000/docs** (click *Authorize*, enter the email as *username*). Machine-readable spec: [`docs/openapi.json`](docs/openapi.json). Base path `/api/v1`.

| Module | Endpoint | Access |
|---|---|---|
| Auth | `POST /auth/register` · `POST /auth/login` · `GET /auth/me` | public · public · any user |
| Services | `GET /services` (search `q`, `category`, `min_price`, `max_price`, `available_only`, `sort_by`, `order`, `page`, `page_size`) · `GET /services/{id}` · `GET /services/categories` | public |
| | `POST /services` · `PUT`/`PATCH /services/{id}` · `DELETE /services/{id}` (soft delete) | admin |
| Bookings | `POST /bookings` | customer |
| | `GET /bookings` (filters `status`, `date_from`, `date_to`) · `GET /bookings/summary` · `GET /bookings/{id}` · `POST /bookings/{id}/cancel` | owner (admin may read any) |
| Admin | `GET /admin/bookings` (filters `status`, `date_from`, `date_to`, `service_id`, `customer_id`, `q`) · `GET /admin/bookings/{id}` · `PATCH /admin/bookings/{id}/status` · `GET /admin/stats` | admin |
| Users | `GET /users` (filters `q`, `role`, `is_active`) | admin |

Every list returns `{ items, total, page, page_size, pages }`. Every error returns `{ "error": { "code", "message", "details" } }`.

Example:

```bash
TOKEN=$(curl -s localhost:8000/api/v1/auth/login -H 'content-type: application/json' \
  -d '{"email":"customer@example.com","password":"Customer@123"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

curl -s localhost:8000/api/v1/bookings -H "authorization: Bearer $TOKEN" \
  -H 'content-type: application/json' \
  -d '{"service_id":1,"scheduled_at":"2026-12-20T10:00:00+05:45","contact_phone":"+977 9800000000","notes":"Ring the bell"}'
```

## Project structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/            # routers + dependencies (auth, RBAC)
│   │   ├── core/           # config, security (JWT/bcrypt), exceptions, logging
│   │   ├── db/             # engine/session, base, UTC datetime type
│   │   ├── domain/         # pure booking rules (state machine)
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic request/response models
│   │   ├── usecases/       # business logic, one transaction per operation
│   │   └── scripts/seed.py # admin + demo data (idempotent)
│   ├── alembic/            # migrations
│   └── tests/
├── frontend/src/
│   ├── auth/               # auth context, protected routes
│   ├── components/         # reusable UI (Button, Input, Modal, Pagination, …)
│   ├── hooks/ lib/         # data fetching, API client, formatting
│   └── pages/ (+ admin/)   # the 10 required screens (+ admin users)
├── docs/                   # ER diagram, architecture, OpenAPI, screenshots
├── scripts/                # end-to-end browser test
├── docker-compose.yml
└── .env.example
```

## Screenshots

| Services | Service details |
|---|---|
| ![Service listing](docs/screenshots/01-service-listing.png) | ![Service details](docs/screenshots/03-service-details.png) |
| **Booking creation** | **My bookings** |
| ![Booking create](docs/screenshots/07-booking-create.png) | ![My bookings](docs/screenshots/08-my-bookings.png) |
| **Customer dashboard** | **Slot full (business rule)** |
| ![Customer dashboard](docs/screenshots/09-customer-dashboard.png) | ![Slot full](docs/screenshots/10-slot-full-error.png) |
| **Admin dashboard** | **Admin service management** |
| ![Admin dashboard](docs/screenshots/12-admin-dashboard.png) | ![Admin services](docs/screenshots/13-admin-services.png) |
| **Admin booking management** | **Status change with note** |
| ![Admin bookings](docs/screenshots/15-admin-bookings.png) | ![Status change](docs/screenshots/16-admin-status-change.png) |
| **Login / validation** | **Mobile** |
| ![Login error](docs/screenshots/04-login-error.png) | ![Mobile](docs/screenshots/19-mobile-services.png) |

More in [`docs/screenshots/`](docs/screenshots/) (registration validation, booking history modal, user list, empty states, mobile menu).

## Database

See [docs/ER_DIAGRAM.md](docs/ER_DIAGRAM.md): `users`, `services`, `bookings`, plus an append-only `booking_status_history`. Foreign keys, CHECK constraints, indexes and `created_at`/`updated_at` timestamps are all defined in the models and the Alembic migration (`alembic check` confirms the two never drift).

## Architecture & technical decisions

Summarised in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): layering, why the role is read from the DB instead of the token, how over-booking is prevented, the state machine, error contract, trade-offs, and what I'd do next (Redis cache, background notifications, WebSockets and refresh tokens were *not* implemented).

## Deployment

Not deployed by me; the project runs locally with one command. To deploy: the backend image (`backend/Dockerfile`) works on Render / Railway / Fly with a managed PostgreSQL and these env vars: `DATABASE_URL`, `SECRET_KEY` (32+ random chars; `ENVIRONMENT=production` refuses a weak one), `CORS_ORIGINS` (the frontend URL), `ADMIN_EMAIL`, `ADMIN_PASSWORD`. The frontend is static: build with `VITE_API_URL=https://<api-host>/api/v1 npm run build` and host `dist/` on Vercel/Netlify (SPA fallback to `index.html`).
