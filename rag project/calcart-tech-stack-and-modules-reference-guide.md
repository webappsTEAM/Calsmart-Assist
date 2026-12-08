# CALCart Multi-Tenant Modular Commerce SaaS — Tech Stack & Modules Reference Guide

**Version:** 1.0  
**Scope:** Full-Stack Architecture, Technology Stack, and Module-by-Module Functional & Technical Reference  
**Scale Snapshot (Verified from Codebase):** 94 PostgreSQL Tables (62 SQL Migrations) · 233 API Route Modules (211 Web v1 + 22 Platform Admin, plus 1 Media Upload Handler) · 72 Frontend Page Workspaces (56 Web + 16 Platform Admin) · 15 Domain Modules · 9 Shared Packages · 8 Background Worker Jobs

---

## 1. Executive Architecture Overview

**CALCart** is a multi-tenant, modular monolith **Commerce & Storefront SaaS Platform** built for independent merchants, D2C brands, and multi-store organizations. It unifies the entire digital commerce lifecycle—from visual storefront building, custom domain routing, multi-currency catalog merchandising, and concurrency-safe inventory reservations to promotional discounts, dynamic shipping, statutory Indian GST compliance, cryptographic payment processing, gift card/store credit ledgers, reverse logistics, developer APIs, and SaaS platform governance.

### Architectural Pattern
- **Frontend (Dual Next.js 15 App Router Applications):**
  - **Merchant & Storefront Web App (`apps/web`):** Built with **Next.js 15.2.0** (App Router under `basePath: "/calcart"`), **React 19.0.0**, **Tailwind CSS v4**, `@base-ui/react` / `shadcn` UI primitives, and **Framer Motion**. Serves the platform marketing landing page (`/`), the **Merchant Admin Portal** (`/merchant/*`, 36 pages), and multi-tenant **Customer Storefronts** (`/stores/[storeSlug]/*`, 19 pages).
  - **Platform Control Center (`apps/platform-admin`):** Standalone **Next.js 15.2.0** / **React 19.0.0** administrative application (`:3001`, 16 pages) dedicated to SaaS operators for cross-tenant governance, subscription plans, payment oversight, system health, feature flags, and immutable audit trails.
- **Backend & Domain Modular Monolith:** Thin Next.js Route Handlers (`apps/web/app/api/v1/*` and `apps/platform-admin/app/api/platform/*`) validate HTTP payloads and auth context, then delegate all domain logic to **15 encapsulated modules** (`modules/*`) and **9 shared infrastructure packages** (`packages/*`). Persistence uses **PostgreSQL 16** via native **`pg` (`^8.14.1`)** connection pooling (`@calcart/db`) and **62 sequential SQL migrations** creating **94 tables** with UUIDv7 primary keys.
- **Security & Multi-Tenancy:** Every request passes through standardized edge and route-level security controls:
  1. **Edge Routing & Security Headers (`apps/web/middleware.ts`, `apps/platform-admin/middleware.ts`):** Subdomain (`<slug>.calcart.com`) and verified custom-domain resolution (1,000-entry bounded cache), cross-store path boundary redirects, per-request cryptographic CSP nonces (`'strict-dynamic'`), HSTS, `X-Frame-Options`, `X-Content-Type-Options`, and isolated `calcart_platform_admin_session` cookie enforcement.
  2. **Session & Context Resolution (`resolveRequestContext`, `@calcart/auth`):** Strictly isolates merchant sessions (`calcart_session`) from store-scoped customer sessions (`calcart_customer_session_<storeSlug>`), verifies SHA-256 hashed session tokens in `sessions`, extracts `x-request-id` (or generates UUIDv7) and `Idempotency-Key`, and records `Server-Timing` metrics.
  3. **Tenant Isolation & RBAC Guards (`guard.ts`, `@calcart/tenant`, `platform-auth.ts`):** Enforces `requireAuth`, `requireStore` / `requireStoreOrNotFound` (404-masking cross-tenant probes), `requirePlatformAdmin` (6 platform roles across 24 granular permissions), `requireApiKey` (scoped `Bearer` / `X-CalCart-API-Key` SHA-256 verification), and `requirePublicActiveStoreBySlug` / `ById` (combining `ACTIVE` store state with `EntitlementService`).
  4. **Validation, Rate Limiting & Idempotency:** Strict `64KB` JSON payload cap and typed `Validator<T>` contracts (`@calcart/validation`), sliding-window `RateLimiter` (`AUTH_RATE_LIMIT`, `PAYMENT_VERIFY_RATE_LIMIT`, `CODE_ATTEMPT_RATE_LIMIT`, `REVIEW_REPORT_RATE_LIMIT`) with fail-closed `TRUSTED_PROXY` IP extraction, and atomic `idempotency_records`.
- **Asynchronous Worker & Event Bus Layer (`apps/worker` & `@calcart/event-bus`):** Decoupled in-process domain events via `InMemoryEventBus` (`Promise.allSettled` fault isolation) bridged to durable outbound webhooks (`initializeOutboundWebhookListener`), paired with a standalone Node.js worker daemon (`PaymentRecoveryScheduler`) executing 8 cyclic reconciliation, notification, cleanup, and subscription lifecycle jobs.

---

## 2. Detailed Technology Stack

