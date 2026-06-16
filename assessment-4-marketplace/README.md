# Assessment 4 — Multi-Vendor Service Marketplace

A runnable full-stack service marketplace (à la Sheba.xyz) with role-based access
(Admin / Vendor / End-User), a searchable categorized catalog, vendor and user
dashboards, and a sandbox checkout flow backed by a mock payment gateway.

- **Backend:** Node + Express + Prisma + JWT. SQLite by default (zero external
  services); one-line switch to PostgreSQL.
- **Frontend:** Next.js (App Router) + React + Tailwind, with an auth context and
  per-role route protection.

---

## Repository layout

```
assessment-4-marketplace/
├── backend/        Express + Prisma API
│   ├── prisma/     schema.prisma, seed.js, migrations
│   └── src/        app, server, routes/, middleware/
├── frontend/       Next.js App Router app
│   └── src/        app/ (pages), lib/ (api + auth), components/
└── README.md
```

---

## Setup

### Prerequisites
- Node 22 (tested on v22.22.2)

### 1. Backend

```bash
cd backend
npm install
cp .env.example .env            # SQLite default — no editing needed
npx prisma generate
npx prisma migrate dev --name init   # creates dev.db AND runs the seed
npm run seed                    # (optional) re-seed at any time
npm run dev                     # API on http://localhost:4000
```

> `prisma migrate dev` automatically runs the seed (configured under the
> `prisma.seed` key in `package.json`). `npm run seed` is there to re-seed later.

Health check: `curl http://localhost:4000/api/health` → `{"ok":true}`

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env.local      # NEXT_PUBLIC_API_URL=http://localhost:4000/api
npm run dev                     # app on http://localhost:3000
```

`npm run build` also passes (production build + type-check + lint).

### Ports
- Backend API: **4000**
- Frontend: **3000**

---

## Seeded login credentials

| Role   | Email                | Password   |
| ------ | -------------------- | ---------- |
| Admin  | admin@market.test    | admin123   |
| Vendor | vendor1@market.test  | vendor123  |
| Vendor | vendor2@market.test  | vendor123  |
| User   | user@market.test     | user123    |

The seed also creates 5 categories and 6 services across the two vendors.

---

## Switching to PostgreSQL

1. In `backend/prisma/schema.prisma`, change the datasource provider:
   ```prisma
   datasource db {
     provider = "postgresql"
     url      = env("DATABASE_URL")
   }
   ```
2. Set `DATABASE_URL` in `backend/.env` to a Postgres URL, e.g.
   `postgresql://user:pass@localhost:5432/marketplace?schema=public`.
3. Re-run `npx prisma migrate dev --name init`.

The schema deliberately models enums (role / statuses) as `String` columns with
values validated by zod at the application layer, so it is portable between
SQLite (which lacks native enums) and Postgres with no schema changes.

---

## API surface (quick reference)

| Method | Path                          | Access  | Purpose                              |
| ------ | ----------------------------- | ------- | ------------------------------------ |
| POST   | /api/auth/register            | public  | Register (USER or VENDOR)            |
| POST   | /api/auth/login               | public  | Login → JWT                          |
| GET    | /api/auth/me                  | auth    | Current user (+ vendor profile)      |
| GET    | /api/categories               | public  | List categories                      |
| POST   | /api/categories               | admin   | Create category                      |
| DELETE | /api/categories/:id           | admin   | Delete category                      |
| GET    | /api/services?q=&category=    | public  | Search/list (text + category filter) |
| GET    | /api/services/:id             | public  | Service detail                       |
| GET    | /api/services/mine/list       | vendor  | Vendor's own services                |
| POST   | /api/services                 | vendor  | Create service                       |
| PUT    | /api/services/:id             | vendor  | Update own service                   |
| DELETE | /api/services/:id             | vendor  | Delete own service                   |
| POST   | /api/orders                   | user    | Book service (Order + Transaction)   |
| GET    | /api/orders/mine              | user    | Order history                        |
| POST   | /api/checkout/intent          | user    | Create sandbox payment intent        |
| POST   | /api/checkout/confirm         | user    | Confirm payment → mark PAID/FAILED   |
| GET    | /api/vendor/jobs              | vendor  | Received jobs                        |
| GET    | /api/vendor/dashboard         | vendor  | Vendor stats                         |
| GET    | /api/admin/users              | admin   | List users                           |
| PATCH  | /api/admin/users/:id/role     | admin   | Change a user's role                 |
| DELETE | /api/admin/users/:id          | admin   | Delete a user                        |

---

# Must-Explain sections

## (a) The "vibe coding" engineering workflow

I built this by treating the AI as a fast but unreliable pair-programmer and
keeping a tight verify-as-you-go loop, rather than generating the whole app in
one shot and hoping it ran.

