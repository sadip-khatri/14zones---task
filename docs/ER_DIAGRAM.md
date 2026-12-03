# Database design

PostgreSQL, modelled with SQLAlchemy 2.0 and versioned with Alembic (`backend/alembic/versions/0001_initial_schema.py`).
The diagram below renders on GitHub (Mermaid).

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : "places"
    SERVICES ||--o{ BOOKINGS : "is booked as"
    BOOKINGS ||--|{ BOOKING_STATUS_HISTORY : "audited by"
    USERS ||--o{ BOOKING_STATUS_HISTORY : "changed_by"

    USERS {
        int id PK
        string email UK "lower-cased, unique"
        string full_name
        string phone "nullable"
        string hashed_password "bcrypt"
        string role "CUSTOMER | ADMIN (CHECK)"
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }

    SERVICES {
        int id PK
        string name "indexed"
        text description
        string category "indexed"
        numeric_10_2 price "CHECK >= 0"
        int duration_minutes "CHECK > 0"
        int max_bookings_per_slot "CHECK >= 1"
        bool is_active "soft delete flag"
        bool is_available "temporarily bookable?"
        timestamptz created_at
        timestamptz updated_at
    }

    BOOKINGS {
        int id PK
        int user_id FK "ON DELETE RESTRICT"
        int service_id FK "ON DELETE RESTRICT"
        timestamptz scheduled_at
        string status "5 values (CHECK)"
        string contact_phone
        string address "nullable"
        text notes "nullable"
        numeric_10_2 total_price "price snapshot, CHECK >= 0"
        timestamptz created_at
        timestamptz updated_at
    }

    BOOKING_STATUS_HISTORY {
        int id PK
        int booking_id FK "ON DELETE CASCADE"
        string from_status "NULL for the first row"
        string to_status
        int changed_by_id FK "ON DELETE SET NULL"
        string note "nullable"
        timestamptz created_at
    }
```

## Relationships

| Relationship | Cardinality | Notes |
|---|---|---|
| User → Bookings | 1 : N | A customer has many bookings. `ON DELETE RESTRICT`: an account with history can't be hard-deleted (deactivate it instead). |
| Service → Bookings | 1 : N | `ON DELETE RESTRICT`. Services are *soft-deleted* via `is_active = false`, so history always points at a real row. |
| Booking → Status history | 1 : N | Append-only audit trail; deleted together with its booking (`CASCADE`). |
| User → Status history | 1 : N (optional) | Who made each change; `SET NULL` if that user is ever removed. |

## Constraints and indexes

* **Keys / uniqueness:** integer PKs everywhere; `users.email` is unique (the app lower-cases it first, so uniqueness is case-insensitive in practice).
* **CHECK constraints:** `users.role`, `bookings.status`, `services.price >= 0`, `services.duration_minutes > 0`, `services.max_bookings_per_slot >= 1`, `bookings.total_price >= 0`. The database refuses bad data even if the API has a bug.
* **Indexes** (each maps to a real query):
  * `users.email` (login), `users.role`
  * `services.category`, `services.name`, `services.is_active` (browse/search/filter)
  * `bookings (user_id, created_at)` (customer history)
  * `bookings (service_id, scheduled_at)` (slot capacity check on every booking)
  * `bookings (status, scheduled_at)` (admin filters by status and date)
  * `booking_status_history.booking_id`
* **Timestamps:** every table has `created_at`; mutable tables also have `updated_at` (server default `now()`, refreshed on update). All are `timestamptz` and handled as UTC.
* **Money:** `NUMERIC(10,2)`, never floats. `bookings.total_price` copies the service price at booking time so later price edits never rewrite history.
* **Naming convention:** deterministic constraint/index names (set on `MetaData`) keep Alembic migrations stable and diffable.