### 2.1 Frontend Stack (`apps/web/package.json` & `apps/platform-admin/package.json`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | Next.js (App Router), React & React DOM | `^15.2.0` / `^19.0.0` | SSR/RSC + Client workspaces (`apps/web` under `/calcart`, `apps/platform-admin` on `:3001`) |
| **Language** | TypeScript | `^5.8.2` | Strict monorepo typing (`strict`, `noUncheckedIndexedAccess`, `noImplicitReturns`) |
| **CSS & Styling** | Tailwind CSS, `@tailwindcss/postcss`, `tw-animate-css` | `^4.3.3` / `^1.4.0` | Utility-first styling, CSS design tokens (`--ds-*`), light/dark theme modes |
| **UI Component Kits** | `@base-ui/react`, `shadcn`, `@calcart/ui` | `^1.9.0` / `^4.21.4` / `workspace:*` | Accessible UI primitives in `apps/web/src/components/ui/` and shared primitives in `packages/ui/` |
| **Styling Utilities** | `class-variance-authority`, `cn` | `^0.7.1` / `^0.4.0` | Variant-driven component composition & Tailwind class merging |
| **Motion & Icons** | `framer-motion`, `motion`, `lucide-react` | `^14.1.0` / `^14.6.0` / `^1.55.0` | Spring animations, landing-page motion presets, marquee/ticker/shimmer UI, icons |
| **Storefront Design Engine** | Custom CSS Token & Theme Registry (`design-themes.ts`) | Internal | 6 curated design themes, 7 color presets, nested container page builder with undo/redo |
| **Charts & Visual Canvas** | Custom React SVG Charts & `NovaCommerceScene.tsx` | Internal | Zero-dependency merchant analytics charts (`SalesTrendChart`, `OrderStatusChart`) & WebGL-checked HTML5 Canvas |
| **Archive & Media I/O** | `jszip` (plus `@types/jszip`) | `^3.10.2` | Bulk product/media ZIP extraction with path-traversal, ratio, and active-content guards |
| **Testing** | Vitest (`vitest`), Playwright (`@playwright/test`) | `^3.0.7` / `^1.64.1` | 229 unit/integration/UI test suites & 10 Playwright E2E browser journeys |

### 2.2 Backend, Database & Shared Packages Stack (`packages/*/package.json` & `modules/*/package.json`)

| Layer | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime & Monorepo** | Node.js `>=20`, pnpm Workspaces | `pnpm@12.9.1` | ESM (`"type": "module"`) modular monolith across `apps/*`, `modules/*`, `packages/*` |
| **Database & Persistence** | PostgreSQL `16`, native `pg` (`@calcart/db`) | `^8.14.1` | Direct parameterized SQL pool (`max: 20`, slow-query logging `>1000ms`), `withTransaction`, UUIDv7 IDs, **94 tables** & **62 SQL migrations** |
| **Migrations & Seeding** | Custom Migration Runner (`migrate.ts`, `seed.ts`) | Internal | PostgreSQL advisory-locked (`MIGRATION_ADVISORY_LOCK_KEY`) sequential `.sql` migration CLI + demo seeder |
| **Auth & Cryptography** | Node `node:crypto` (`@calcart/auth`) | Built-in | `scrypt` (`N=16384`, `r=8`, `p=1`) + `timingSafeEqual`, SHA-256 hashed sessions/API keys/guest tokens, HMAC-SHA256 webhooks |
| **Web Security** | Custom Middleware & Guards (`security-headers.ts`, `rate-limiter.ts`, `storage.ts`) | Internal | Nonce-based CSP, `RateLimiter` with `TRUSTED_PROXY` IP parsing, magic-byte upload validation & active-content quarantine |
| **Validation & API Docs** | `@calcart/validation`, `apps/web/src/lib/api/validation.ts`, `openapi.ts` | Internal | Zero-dependency `Validator<T>` contract (`64KB` JSON body limit) & OpenAPI `3.1.0` spec (`/api/v1/openapi`) |
| **Email & PDF Generation** | `resend`, `pdf-lib` (`@calcart/email`) | `^6.33.0` / `^1.17.1` | 15 HTML/text email template modules, dev/test email capture, A4 PDF order receipts & platform invoices |
| **External Integrations** | Native `fetch` (`RazorpayClient`, `frankfurter.ts`, `DomainProvider`) | Built-in | Direct REST integrations to Razorpay (`/v1`), Frankfurter FX (`/v2/rates` & `/v1/latest`), Vercel Domains (`/v9`), and `node:dns/promises` |
| **Code Quality** | ESLint, `typescript-eslint`, Prettier | `^9.21.0` / `^8.26.0` / `^3.5.3` | Workspace-wide flat ESLint config, strict TypeScript typechecking, and formatting |

### 2.3 Asynchronous Worker & Event Bus Stack (`apps/worker/package.json` & `packages/event-bus`)