**How prompts were structured.** I worked outside-in and layer-by-layer rather
than file-by-file. The first prompt pinned down the *contract*: the Prisma
schema and the ERD, because every other module depends on those names and
relations. Once the data model was fixed I prompted for the backend in vertical
slices — "auth + JWT + role middleware", then "services search + vendor CRUD",
then "orders + mock checkout" — each slice phrased as "given this schema and this
middleware, produce these routes with zod validation and the central error
handler." Constraining each prompt with the already-built primitives (the
`asyncHandler`, `HttpError`, `requireRole` helpers) stopped the model from
reinventing error handling in every file. The frontend prompts were similarly
scoped: "an API client that injects the JWT", then "an auth context that hydrates
from /auth/me", then individual pages that consume those two. The golden rule was
that no prompt was allowed to invent a new cross-cutting pattern — it had to reuse
the ones already on disk.

**Where AI succeeded.** Boilerplate-heavy, well-trodden code was excellent:
Express route scaffolding, zod schemas, bcrypt hashing, the JWT sign/verify
middleware, the Tailwind-styled React forms, and the overall App Router page
structure. These came out essentially correct on the first pass. The mock
payment gateway (intent → confirm → mark transaction) and the role-aware nav were
also clean.

**Where it hallucinated and needed manual fixes.**
- **SQLite + Prisma enums.** The first schema used native `enum Role { ... }`.
  Prisma rejects enums on the SQLite provider, which only surfaces at
  `migrate dev` time. Manual fix: model roles/statuses as `String` with values
  enforced by zod — which also made the Postgres switch trivial.
- **Prisma `mode: "insensitive"`.** The generated search query used
  `contains: { ..., mode: "insensitive" }`. That option is a Postgres-only
  feature and is invalid on SQLite, so it had to be dropped to a plain
  `contains`. (Caveat documented below.)
- **Seed-vs-migrate confusion.** Early guidance assumed `npm run seed` had to be
  run separately; in practice `prisma migrate dev` already triggers the seed via
  the `prisma.seed` key, so running both naively double-seeds. The seed was made
  idempotent (it wipes tables first) to make that safe.
- **Frontend `next lint` tooling.** The model omitted `eslint` and
  `eslint-config-next` from devDependencies, so `next build`'s lint step would
  have failed. Added them and an `.eslintrc.json`.
- **`useParams` typing.** Generated detail/checkout pages assumed `params` props;
  in a client component the App Router wants the `useParams()` hook, which had to
  be swapped in for the build to type-check.

The throughline: AI is reliable for *patterns it has seen a thousand times* and
unreliable at the *seams between tools* (Prisma↔SQLite quirks, Next build
tooling, App Router client vs server conventions). Every backend slice was
curl-verified and the frontend was `next build`-verified before moving on, which
is what caught all of the above.

## (b) ERD / schema linking Users ↔ Vendors ↔ Services ↔ Transactions safely

```
                                ┌──────────────┐
                                │     User     │
                                │──────────────│
                                │ id (PK)      │
                                │ email UNIQUE │
                                │ passwordHash │
                                │ name         │
                                │ role         │  ADMIN | VENDOR | USER
                                └──────┬───────┘
                       1—1 (when VENDOR) │            │ 1—N
                        ┌────────────────┘            └────────────┐
                        ▼                                          ▼
                 ┌──────────────┐                          ┌──────────────┐
                 │    Vendor    │                          │    Order     │
                 │──────────────│                          │──────────────│
                 │ id (PK)      │                          │ id (PK)      │
                 │ userId (FK)  │◄──── onDelete: Cascade   │ userId  (FK) │──► User
                 │  UNIQUE      │                          │ serviceId(FK)│──► Service
                 │ displayName  │                          │ vendorId (FK)│──► Vendor
                 │ rating       │                          │ status       │
                 └──────┬───────┘                          │ amountCents  │
                  1—N   │                                   │ scheduledAt  │
                        ▼                                   └──────┬───────┘
        ┌──────────────┐        ┌──────────────┐             1—1  │
        │   Category   │        │   Service    │                  ▼
        │──────────────│  1—N   │──────────────│          ┌──────────────┐
        │ id (PK)      │◄───────│ id (PK)      │          │ Transaction  │
        │ name         │        │ vendorId (FK)│──► Vendor │──────────────│
        │ slug UNIQUE  │        │ categoryId FK│          │ id (PK)      │
        └──────────────┘        │ title        │          │ orderId (FK) │◄ UNIQUE (1—1)
                                │ description  │          │ provider     │
                                │ priceCents   │          │ providerRef  │
                                │ active       │          │ status       │ PENDING|PAID|FAILED
                                └──────────────┘          │ amountCents  │
                                                          └──────────────┘
```

**Relations & keys**
- `User 1—1 Vendor` via `Vendor.userId` (`@unique`). A vendor account is a User
  with `role = VENDOR` plus exactly one Vendor profile row. The uniqueness
  constraint is what enforces "one vendor profile per user."
