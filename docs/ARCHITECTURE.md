# Architecture & technical decisions

## Overview

```
┌────────────────────┐   HTTPS/JSON + Bearer JWT   ┌──────────────────────────────┐      ┌────────────┐
│ React + TypeScript │ ─────────────────────────▶ │ FastAPI                      │ ───▶ │ PostgreSQL │
│ Vite · Tailwind    │ ◀───────────────────────── │  routers → use cases → ORM   │ ◀─── │ (Alembic)  │
└────────────────────┘                             └──────────────────────────────┘      └────────────┘
```

### Backend layering (`backend/app`)

| Layer | Folder | Responsibility |
|---|---|---|
| HTTP | `api/v1/endpoints`, `api/deps.py` | Parse/validate input, call one use case, shape the response. Authentication and role checks are dependencies, so a route can't forget them silently. |
| Business logic | `usecases/` | One function = one transaction (`create_booking`, `cancel_booking`, `admin_update_status` …). All queries live here, with eager loading to avoid N+1. |
| Domain rules | `domain/booking_rules.py` | The status state machine, cancellation rule and slot rule as **pure functions** (no DB), so they're trivially unit-testable. |
| Schemas | `schemas/` | Pydantic request/response models: validation, serialisation, and the OpenAPI docs. |
| Persistence | `models/`, `db/` | SQLAlchemy 2.0 models, session, naming conventions. |
| Cross-cutting | `core/` | Settings (env vars), JWT + password hashing, centralised exception handlers, logging. |

Routers stay thin; I deliberately did **not** add a separate repository layer on top of SQLAlchemy. For an app this size it would be a pass-through, and `select()` statements in the use cases are already readable and testable.

### Frontend (`frontend/src`)

* **Vite + React 19 + TypeScript (strict) + Tailwind v4.** Routing with React Router; forms with react-hook-form + zod (same rules as the API, plus server errors are mapped back onto the matching field).
* `lib/api.ts` is the only place that talks HTTP: attaches the token, turns the API's error envelope into a typed `ApiError`, and logs the user out on an authenticated 401.
* `auth/` holds the auth context and `ProtectedRoute` (role-aware: anonymous → `/login`, wrong role → own home). Admin pages are code-split so customers never download them.
* `components/ui.tsx` contains the reusable primitives (Button, Input, Modal, Pagination, StatusBadge, Empty/Error/Spinner states) so every page handles **loading, error and empty** states the same way.
* No data-fetching library: a ~30-line `useFetch` hook (stale-response safe) was enough, one less dependency to explain.

## Key decisions and trade-offs