- **In-Process Event Bus (`packages/event-bus/src/in-memory-event-bus.ts`):** `InMemoryEventBus` supports typed event subscriptions and wildcard `"*"` listeners with `Promise.allSettled` fault isolation. `initializeOutboundWebhookListener` (`packages/db/src/webhooks/webhook-outbox-subscriber.ts`) subscribes globally to enqueue matching store webhook deliveries.
- **Worker Daemon & Scheduler (`apps/worker/src/index.ts`, `payment-recovery-scheduler.ts`):** Standalone Node.js process auto-loading environment config, verifying DB health, and running `PaymentRecoveryScheduler` on a configurable interval (`JOB_POLL_INTERVAL=5000`, `PAYMENT_RECOVERY_POLL_INTERVAL=10000`, `PAYMENT_RECOVERY_BATCH_SIZE=50`, `PAYMENT_WEBHOOK_LEASE_TIMEOUT=60000`) with non-overlapping cycle locks and graceful `SIGINT`/`SIGTERM` shutdown.
- **8 Scheduled Worker Jobs (`apps/worker/src/jobs/`):**
  1. `WebhookRecoveryJob` — Reclaims Razorpay webhook events stuck in `PROCESSING` past their lease timeout.
  2. `PaymentRecoveryJob` — Recovers orphaned `CAPTURED` payments missing orders and reconciles ambiguous `REQUIRES_RECONCILIATION` attempts with Razorpay.
  3. `OrderCancellationRecoveryJob` — Recovers unreleased inventory reservations and pending refunds on cancelled orders.
  4. `InventoryExpirationRecoveryJob` — Releases expired `ACTIVE` checkout stock reservations back to available inventory.
  5. `CartCleanupJob` — Marks inactive carts as `ABANDONED`, enqueues recovery email outbox records, and purges expired/stale carts.
  6. `NotificationDispatchJob` — Processes `notification_outbox` rows via `@calcart/email` (`Resend` or dev simulation) with retry backoff.
  7. `WebhookDispatchJob` — Delivers `webhook_deliveries` outbox payloads signed with HMAC-SHA256 and tracks attempt/backoff state.
  8. `SubscriptionLifecycleJob` — Sends expiring subscription notices, transitions lapsed plans through `PAST_DUE` / `EXPIRED`, and suspends non-entitled active stores.

### 2.4 Infrastructure & DevOps (`docker-compose.yml`, `deploy.sh`, `ecosystem.config.cjs`, `.github/workflows/`)

- **Local Containerized Database (`docker-compose.yml`):** `postgres:16-alpine` service mapped to host port `5433` (`calcart_dev`) with persistent `calcart_pgdata` volume and `pg_isready` healthcheck.
- **CI Pipeline (`.github/workflows/ci.yml`):** GitHub Actions workflow backed by a `postgres:16` service container executing `pnpm lint` → `pnpm typecheck` → `pnpm db:migrate` → `pnpm test` → `pnpm build`.
- **Production VPS & Vercel Deployment (`.github/workflows/deploy.yml`, `deploy.sh`, `ecosystem.config.cjs`, `apps/web/vercel.json`):**
  - Automated SSH deployment via `appleboy/ssh-action` to `/var/www/calcart` (`https://caldimproducts.com/calcart`).
  - `deploy.sh` backs up `.env*` files, runs `scripts/apply-patches.py`, applies SQL migrations (`tsx packages/db/src/migrate-cli.ts`), builds workspace packages and `@calcart/web`, restarts dual PM2 daemons (`calcart-web` on port `3008` and `calcart-worker` from `ecosystem.config.cjs`), tests and reloads Nginx, and verifies `/calcart/api/v1/health`.
  - Includes `apps/web/vercel.json` (`pnpm --filter @calcart/web... build`) for Vercel deployments alongside native Vercel v9 custom-domain provisioning.

---

## 3. Detailed Explanation of Every Module

The platform spans **15 encapsulated domain modules** (`modules/*`) and **5 core platform/application engines** (`@calcart/auth`, `@calcart/tenant`, `@calcart/email`, `@calcart/event-bus`, `apps/worker` & developer APIs).

### 3.1 Authentication, Identity, Sessions & Staff Invitations (`@calcart/auth`)
- **Backend:** `packages/auth/src/` (`auth-service.ts`, `session-service.ts`, `cookie.ts`, `password.ts`, `api-key-service.ts`), `apps/web/app/api/v1/auth/*`, `apps/web/app/api/v1/invitations/[token]/route.ts`, `apps/web/app/api/v1/storefront/[storeSlug]/auth/*`
- **Frontend:** `apps/web/app/merchant/{login,register,forgot-password,reset-password,account,team,invitations/accept}/page.tsx`, `apps/web/app/stores/[storeSlug]/{login,register,forgot-password,reset-password,verify-email}/page.tsx`
- **What It Does:** Handles merchant and customer registration, login, password resets, and email verification using `scrypt` password hashing with constant-time `DUMMY_PASSWORD_HASH` timing-attack defense. Enforces SHA-256 session token hashing (`sessions`), separate merchant (`calcart_session`) vs. per-store customer (`calcart_customer_session_<storeSlug>`) cookies, and token-based store staff invitations.

### 3.2 Multi-Tenant Context, Custom Domains & Store Administration (`@calcart/stores`, `@calcart/tenant`)
- **Backend:** `modules/stores/src/` (`store-service.ts`, `store-repository.ts`, `domain-provider.ts`, `lifecycle.ts`), `packages/tenant/src/` (`store-authorizer.ts`, `hostname-parser.ts`, `store-domain-resolver.ts`), `apps/web/app/api/v1/stores/[storeId]/{route,activate,suspend,archive,reactivate,deploy,members,domains,currencies,slug-availability}/*`, `apps/web/app/api/v1/domains/resolve/route.ts`
- **Frontend:** `apps/web/app/merchant/{onboarding,stores,stores/new,settings,domains,team}/page.tsx`, `apps/web/src/components/merchant/settings/*`
- **What It Does:** Governs organizations, stores (`DRAFT`, `ACTIVE`, `SUSPENDED`, `ARCHIVED`), store settings, and staff RBAC (`owner`, `admin`, `member` via `ROLE_HIERARCHY`). Resolves multi-tenant routing across `<storeSlug>.calcart.com` subdomains and custom domains, performing real domain verification via Vercel Domains API v9 or `node:dns/promises` (`CNAME`, `A`, and `_calcart-challenge` `TXT` lookups). Also manages store presentment currencies synced with live **Frankfurter FX** rates (`/api/v1/currencies/rates`, `/currencies/sync-live`).