- `Vendor 1—N Service`; `Category 1—N Service`. A Service is always owned by a
  vendor and classified under a category.
- `Order` is the join of `User` (buyer), `Service`, and `Vendor` (seller). It
  snapshots `amountCents` at booking time so later price edits don't rewrite
  history.
- `Order 1—1 Transaction` via `Transaction.orderId` (`@unique`) — one payment
  record per order.

**Cascade / referential-integrity rules (and the reasoning)**
- `Vendor.userId → User`: **onDelete: Cascade**. Deleting a user removes their
  vendor profile — they're the same identity.
- `Service.vendorId → Vendor`: **onDelete: Cascade**. Removing a vendor removes
  their listings (which then cascade to orders, see below).
- `Service.categoryId → Category`: **onDelete: Restrict**. You cannot delete a
  category that still has services attached — this prevents orphaned/uncategorized
  listings. The admin UI surfaces the resulting error.
- `Order.userId → User`: **Cascade**, and `Order.vendorId → Vendor`: **Cascade** —
  deleting either party tears down their orders.
- `Order.serviceId → Service`: **Restrict**. A service that has historical orders
  cannot be hard-deleted out from under them (vendors "deactivate" via
  `active=false` instead of deleting live-booked services).
- `Transaction.orderId → Order`: **Cascade**. A transaction never outlives its
  order.

**Money safety:** all monetary values are integer `*_Cents` fields (no floats),
and the transaction amount is copied onto both the Order and the Transaction so a
payment record is self-contained and auditable.

## (c) State management + route protection across frontend and API

**API layer (`frontend/src/lib/api.ts`).** A single `api()` fetch wrapper is the
only thing that talks to the backend. It reads the JWT from `localStorage` and
injects `Authorization: Bearer <token>` on every authenticated call, normalizes
non-2xx responses into thrown `Error`s (surfacing the backend's `error` message),
and handles `204`s. Centralizing this means no component ever hand-builds a fetch
or forgets the auth header.

**Auth state (`frontend/src/lib/auth-context.tsx`).** A React context
(`AuthProvider`, wrapped around the app in `layout.tsx`) holds `{ user, loading }`
and exposes `login`, `register`, `logout`. On mount, if a token exists it
hydrates the user from `/auth/me`; on login/register it stores the token and
caches the returned user. `useAuth()` is the single source of truth for "who is
logged in," consumed by the nav and the route guards. The JWT in `localStorage`
is what survives reloads; the context re-derives `user` from it.

**Route protection — three layers, defense in depth:**
1. **Role-aware navigation (`Nav.tsx`)** only renders links a user is allowed to
   reach (vendors see "Vendor Dashboard," admins see "Admin," etc.). This is UX,
   not security.
2. **Client guard (`components/Protected.tsx`)** wraps each protected page. It
   waits for `loading` to finish, then redirects to `/login` if unauthenticated
   or to `/` if the role isn't in the page's allowed list. `/vendor`, `/admin`,
   `/orders`, and `/checkout/[orderId]` are each wrapped with their role set.
3. **API enforcement (the real boundary).** `requireAuth` verifies the JWT and
   `requireRole(...)` checks the role *on the server* for every protected route.
   Even if someone bypassed the client guard, the backend rejects the call with
   401/403. Ownership is enforced too: a vendor can only edit/delete their own
   services, and a user can only pay for their own orders.

The client guards exist purely for smooth UX (no flash of forbidden content); the
JWT-backed middleware is the actual authorization boundary.

---

## Verification status

**Backend — verified running** (`npm install` → `prisma generate` →
`migrate dev` → seed → server up):
- `POST /api/auth/login` returns a JWT for the seeded user.
- `GET /api/services?q=clean` returns the seeded matching services with
  category + vendor joins.
- `GET /api/orders/mine` with the Bearer token returns the user's orders; without
  a token returns `401 Missing auth token`.
- Full booking flow verified: create order → create payment intent → confirm →
  Transaction `PAID`, Order `CONFIRMED`, reflected in both user history and the
  vendor's received jobs.
- RBAC verified: a USER token hitting `/api/admin/users` returns `403`.

**Frontend — verified compiling.** `npm install` and `npm run build` both succeed
(production build + TypeScript type-check + ESLint all pass, 11 routes). A full
interactive browser run was not performed in this environment.

**Caveats**
- Text search uses Prisma `contains` which is **case-sensitive on SQLite**
  (Postgres `contains` is case-insensitive by collation). For case-insensitive
  search on Postgres you can add `mode: "insensitive"` to the query.
- The payment gateway is a self-contained mock (no real Stripe call). The
  checkout UI exposes "simulate success" and "simulate failure" buttons to
  exercise both the PAID and FAILED paths. `STRIPE_TEST_KEY` is wired into
  `.env.example` only as a placeholder for a future real integration.
