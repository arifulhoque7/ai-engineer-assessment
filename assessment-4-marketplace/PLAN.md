# Assessment 4 — Full-Stack Service Marketplace (Vibe Coding)

## Goal
Multi-vendor service marketplace (à la Sheba.xyz): RBAC (Admin/Vendor/End-User), vendor + user dashboards, searchable categorized catalog, sandbox checkout via mock payment gateway. Separate frontend + backend dirs, real runnable app.

## Stack
- **Backend** (`backend/`): Node + Express + Prisma + PostgreSQL (SQLite dev fallback). JWT auth, bcrypt, role middleware. Stripe test-mode (or mock gateway) for checkout.
- **Frontend** (`frontend/`): Next.js (App Router) + React + Tailwind. Auth context, protected routes per role.

## Data model (ERD)
```
User (id, email, passwordHash, role[ADMIN|VENDOR|USER], name)
  | 1—1 (when VENDOR)
Vendor (id, userId, displayName, bio, rating)
  | 1—N
Service (id, vendorId, categoryId, title, description, priceCents, active)
Category (id, name, slug)
Order (id, userId, serviceId, vendorId, status, amountCents, scheduledAt)
  | 1—1
Transaction (id, orderId, provider, providerRef, status[PENDING|PAID|FAILED], amountCents)  // sandbox
```

## Features
- **Auth/RBAC:** register/login → JWT; middleware guards routes by role; admin can manage users/categories.
- **End-User:** browse/search catalog by category, book service, view order history.
- **Vendor:** dashboard to CRUD services, set pricing, view received jobs.
- **Discovery:** search + category filter endpoints.
- **Checkout:** create order → mock payment intent (sandbox) → confirm → mark Transaction PAID → reflects in user history + vendor jobs.

## Must-Explain (README)
- Vibe-coding workflow: prompt structure, where AI tools succeeded vs hallucinated + manual fixes.
- ERD / schema linking Users↔Vendors↔Services↔Transactions safely (FKs, cascade rules).
- State management + route protection across frontend and API.

## Deliverables
- [ ] `backend/` (Express+Prisma) with seed script
- [ ] `frontend/` (Next.js) with role-aware UI
- [ ] setup guide + seed data params
- [ ] README with the 3 explanations + ERD diagram
- [ ] meaningful commit history per module