### 3.3 Storefront Visual Builder, Design Themes & Landing Pages (`@calcart/stores/landing-page`)
- **Backend:** `modules/stores/src/domain/{landing-page.ts,design-themes.ts}`, `apps/web/app/api/v1/stores/[storeId]/landing-page/{route,publish,reset}/route.ts`, `apps/web/app/api/v1/storefront/[storeSlug]/landing-page/route.ts`
- **Frontend:** `apps/web/app/merchant/{landing-page,theme}/page.tsx`, `apps/web/src/components/merchant/landing-page/*` (13 editor modules incl. `use-editor-history.ts`, `gradient-editor.ts`, `design-theme-selector.tsx`), `apps/web/src/components/storefront/landing-page/*` (12 section types, 19 element renderers), `apps/web/app/stores/[storeSlug]/{page,about}/page.tsx`
- **What It Does:** Powers a full-viewport no-code storefront builder with draft/publish versioning, undo/redo history, nested container trees (`MAX_CONTAINER_DEPTH`), gradient validation (`@calcart/validation`), responsive visibility rules, Google/custom font loading, **7 color presets**, and **6 complete design-system themes** (`rustic-heritage`, `modern-minimal`, `luxury-editorial`, `bold-contemporary`, `funky-pop`, `neo-modern`) compiled consistently into `--ds-*` CSS tokens.

### 3.4 SaaS Billing, Subscriptions & Store/Org Entitlements (`@calcart/subscriptions`)
- **Backend:** `modules/subscriptions/src/application/{entitlement-service.ts,plan-service.ts,billing-checkout-service.ts,platform-invoice-service.ts,subscription-lifecycle-service.ts,subscription-recovery-job-service.ts}`, `apps/web/app/api/v1/billing/*`, `apps/web/app/api/v1/webhooks/billing/razorpay/route.ts`
- **Frontend:** `apps/web/app/merchant/billing/page.tsx`, `apps/platform-admin/app/subscriptions/page.tsx`
- **What It Does:** Implements dual-scope SaaS subscriptions (`STORE` and `ORGANIZATION` plans) with monthly/annual intervals, grace periods, store count and product-per-store quota enforcement (`EntitlementService`), and store deployment/public-serving gating (`assertCanDeployStore`, `isStorePubliclyEntitled`). Integrates Razorpay and non-production Demo billing checkouts, verifies billing webhooks, and issues immutable, FY-sequenced `platform_invoices` (protected by `trg_prevent_platform_invoice_mutation`) with SAC code `998314` and downloadable PDFs.

### 3.5 Platform Super-Admin Control Center & Governance (`@calcart/platform-admin`, `apps/platform-admin`)
- **Backend:** `modules/platform-admin/src/application/` (`auth-service.ts`, `tenant-management-service.ts`, `store-merchant-service.ts`, `payments-financial-service.ts`, `dashboard-metrics-service.ts`, `governance-flags-service.ts`, `security-service.ts`, `system-health-incident-service.ts`, `audit-service.ts`, `global-search-service.ts`), `apps/platform-admin/app/api/platform/*` (22 route handlers)
- **Frontend:** `apps/platform-admin/app/{dashboard,tenants,tenants/[tenantId],stores,stores/[storeId],merchants,payments,payments/[paymentId],subscriptions,analytics,operations,security,audit-logs,governance,login}/page.tsx` (16 pages)
- **What It Does:** Operates an isolated SaaS operator console with 6 platform roles (`super_admin`, `platform_admin`, `finance_admin`, `support_admin`, `security_admin`, `analyst`) and 24 permissions, dedicated `platform_admin_sessions`, login lockout protection, cross-tenant GMV/MRR telemetry, tenant/store suspension controls, payment reconciliation, feature-flag rollout targeting (`GLOBAL`/`TENANT`/`STORE`), and strictly append-only `platform_audit_logs` (enforced via PostgreSQL trigger).

### 3.6 Product Catalog, Variant Matrix, Option-Level Publishing & CSV I/O (`@calcart/products`)
- **Backend:** `modules/products/src/` (`product-service.ts`, `collection-service.ts`, `product-csv-service.ts`, `combinations.ts`), `apps/web/app/api/v1/stores/[storeId]/{products,collections,categories,product-types,tags,uploads}/*`, `apps/web/app/api/v1/storefront/[storeSlug]/{products,collections,categories,product-types,tags}/*`
- **Frontend:** `apps/web/app/merchant/{products,products/new,products/[productId],collections,collections/new,collections/[collectionId]}/page.tsx`, `apps/web/app/stores/[storeSlug]/{products,products/[productSlug],collections,collections/[collectionSlug]}/page.tsx`
- **What It Does:** Manages products (`DRAFT`/`ACTIVE`/`ARCHIVED`), options, Cartesian variant matrix generation (`generateVariantCombinations`), SKU uniqueness, collections, categories, product types, tags, and media uploads (magic-byte verified local storage + ZIP archive extraction). Supports **Option-Level Standalone Publishing** (`product_option_value_media`), faceted storefront filtering/search suggestions, and pre-validated CSV import/preview/export (`ProductCsvService`).