**Authentication & authorisation**
* Passwords: **bcrypt**. Password length is capped at 72 bytes (bcrypt's real limit) rather than silently truncating.
* **JWT access token** (HS256, 60 min by default; `sub`, `iat`, `exp`, `type`). Expired and tampered tokens get distinct error codes (`token_expired` vs `invalid_token`).
* **The role is read from the database on every request, not from the token.** A demoted or deactivated user loses access immediately, and a forged `role` claim is worthless (there is a test for this).
* Public sign-up always creates a `CUSTOMER`; the client can't choose a role. The first admin comes from env vars via the seed script.
* Login errors are identical for "unknown email" and "wrong password", and a dummy bcrypt check runs for unknown emails, so neither the message nor the timing reveals which emails exist.
* Another customer's booking returns **404, not 403**, so booking ids can't be probed.
* Token storage: `localStorage`. Simple and fine for this scope, but XSS-exposed; the production-grade alternative is a short-lived access token plus an httpOnly-cookie refresh token (listed under "next steps").

**Booking business rules** (all enforced server-side; the UI mirrors them for fast feedback)
* **State machine:** `PENDING → CONFIRMED | CANCELLED`, `CONFIRMED → IN_PROGRESS | CANCELLED`, `IN_PROGRESS → COMPLETED`. `COMPLETED` and `CANCELLED` are final. Everything else returns `409 invalid_status_transition` with the list of allowed next statuses. The test suite checks all 25 (from, to) pairs.
* **No reopening:** the brief allows reopening only through an "explicitly defined administrative process". I chose to define it as *not supported*: the customer makes a new booking. That keeps the audit trail honest and the rules simple. Adding a dedicated admin `reopen` action later is a one-transition change.
* **Customer cancellation:** only `PENDING`/`CONFIRMED`, and not within `CANCELLATION_CUTOFF_HOURS` (default 2 h) of the start. Admins can cancel without the cut-off.
* **Capacity:** each service has `max_bookings_per_slot` (e.g. a salon with 3 stylists). A slot is "service + exact start time". The booking transaction takes a `SELECT … FOR UPDATE` lock on the service row before counting, so two concurrent requests cannot both take the last place. A customer also can't book the same service at the same time twice.
* **Time rules:** must start ≥ 30 min from now, ≤ 180 days ahead, on a 15-minute boundary. `scheduled_at` must carry a UTC offset (naive datetimes are rejected) and is stored/handled as UTC; the browser converts from the user's local time.
* **Price snapshot:** `total_price` is copied at booking time.
* **Audit trail:** every transition writes a `booking_status_history` row (who, when, optional note), shown in the booking detail view.
* **Deleting a service = deactivating it** (`DELETE` is a soft delete, idempotent). Customers stop seeing it; history stays intact. `is_available=false` is a separate "paused" state: still visible, not bookable.

**API design**
* Versioned under `/api/v1`. REST resources, correct status codes (`201`, `204`, `401`, `403`, `404`, `409`, `422`).
* **One error shape everywhere**: `{"error": {"code", "message", "details"}}`, produced by centralised handlers for domain errors, validation errors, HTTP errors, DB integrity errors and unexpected exceptions (the last never leaks internals).
* **Pagination / filtering / sorting** on every list: `page`, `page_size` (max 100), whitelisted `sort_by` + `order`, and a stable secondary sort on `id` so pages don't shuffle. Search escapes `%` and `_` so user input is matched literally.
* The service catalogue (`GET /services`, `/services/{id}`) is **public** (browse before signing up). Everything that changes data or shows personal data needs a token.
* Money is `Decimal`/`NUMERIC(10,2)` end to end.

**Database & transactions**
* Each use case commits once at the end; any exception rolls the session back (`get_db`). Booking creation inserts the booking and its first history row atomically.
* Integrity is enforced in the database too (CHECK, FK `RESTRICT`, unique email), not only in Python. An `IntegrityError` that slips through becomes a clean `409`.
* A small `UTCDateTime` type guarantees aware-UTC datetimes on PostgreSQL *and* SQLite, which lets the unit tests run on SQLite with zero setup while CI/Docker use PostgreSQL. The suite passes on both.

**Operability**
* Config only from environment variables (`pydantic-settings`); production mode refuses to start with the default `SECRET_KEY`.
* Structured request logging with a request id (`X-Request-ID` header echoed back); business events (booking created / cancelled / status changed) are logged at INFO.
* `GET /health` checks the database. The Docker image runs migrations, seeds, then starts uvicorn as a non-root user; Compose waits for Postgres to be healthy first.

## Testing strategy

* `backend/tests` – 92 pytest tests: pure unit tests for the state machine, and API-level tests for auth (expiry, tampering, role escalation), RBAC on every admin route, service CRUD/search/pagination, booking rules (past dates, capacity, duplicates, ownership, cancellation window) and admin transitions. ~92 % line coverage.
* `frontend/src/lib/format.test.ts` – unit tests for the formatting/date helpers and error type (Vitest).
* `scripts/e2e_screenshots.py` – a Playwright script that drives the real UI against the real API (register → book → slot-full → cancel → admin CRUD → status changes → mobile layout), fails on console errors / 5xx, and regenerates `docs/screenshots/`.
* CI (`.github/workflows/ci.yml`): lint, migrations up/check/down on Postgres, tests with coverage, frontend typecheck/test/build.

## Not implemented (optional items from the brief) and next steps

* **Redis caching, background notification jobs, WebSocket live status** – skipped to keep the core solid. The use-case layer is the natural place to emit events: a `booking_status_changed` hook could feed a Celery/RQ worker for emails and a WebSocket channel for live updates; service-list caching would be keyed on the filter params and invalidated on service writes.
* **Refresh tokens** – would pair a short-lived access token with a rotating refresh token in an httpOnly cookie.
* **Rate limiting** on `/auth/login` and `/auth/register`.
* **Business hours / per-staff calendars** and overlapping-duration checks (today: exact-start-time slots with a capacity).
* **Admin "reopen" process** and user (de)activation endpoints.