### 3.7 Product Reviews, Buyer Verification & Moderation (`@calcart/products`)
- **Backend:** `modules/products/src/application/review-service.ts`, `review-repository.ts`, `apps/web/app/api/v1/stores/[storeId]/reviews/*`, `apps/web/app/api/v1/storefront/[storeSlug]/products/[productSlug]/reviews/*`
- **Frontend:** `apps/web/app/merchant/reviews/page.tsx`, `apps/web/src/components/storefront/reviews/product-reviews-section.tsx`
- **What It Does:** Enables verified-buyer eligibility checks against completed orders, star-rating distributions, customer review submission and abuse reporting (rate-limited via `REVIEW_REPORT_RATE_LIMIT`), merchant approval/rejection moderation queues with `product_review_moderation_logs`, and official merchant public replies.

### 3.8 Concurrency-Safe Inventory & Stock Reservations (`@calcart/inventory`)
- **Backend:** `modules/inventory/src/` (`inventory-service.ts`, `reservation-release-service.ts`, `lifecycle.ts`), `apps/web/app/api/v1/stores/[storeId]/inventory/*`
- **Frontend:** `apps/web/app/merchant/inventory/page.tsx`, `apps/web/src/components/merchant/inventory/*`
- **What It Does:** Tracks variant stock across `inventory_items`, `inventory_adjustments` (idempotent reference keys), and TTL-bounded `inventory_reservations` (`ACTIVE`, `COMMITTED`, `RELEASED`, `EXPIRED`). Uses PostgreSQL `SELECT ... FOR UPDATE` row-level locking during checkout reservation to prevent overselling, enforces low-stock thresholds (triggering merchant low-stock alerts) and `max_order_quantity` purchase caps, and coordinates atomic stock commits/releases with orders and worker expiration sweeps.

### 3.9 Customer Accounts, Address Books, Wishlists & Newsletters (`@calcart/customers`)
- **Backend:** `modules/customers/src/application/{customer-service.ts,wishlist-service.ts,newsletter-service.ts}`, `apps/web/app/api/v1/stores/[storeId]/{customers,newsletter/subscribers}/*`, `apps/web/app/api/v1/storefront/[storeSlug]/{account,wishlist,newsletter}/*`
- **Frontend:** `apps/web/app/merchant/customers/{page,[customerId]/page}.tsx`, `apps/web/app/stores/[storeSlug]/{account,account/orders,wishlist}/page.tsx`
- **What It Does:** Isolates customer identities per store, manages `ACTIVE`/`DISABLED` customer states, shipping/billing address books with default-address constraints, persistent wishlists with guest-to-authenticated batch merging (`/wishlist/merge`, `/wishlist/batch`), customer order/spend summaries, and storefront newsletter subscriptions.

### 3.10 Shopping Carts & Guest-to-Customer Merge Engine (`@calcart/carts`)
- **Backend:** `modules/carts/src/` (`cart-service.ts`, `cart-state.ts`, `cart-item.ts`), `apps/web/app/api/v1/stores/[storeId]/carts/*`, `apps/web/app/api/v1/storefront/[storeSlug]/cart/*`
- **Frontend:** `apps/web/app/stores/[storeSlug]/cart/page.tsx`, `apps/web/src/components/storefront/cart/{cart-drawer,cart-items,cart-summary,cart-toast}.tsx`, `apps/web/src/context/cart-context.tsx`
- **What It Does:** Persists store-scoped shopping carts (`ACTIVE`, `ABANDONED`, `COMPLETED`, `EXPIRED`) for both guest tokens and authenticated customers, validates item availability/price snapshots, supports cart-level discount previewing, merges guest carts into customer carts upon sign-in, and pairs with `CartCleanupJob` for abandoned-cart recovery notifications.

### 3.11 Promotions, Discounts & Pro-Rata Allocations (`@calcart/discounts`)
- **Backend:** `modules/discounts/src/` (`discount-service.ts`, `discount-redemption-service.ts`, `discount-policy.ts`), `apps/web/app/api/v1/stores/[storeId]/discounts/*`, `apps/web/app/api/v1/storefront/[storeSlug]/{cart,checkout/[checkoutId]}/discount/route.ts`
- **Frontend:** `apps/web/app/merchant/discounts/{page,new/page,[discountId]/page}.tsx`, `apps/web/src/components/storefront/discounts/*`
- **What It Does:** Evaluates percentage, fixed-amount, and free-shipping discount codes with configurable date windows, minimum order thresholds, global usage caps, and per-customer limits. Pro-rates order discounts across checkout/order line items for accurate itemized GST and partial-return refund accounting, and logs idempotent redemptions in `discount_redemptions`.

### 3.12 Gift Cards & Customer Store Credit Ledgers (`@calcart/giftcards`)
- **Backend:** `modules/giftcards/src/` (`giftcard-service.ts`, `gift-card-code.ts`), `apps/web/app/api/v1/stores/[storeId]` + `apps/web/app/api/v1/storefront/[storeSlug]/gift-cards/{route,balance,redeem}/route.ts`, `checkout/[checkoutId]/{giftcard,store-credit}/route.ts`
- **Frontend:** `apps/web/app/stores/[storeSlug]/gift-cards/page.tsx`, `apps/web/src/components/storefront/gift-cards/*`, `apps/web/src/components/storefront/checkout/{gift-card-form,store-credit-selector}.tsx`
- **What It Does:** Generates cryptographically random gift card codes with masked formatting, tracks balances via append-only double-entry ledgers (`gift_card_transactions`, `store_credit_transactions`), validates balance/redemption lookups (rate-limited via `CODE_ATTEMPT_RATE_LIMIT`), supports stacking multiple gift cards + store credit at checkout (including zero-gateway-payment orders), and automates recipient delivery emails upon order payment.

### 3.13 Multi-Step Checkout & Pricing Orchestration (`@calcart/checkout`)
- **Backend:** `modules/checkout/src/` (`checkout-service.ts`, `checkout-state.ts`), `apps/web/app/api/v1/stores/[storeId]/checkouts/*`, `apps/web/app/api/v1/storefront/[storeSlug]/checkout/*`
- **Frontend:** `apps/web/app/stores/[storeSlug]/checkout/page.tsx`, `apps/web/src/components/storefront/checkout/*`, `apps/web/src/lib/storefront-checkout-server.ts`
- **What It Does:** Orchestrates checkout sessions (`OPEN` → `PAYMENT_PENDING` → `COMPLETED` / `CANCELLED` / `EXPIRED`), converts cart items into immutable `checkout_items`, acquires inventory reservations, coordinates shipping zone quoting (`checkout_shipping_quotes`) and GST tax snapshots (`checkout_tax_snapshots`), applies discounts, gift cards, and store credits, enforces COD eligibility per product (`cod_enabled`), and computes net payable amounts in minor units (`BIGINT`).

### 3.14 Multi-Tier Shipping Zones, Rates & Carrier Labels (`@calcart/shipping`)
- **Backend:** `modules/shipping/src/` (`shipping-service.ts`, `carrier-provider.ts`, `shipping-label-service.ts`, `zone-matching.ts`, `rate-evaluation.ts`), `apps/web/app/api/v1/stores/[storeId]/shipping/*`, `apps/web/app/api/v1/storefront/[storeSlug]/checkout/[checkoutId]/shipping/route.ts`
- **Frontend:** `apps/web/app/merchant/shipping/page.tsx`, `apps/web/src/components/merchant/shipping/*`, `apps/web/src/components/storefront/checkout/delivery-method-selector.tsx`
- **What It Does:** Defines geographic shipping zones (country, state, postal matching), flat/weight-tiered/value-tiered rate rules, free-shipping thresholds, per-product shipping profiles, and pluggable `CarrierProvider` dispatch (`ManualCarrierProvider` + shipping label generation for orders and return labels).

### 3.15 Indian Statutory GST Tax & Sequential Invoicing (`@calcart/tax`)
- **Backend:** `modules/tax/src/` (`tax-service.ts`, `gst-calculation.ts`, `gstin.ts`, `gst-states.ts`, `allocation.ts`, `invoice-number.ts`, `amount-in-words.ts`, `invoice-html.ts`), `apps/web/app/api/v1/stores/[storeId]/tax/*`, `orders/[orderId]/invoice/route.ts`
- **Frontend:** `apps/web/app/merchant/tax/page.tsx`, `apps/web/src/components/merchant/tax/*`, `apps/web/src/components/shared/order-invoice-link.tsx`
- **What It Does:** Enforces Indian GST compliance: 15-character GSTIN format and checksum validation, tax-inclusive vs. tax-exclusive pricing, multi-rate HSN GST profiles (`gst_profiles`, `product_tax_profiles`), automatic intra-state (`CGST` + `SGST`) vs. inter-state (`IGST`) splitting, immutable `checkout_tax_snapshots`, and sequential per-FY legal tax invoices (`tax_invoices`, `tax_invoice_lines`, `tax_invoice_sequences`) with printable HTML and amount-in-words rendering.

### 3.16 Payments, Razorpay/Demo Gateways, Webhooks & Refunds (`@calcart/payments`)
- **Backend:** `modules/payments/src/` (`payment-service.ts`, `provider-payment-service.ts`, `payment-checkout-coordinator.ts`, `payment-order-integration.ts`, `payment-webhook-service.ts`, `payment-recovery-service.ts`, `refund-service.ts`, `store-payment-gateway-service.ts`, `razorpay-client.ts`, `razorpay-provider.ts`, `demo-provider.ts`, `razorpay-signature.ts`), `apps/web/app/api/v1/stores/[storeId]/payments/*`, `apps/web/app/api/v1/webhooks/payments/razorpay/*`
- **Frontend:** `apps/web/src/components/merchant/settings/payment-gateway-settings-card.tsx`, `apps/web/src/components/storefront/checkout/{payment-section,demo-payment-panel}.tsx`
- **What It Does:** Manages per-store encrypted/isolated Razorpay credentials (`store_payment_gateways`) with environment fallback, custom `fetch`-based `RazorpayClient` (`https://api.razorpay.com/v1`), COD and non-production `DemoPaymentProvider` flows (`DEMO_PAYMENT_ENABLED` strictly blocked in staging/production), HMAC-SHA256 `timingSafeEqual` verification of client callbacks and raw-body webhooks, lease-protected `payment_webhook_events` deduplication, race-safe order creation recovery, and gateway refunds.

### 3.17 Order Lifecycle, Fulfillment, Shipments & Merchant Analytics (`@calcart/orders`)
- **Backend:** `modules/orders/src/` (`order-service.ts`, `order-status-service.ts`, `order-lifecycle-coordinator.ts`, `order-cancellation-coordinator.ts`, `shipment-service.ts`, `analytics-service.ts`, `notification-outbox-service.ts`), `packages/db/src/repositories/{orders,analytics-repository}.ts`, `apps/web/app/api/v1/stores/[storeId]/{orders,analytics}/*`, `apps/web/app/api/v1/storefront/[storeSlug]/orders/*`
- **Frontend:** `apps/web/app/merchant/{page,orders,orders/[orderId],analytics}/page.tsx`, `apps/web/app/stores/[storeSlug]/orders/[orderId]/{page,confirmation}/page.tsx`, `apps/web/src/components/merchant/{overview,orders,analytics}/*`
- **What It Does:** Governs full order state transitions (`PENDING`, `PROCESSING`, `SHIPPED`, `DELIVERED`, `CANCELLED`, `REFUNDED`), immutable `order_items` and `order_addresses` snapshots, append-only `order_status_history`, multi-shipment tracking (`shipments`), coordinated cancellations (inventory release + refund initiation), and store analytics (gross/net sales trends, order status distributions, top products, low-stock alerts, customer cohorts).

### 3.18 Reverse Logistics, Returns & Refund Routing (`@calcart/returns`)
- **Backend:** `modules/returns/src/` (`return-service.ts`, `return-policy.ts`, `return-state.ts`), `apps/web/app/api/v1/stores/[storeId]/returns/*`, `apps/web/app/api/v1/storefront/[storeSlug]/{orders/[orderId]/returns,returns/[returnId]/label}/*`
- **Frontend:** `apps/web/app/merchant/returns/page.tsx`, `apps/web/src/components/merchant/returns/returns-queue-view.tsx`, `apps/web/src/components/storefront/orders/{order-returns-panel,return-request-dialog}.tsx`
- **What It Does:** Enables customers to submit return requests within configurable `return_policies` windows, enforces single-open-return and purchased-quantity constraints, provides merchant inspection workflows (`REQUESTED` → `APPROVED` / `REJECTED` → `RECEIVED` → `CLOSED`), generates return labels, logs `return_request_events`, and routes refunds either to the original payment gateway or instant store credit.

### 3.19 Developer APIs, Scoped API Keys & Outbound Webhooks (`@calcart/db`, `api/v1/public/*`)
- **Backend:** `packages/auth/src/api-keys/api-key-service.ts`, `packages/db/src/repositories/{api-key-repository,webhook-repository}.ts`, `packages/validation/src/webhook-url-validator.ts`, `apps/web/app/api/v1/stores/[storeId]/{api-keys,webhooks}/*`, `apps/web/app/api/v1/public/{products,inventory,orders,webhooks}/*`, `apps/web/app/api/v1/openapi/route.ts`
- **Frontend:** `apps/web/app/merchant/developer/page.tsx`, `apps/web/src/components/merchant/developer/developer-settings-view.tsx`
- **What It Does:** Issues prefix-indexed, SHA-256 hashed per-store API keys (`store_api_keys`) with granular scopes (`read:products`, `write:products`, `read:orders`, `write:inventory`, etc.) validated via `requireApiKey` on `/api/v1/public/*`. Manages SSRF-validated outbound `webhook_subscriptions` (`webhook-url-validator.ts`), subscribes to `InMemoryEventBus` via `initializeOutboundWebhookListener`, and dispatches HMAC-signed `webhook_deliveries` with exponential retry tracking.

### 3.20 Transactional Email Outbox, PDF Receipts & Background Workers (`@calcart/email`, `@calcart/event-bus`, `apps/worker`)
- **Backend:** `packages/email/src/` (`service.ts`, `receipt-pdf.ts`, `url-builder.ts`, 15 files in `templates/`), `packages/db/src/repositories/notification-outbox-repository.ts`, `apps/web/app/api/v1/stores/[storeId]/notifications/*`, `apps/worker/src/`
- **Frontend:** Integrated across auth, storefront checkout/orders, merchant order/store notifications, and billing invoice downloads
- **What It Does:** Renders branded transactional HTML/text emails (merchant welcome, staff invitations, password resets, customer verification/welcome, order confirmation/fulfillment/cancellation, refund confirmation, return lifecycle, low-stock alerts, abandoned-cart recovery, gift card delivery, and SaaS subscription invoices) via **Resend** (with dev/test capture and automatic platform-sender fallback), generates A4 PDF receipts/invoices via `pdf-lib` (including demo watermarks), and ensures reliable delivery through `notification_outbox` + `apps/worker`.

---

## 4. Quick Reference: Module-to-API, Database & SaaS Plan Map

### 4.1 Domain Module-to-API & Persistence Map

| Module (`modules/*` / `packages/*`) | Workspace Package | Primary API Mounts | Core PostgreSQL Tables |
| :--- | :--- | :--- | :--- |
| **Auth & Identity** | `@calcart/auth` | `/api/v1/auth/*`, `/api/v1/invitations/*`, `/api/v1/storefront/[slug]/auth/*` | `users`, `sessions`, `password_reset_tokens`, `email_verification_tokens`, `store_invitations` |
| **Stores & Domains** | `@calcart/stores`, `@calcart/tenant` | `/api/v1/stores/*`, `/api/v1/domains/resolve`, `/api/v1/currencies/rates` | `organizations`, `organization_memberships`, `stores`, `store_settings`, `store_memberships`, `store_domains`, `store_currencies`, `storefront_landing_pages` |
| **Products & Reviews** | `@calcart/products` | `/api/v1/stores/[id]/{products,collections,categories,reviews}/*`, `/api/v1/storefront/[slug]/products/*` | `products`, `product_variants`, `product_options`, `product_option_values`, `product_media`, `product_variant_media`, `product_option_value_media`, `collections`, `collection_products`, `categories`, `product_types`, `product_tags`, `product_tag_assignments`, `product_reviews`, `product_review_reports`, `product_review_moderation_logs` |
| **Inventory** | `@calcart/inventory` | `/api/v1/stores/[id]/inventory/*`, `/api/v1/public/inventory/*` | `inventory_items`, `inventory_adjustments`, `inventory_reservations` |
| **Customers & Loyalty** | `@calcart/customers` | `/api/v1/stores/[id]/customers/*`, `/api/v1/storefront/[slug]/{account,wishlist,newsletter}/*` | `customers`, `customer_addresses`, `customer_wishlists`, `newsletter_subscribers` |
| **Carts** | `@calcart/carts` | `/api/v1/stores/[id]/carts/*`, `/api/v1/storefront/[slug]/cart/*` | `carts`, `cart_items` |
| **Discounts** | `@calcart/discounts` | `/api/v1/stores/[id]/discounts/*`, `/api/v1/storefront/[slug]/{cart,checkout/[id]}/discount` | `discounts`, `discount_redemptions` |
| **Gift Cards & Credit** | `@calcart/giftcards` | `/api/v1/storefront/[slug]/gift-cards/*`, `checkout/[id]/{giftcard,store-credit}` | `gift_cards`, `gift_card_transactions`, `gift_card_recipients`, `checkout_gift_cards`, `order_gift_cards`, `store_credits`, `store_credit_transactions`, `checkout_store_credits`, `order_store_credits` |
| **Checkout** | `@calcart/checkout` | `/api/v1/stores/[id]/checkouts/*`, `/api/v1/storefront/[slug]/checkout/*` | `checkouts`, `checkout_items`, `checkout_shipping_quotes`, `checkout_tax_snapshots` |
| **Shipping** | `@calcart/shipping` | `/api/v1/stores/[id]/shipping/*`, `/api/v1/storefront/[slug]/checkout/[id]/shipping` | `shipping_settings`, `shipping_zones`, `shipping_rates`, `product_shipping_profiles` |
| **Tax & GST Invoicing** | `@calcart/tax` | `/api/v1/stores/[id]/tax/*`, `orders/[id]/invoice` | `tax_settings`, `gst_profiles`, `product_tax_profiles`, `tax_invoices`, `tax_invoice_lines`, `tax_invoice_sequences`, `tax_document_sequences` |
| **Payments & Webhooks** | `@calcart/payments` | `/api/v1/stores/[id]/payments/*`, `/api/v1/webhooks/payments/razorpay/*` | `payments`, `payment_attempts`, `payment_webhook_events`, `refunds`, `store_payment_gateways`, `idempotency_records` |
| **Orders & Analytics** | `@calcart/orders` | `/api/v1/stores/[id]/{orders,analytics}/*`, `/api/v1/public/orders/*` | `orders`, `order_items`, `order_addresses`, `order_status_history`, `shipments` |
| **Returns** | `@calcart/returns` | `/api/v1/stores/[id]/returns/*`, `/api/v1/storefront/[slug]/orders/[id]/returns/*` | `return_policies`, `return_requests`, `return_request_items`, `return_request_events` |
| **Developer Ecosystem** | `@calcart/db`, `@calcart/email` | `/api/v1/stores/[id]/{api-keys,webhooks,notifications}/*`, `/api/v1/public/*`, `/api/v1/openapi` | `store_api_keys`, `webhook_subscriptions`, `webhook_deliveries`, `notification_outbox` |
| **SaaS Billing & Admin** | `@calcart/subscriptions`, `@calcart/platform-admin` | `/api/v1/billing/*`, `/api/v1/webhooks/billing/razorpay`, `/api/platform/*` | `platform_plans`, `platform_subscriptions`, `platform_payment_transactions`, `platform_invoices`, `platform_invoice_sequences`, `platform_admin_users`, `platform_admin_sessions`, `platform_audit_logs`, `platform_security_events`, `platform_feature_flags`, `platform_system_settings` |

### 4.2 SaaS Plan & Entitlement Catalog (`platform_plans` — Migrations `0033` & `0064`)

| Plan Code (`platform_plans`) | Scope | Monthly / Annual (INR) | Max Stores | Max Products / Store | Fee (bps) | Key Gated Features (`features`) |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `store-launch` | `STORE` | ₹999 / ₹9,990 | 1 | 250 | 200 | `single_store`, `standard_checkout`, `email_support` |
| `store-pro` | `STORE` | ₹2,499 / ₹24,990 | 1 | 2,500 | 150 | `single_store`, `custom_domains`, `advanced_analytics`, `abandoned_cart_recovery`, `staff_roles`, `priority_support` |
| `starter` | `ORGANIZATION` | ₹1,999 / ₹19,990 | 1 | 250 | 200 | `basic_analytics`, `standard_checkout`, `single_store`, `email_support` |
| `growth` | `ORGANIZATION` | ₹4,999 / ₹49,990 | 5 | 2,500 | 150 | `advanced_analytics`, `custom_domains`, `abandoned_cart_recovery`, `priority_support`, `staff_roles` |
| `enterprise` | `ORGANIZATION` | ₹14,999 / ₹149,990 | 25 | 50,000 | 75 | `dedicated_account_manager`, `audit_export`, `custom_integrations`, `unlimited_variants`, `sla_guarantee` |
