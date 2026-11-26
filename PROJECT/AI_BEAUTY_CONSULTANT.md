# AI BEAUTY CONSULTANT Enterprise Knowledge Base & System Architecture Reference

> **Target Use:** High-Accuracy Retrieval-Augmented Generation (RAG) Document & Technical Reference  
> **Platform:** AI Beauty Consultant (Intelligent Computer Vision Skincare Diagnostics & B2B Salon Marketplace Ecosystem)  
> **Version:** 2.0 (Enterprise Production Release)  
> **Classification:** Full System Architecture, Domain Models, Workflows, APIs, Mathematical Formulations, and State Specifications  

---

## Executive Summary & System Overview

**AI Beauty Consultant** is an enterprise-grade, multi-tenant, AI-powered computer vision diagnostics and beauty commerce ecosystem. The platform seamlessly unifies deep-learning facial diagnostics, personalized algorithmic skincare regimens, virtual augmented makeover studios, a two-sided salon marketplace with smart slot reservations, B2B partner operational tooling (staff scheduling, attendance, commission, live waitlists), predictive business intelligence (including machine learning no-show prediction), social video reels commerce, and enterprise governance with granular Role-Based Access Control (RBAC).

Designed with operational resilience as a primary architectural pillar, AI Beauty Consultant employs an adaptive **Model Memory Guard** architecture. Deep neural networks (DenseNet-201 and EfficientNetV2-S) are lazily loaded and gated by real-time hardware memory and cgroup checks. If host memory is constrained (such as on cloud tiers with $\le 1.0\text{ GB}$ RAM), the system gracefully and transparently falls back to high-precision classical computer vision heuristics (MediaPipe 468-point 3D face mesh geometry, LAB color space K-Means clustering, HSV Value-channel CLAHE luminance ratios, and Shannon image entropy) with zero service disruption or out-of-memory (OOM) crashes.

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                           AI BEAUTY CONSULTANT PLATFORM ECOSYSTEM                       │
├──────────────────────────┬──────────────────────────┬───────────────────────────────────┤
│     Consumer AI Suite    │   B2B Salon Marketplace  │     Enterprise Governance         │
├──────────────────────────┼──────────────────────────┼───────────────────────────────────┤
│ • 468-Pt Face Mesh CV    │ • Geo & Places Discovery │ • Multi-Tenant Franchise Orgs     │
│ • 8 Diagnostic Metrics   │ • Atomic Slot Locking    │ • 9-Level Granular RBAC Hierarchy │
│ • 8 Face Shape Classes   │ • Staff Attendance & HR  │ • TOTP Two-Factor Auth & Sessions │
│ • Virtual Makeover AR    │ • Predictive No-Show ML  │ • Security Telemetry & IP Block   │
│ • OCR Ingredient Scanner │ • Marketing & Automations│ • Dynamic Feature Flags           │
│ • Shoppable Routines     │ • Wholesale B2B Orders   │ • Append-Only Audit Logging       │
└──────────────────────────┴──────────────────────────┴───────────────────────────────────┘
```

### Technology Stack

| Layer | Technologies / Frameworks |
| --- | --- |
| **Frontend UI / Client** | React 19, React Router 7, Vite, Tailwind CSS, Framer Motion, MediaPipe Web SDK (`@mediapipe/face_mesh`, `@mediapipe/tasks-vision`), Lucide Icons, Recharts, Canvas API |
| **Backend REST API** | FastAPI 0.110+ (Python 3.10+), Uvicorn ASGI Server, Pydantic v2 data validation, Starlette Middleware, Async ThreadPool Background Workers |
| **Primary Datastore** | MongoDB 6.0+ (via `pymongo` driver) with compound, sparse, TTL, and geospatial 2dsphere indexes across 53 collections |
| **Object & Image Storage** | Local Secure Media File Store with HMAC-SHA256 time-limited signed URLs (`/api/analyze/secure-image/{filename}?exp=...&sig=...`), biometric isolation, and path-traversal hardening |
| **Computer Vision & ML** | MediaPipe (468 facial landmarks), OpenCV (Headless), PyTorch & Torchvision (`EfficientNetV2-S` for face shape), TensorFlow / Keras (`DenseNet-201` for skin classification), Caffe DNN (`gender_net.caffemodel`), Scikit-Image, NumPy |
| **Memory & Process Guard**| `psutil` virtual memory inspector and Linux cgroup quota monitor (`/sys/fs/cgroup/memory/`) gating heavy framework imports |
| **LLM & Generative AI** | OpenRouter API (`anthropic/claude-3.5-sonnet`, `meta-llama/llama-3-70b-instruct`, `openai/gpt-4o`) with dynamic prompt injection and local heuristic fallback engines |
| **Payments & Billing** | Razorpay SDK (Order generation, HMAC-SHA256 signature verification, refunds, and transaction logging) |
| **Security & Cryptography** | `python-jose` (Cryptographic JWT with RS256/HS256), `passlib` with Argon2-cffi & bcrypt, `pyotp` (RFC 6238 TOTP 2FA), Fernet symmetric encryption, Correlation ID tracing (`X-Request-ID`) |
| **Communications** | SMTP (`aiosmtplib` / SSL port 465) for OTP validation, transaction invoices, appointment reminders, and automated marketing campaigns |

---

### User Roles & Access Control Hierarchy

AI Beauty Consultant enforces a strict, hierarchical 9-level Role-Based Access Control (RBAC) model implemented in `app/auth/rbac.py` and `app/services/rbac_service.py`:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                   AI Beauty Consultant Enterprise Role Hierarchy                       │
├────────────────────────────────┬──────────────────────────┬────────────────────────────┤
│ Super Admin (`super_admin`)     │ Platform Admin (`admin`) │ Business Admin (`biz_admin`)│
│ Level 0: Full System Control   │ Level 1: Global Ops      │ Level 2: Commerce Ops      │
├────────────────────────────────┼──────────────────────────┼────────────────────────────┤
│ Department Admin (`dept_admin`)│ Manager (`manager`)      │ Expert / Dermatologist     │
│ Level 3: Department Scopes     │ Level 4: Salon Network   │ Level 5: `expert`          │
├────────────────────────────────┼──────────────────────────┼────────────────────────────┤
│ Shop Owner (`shop_owner`)      │ Premium User (`premium`) │ Standard User (`user`)     │
│ Level 5: Salon B2B Partner     │ Level 6: Paid Subscriber │ Level 7: Basic Customer    │
└────────────────────────────────┴──────────────────────────┴────────────────────────────┘
```

* **Super Admin (`super_admin` — Level 0):** Master administrative authority. Possesses universal system access across all 53 collections, database indexing management, enterprise organization trees, custom permission provisioning, role hierarchy configuration, system seed data execution, and global platform security configuration.
* **Platform Admin (`admin` / `platform_admin` — Level 1):** Global operations governor. Conducts salon registration verifications, deactivates non-compliant partners, manages global user directories, inspects system audit logs (`salon_events`, `audit_logs`), broadcasts platform-wide announcements, manages system feature flags, and resolves escalated support tickets.
* **Business Admin & Department Admin (`business_admin` / `department_admin` — Levels 2–3):** Oversees regional business operations, franchise organizations, multi-salon performance, and cross-departmental compliance.
* **Salon Owner / B2B Partner (`shop_owner` — Level 5):** Verified merchant partner. Manages salon profile, catalog services, pricing, business operating hours, staff directories, shift attendance, commission payouts, live waitlists, promotional coupons, SMS/email marketing campaigns, B2B wholesale orders, and AI business insights (including predictive no-show analytics).
* **Expert / Dermatologist (`expert` — Level 5):** Licensed skincare professional. Reviews flagged AI diagnostic scans in the expert queue, overrides or validates diagnostic scores, issues clinical advice, and conducts professional consultations.
* **Salon Staff / Stylist (`staff`):** Service provider tied to a verified salon. Views assigned appointments, logs daily shift attendance, and tracks performance commissions.
* **Premium Customer (`premium` — Level 6):** Paid subscriber. Entitled to unlimited diagnostic scans, extended historical trend analytics, downloadable clinical PDF reports, priority customer support, early access to beta features, and exclusive loyalty tier multipliers.
* **Standard User / Customer (`user` — Level 7):** Registered consumer. Accesses AI face and skin analysis, virtual try-on studio, OCR ingredient scanner, salon booking marketplace, e-commerce routine ordering, loyalty rewards wallet, and AI beauty consultant chat.
* **Guest / Anonymous (`guest` — Level 8):** Unauthenticated public visitor. Can browse public landing pages, search salons, view public pricing, and test the analysis pipeline via demo mode.

---

## 1. Modules

AI Beauty Consultant is structured into 15 core operational modules:

### Module 1: AI Face, Skin & Biometric Analysis Engine

* **Endpoints:** `POST /api/analyze`, `GET /api/analyze/status/{job_id}`, `GET /api/analyze/secure-image/{filename}`, `GET /api/history`, `GET /api/trends`
* **Services & Core Files:** `app.api.routes`, `app.core.analysis_queue`, `app.pipeline.face_detection`, `app.pipeline.preprocess`, `app.ml.analysis_cv`, `app.ml.skin_model_loader`, `app.ml.face_shape_predictor`, `app.core.model_memory_guard`, `app.utils.signed_url`
* **Functionalities:**
  * **Asynchronous Non-Blocking Execution Queue:** Employs a multi-threaded asynchronous worker pool (`analysis_queue.py`). Large image uploads return HTTP 202 Accepted immediately with a unique `job_id`, preventing ASGI event-loop blocking and Uvicorn gateway timeouts during compute-heavy CV/CNN runs. Clients poll `/api/analyze/status/{job_id}` until completion (results cached for 10 minutes in memory/DB).
  * **Image Pre-Flight & Gating Validation:** Executes `ImageQualityValidator.validate()`. Downsamples images with dimensions $> 1024\text{ px}$ preserving aspect ratio; assesses lighting balance, contrast variance, and Laplacian sharpness (`cv2.Laplacian`) to reject blurred, excessively dark, or overexposed images before invoking ML models.
  * **MediaPipe 3D Face Landmarking:** Detects facial boundaries and extracts 468 three-dimensional coordinate landmarks (`app/models/face_landmarker.task`). Validates head pose orientation (roll, pitch, yaw) and eye aspect ratio to guarantee frontal alignment.
  * **Multi-Face Discrimination:** When multiple individuals appear in the image, the algorithm measures bounding box pixel areas ($W \times H$), isolates the dominant primary face, and flags `multiple_faces_detected = True` for auditability.
  * **Dual-Track Face Shape Classifier (8 Classes):** Classifies face shapes into *Oval, Round, Square, Heart, Diamond, Long, Pear, Triangle*.
    * *Deep Learning Track:* PyTorch `EfficientNetV2-S` model (`face_shape_efficientnetv2s.pth`), loaded lazily only when system RAM exceeds threshold (`FACE_SHAPE_MODEL_MIN_RAM_GB`, default $\ge 1.0\text{ GB}$).
    * *Geometric Ratio Fallback:* When memory is constrained, executes mathematical landmark ratio measurements across jawline width, cheekbone width, forehead width, facial height, and jawline angles ($\theta_{\text{jaw}}$).
  * **Eight (8) Diagnostic Skin Health Metrics:**
    * *Acne:* Hybrid blend of DenseNet-201 CNN skin classification and CIELAB color-space K-Means clustering ($K=2$) isolating erythema/redness in cheek regions, smoothed via a sigmoid non-linear transfer function.
    * *Oiliness:* Evaluates regional luminance contrast using CLAHE-equalized HSV Value channels, calculating the ratio of T-Zone brightness to cheek brightness ($R_{\text{oil}} = \bar{V}_{\text{tzone}} / \bar{V}_{\text{cheeks}}$), combined with CNN predictions.
    * *Texture:* Calculates Shannon Information Entropy over grayscale cheek regions to quantify micro-roughness.
    * *Hydration:* Evaluates cheek epidermal reflectance and normalized grayscale brightness ($30\%\text{--}95\%$).
    * *Evenness:* Computes the inverse standard deviation ($\sigma$) of cheek pixel intensity distributions ($100 - 2\sigma$).
    * *Barrier Health:* Derived physical composite metric ($60\%\text{ Hydration} + 40\%\text{ Evenness}$).
    * *Pores:* Micro-roughness proxy metric calculated as $85\%$ of the normalized Texture metric.
    * *Elasticity:* Composite structural index calculated as $50\%\text{ Hydration} + 50\%\text{ Texture}$.
  * **Color & Style Telemetry:** Extracts precise hexadecimal skin tone, computes warm/cool/neutral undertones via RGB/LAB channel ratios, determines eye and hair color, and assigns the user to a seasonal color palette (*Spring, Summer, Autumn, Winter*).
  * **Clinical Diagnostic Overlay Generation:** Overlays anatomical jawline contours, T-Zone bounding boxes, and cheek health indicators onto the scan (`generate_annotated_image()`), rendered in luxury tech styling with cyan and gold accents.
  * **Cryptographic Biometric Image Security:** Prohibits raw public static image directory mounting. Biometric scans and annotated overlays are accessible strictly through time-limited, HMAC-SHA256 signed URLs (`/api/analyze/secure-image/{filename}?exp=...&sig=...`) with path traversal guards.

---

### Module 2: Personalized Beauty Intelligence & Multi-Modal Recommendation Engine

* **Endpoints:** `POST /api/recommend-services`, `GET /api/routine/recommendations`, `POST /api/routine/build`, `GET /api/affiliate/recommendations`
* **Services & Core Files:** `app.ml.beauty_recommender`, `app.ml.product_intelligence`, `app.ml.personalized_tips`, `app.recommender.engine`, `app.api.routine_routes`, `app.api.affiliate_routes`
* **Functionalities:**
  * **Rules-Based & Algorithmic Product Matching:** Matches detected skin scores, face shapes, and seasonal palettes against an extensive beauty knowledge base to recommend cleansers, serums, exfoliants, moisturizers, and sunscreens.
  * **Circadian AM/PM Regimen Generation:** Builds sequential morning (cleanse, hydrate, antioxidant, SPF) and evening (double cleanse, active repair, barrier restoration, night cream) skincare routines tailored to user diagnostics.
  * **Hairstyle & Facial Framing Suggestions:** Suggests flattering haircuts, volume distributions, and beard/fringe styles based on mathematical facial proportions (e.g., side parts and volume on top for Round faces; soft layers for Square faces).
  * **Nail Styling & Shade Intelligence:** Recommends nail shapes (Almond, Coffin, Square, Oval) and polish shades harmonized with the user's detected skin undertone and seasonal color palette.
  * **Clinical Service Matchmaking (`/api/recommend-services`):** Translates diagnostic anomalies directly into professional salon treatments (e.g., high acne triggers Salicylic Chemical Peels and Blue LED therapy; severe dehydration triggers Hydrafacials; low elasticity triggers Microcurrent lifting).

---

### Module 3: Conversational AI Beauty Consultant (Hybrid LLM & Rule-Based Chat)

* **Endpoints:** `POST /api/chat`, `POST /api/chat/message`
* **Services & Core Files:** `app.api.routes`, `app.api.chat_routes`, `app.ml.chatbot`, `app.ml.consultant`
* **Functionalities:**
  * **Diagnostic Context Injection:** Intercepts incoming chat queries and injects the user's most recent diagnostic scan profile (skin metrics, acne score, oiliness, hydration, face shape, undertone, and allergies) into the prompt context.
  * **OpenRouter Cloud LLM Pipeline:** Communicates with advanced generative models (`anthropic/claude-3.5-sonnet`, `meta-llama/llama-3-70b-instruct`) using structured system prompts instructing the AI to act as an empathetic, board-certified aesthetic consultant.
  * **Resilient Offline Fallback Engine:** If the external LLM API is unavailable, throttled, or unconfigured, the system automatically redirects the query through a localized NLP intent classifier (`chatbot.py`), matching regex patterns and symptom keywords to structured beauty recommendations without user disruption.

---

### Module 4: Virtual Try-On & Digital Makeover Studio

* **Endpoints:** `POST /api/virtual/tryon`, `POST /api/virtual/tryon/foundation-match`
* **Services & Core Files:** `app.api.virtual_routes`, `app.ml.virtual_tryon`, `app.ml.foundation_db`, `Frontend/src/features/styling/VirtualStudio.js`
* **Functionalities:**
  * **AR Lip Color Simulation:** Detects outer and inner lip landmark polygons via MediaPipe; applies realistic color blending in the LAB color space with configurable opacity, gloss sheen specular highlights, and matte diffusion.
  * **Foundation Shade Matching Engine:** Extracts calibrated skin hexadecimal values from the cheek ROI; computes perceptual color distance ($\Delta E$) against a database of commercial foundation shades (MAC, Fenty Beauty, Maybelline, Estée Lauder) to suggest exact shade codes.
  * **Hair Color Transformation:** Isolates hair regions using localized color segmentation and applies chromatic hue shifts for instant virtual try-on.
  * **Interactive Comparison Slider:** Provides an in-browser before-and-after split-view canvas slider (`ComparisonSlider.js`) allowing users to drag and inspect simulated makeovers against their raw photograph.

---

### Module 5: Ingredient Intelligence & Safety Scanner (OCR & Conflict Engine)

* **Endpoints:** `POST /api/ingredient/ocr`, `POST /api/ingredient/scan`, `POST /api/ingredient/conflict`
* **Services & Core Files:** `app.api.ingredient_routes`, `app.ml.ingredient_db`, `Frontend/src/features/styling/IngredientScanner.js`, `Frontend/src/features/styling/IngredientConflictChecker.js`
* **Functionalities:**
  * **OCR Label Parsing:** Accepts uploaded cosmetic packaging photos, performs text extraction via OCR, normalizes ingredient naming conventions (INCI standards), and parses individual chemical constituents.
  * **Toxicology & Safety Database (`ingredient_db.py`):** Cross-references extracted ingredients against safety indices: comedogenic rating ($0\text{--}5$), irritation index ($0\text{--}5$), allergen status, EWG hazard level, and functional purpose (humectant, emollient, active acid, preservative).
  * **Multi-Product Contraindication Engine:** Evaluates user routines to prevent hazardous active ingredient pairings (e.g., flagging Retinol combined with AHA/BHA chemical exfoliants, Vitamin C combined with high-strength Niacinamide, or multiple overlapping peeling acids).

---

### Module 6: Skin Journey, Progress Tracking & Verified Beauty Passport

* **Endpoints:** `GET /api/progress/timeline`, `GET /api/progress/comparison`, `GET /api/passport/me`, `GET /api/passport/client/{booking_id}`
* **Services & Core Files:** `app.api.progress_routes`, `app.api.passport_routes`, `Frontend/src/features/skin/SkinJourney.js`, `Frontend/src/features/skin/GoalsTracker.js`, `Frontend/src/features/passport/BeautyPassport.js`
* **Functionalities:**
  * **Longitudinal Skin Analytics:** Stores sequential diagnostic scans in `analysis_history` and `analysis_results`, tracking metric trajectories (acne healing curves, hydration increases, texture smoothing) across configurable time windows (7 days, 30 days, 90 days, 1 year).
  * **Goal Setting & Streak Verification:** Enables users to establish skincare targets (e.g., reduce oiliness by $20\%$, increase barrier strength) and monitors progress via routine check-ins.
  * **Verified Digital Beauty Passport:** Generates an interoperable client beauty credential (`_build_passport()`). Compiles skin type, undertone, known sensitivities, active allergies, treatment history, and diagnostic stats. Salon stylists can scan or look up a client's passport via `/api/passport/client/{booking_id}` to prevent allergic reactions and tailor treatments.

---

### Module 7: B2B Salon Marketplace, Discovery & Smart Booking Engine

* **Endpoints:** `GET /api/salons`, `GET /api/salons/nearby`, `GET /api/salons/google-places`, `GET /api/salons/{id}`, `GET /api/salons/{id}/available-slots`, `POST /api/salons/book-slot`, `GET /api/salons/my-slot-bookings`, `PATCH /api/salons/my-slot-bookings/{id}/cancel`, `POST /api/salons/reviews`, `POST /api/salons/{id}/wishlist`
* **Services & Core Files:** `app.api.salon_routes`, `app.api.salon_service_routes`, `app.api.appointment_routes`, `app.utils.salon_cache`, `app.mongodb.collections.salons_collection`, `app.mongodb.collections.slot_bookings_collection`
* **Functionalities:**
  * **Geospatial & Places Discovery:** Implements MongoDB 2dsphere spatial indexing for radius-based salon searching (`/nearby`), enriched by live Google Places API synchronization (`/google-places`).
  * **Dynamic Slot Availability Engine:** Computes real-time open booking windows by evaluating salon opening hours, booked appointments, staff schedules, and service durations.
  * **Atomic Slot Reservation Locking:** When a customer initiates a booking, the system creates an ephemeral lock in `slot_bookings_collection` with an expiration TTL, preventing race conditions and double-bookings.
  * **Multi-Service Cart Booking:** Allows clients to bundle multiple salon services (haircut, facial, manicure) into a single sequential appointment with unified billing.
  * **Verified Client Reviews:** Restricts review submissions to customers who completed verified appointments at that salon, calculating aggregated rating metrics ($1.0\text{--}5.0$).

---

### Module 8: Salon Partner Operations & Staff HR Management

* **Endpoints:** `POST /api/salons/register`, `GET /api/salons/owner/my-salon`, `PUT /api/salons/owner/update`, `POST /api/salons/owner/services`, `PUT /api/salons/owner/services/{name}`, `PATCH /api/salons/owner/services/{name}/toggle`, `PUT /api/salons/owner/hours`, `POST /api/salons/owner/upload-cover`, `GET /api/staff`, `POST /api/staff`, `GET /api/staff/{id}`, `PUT /api/staff/{id}`, `DELETE /api/staff/{id}`, `POST /api/staff/attendance`, `GET /api/staff/{id}/commissions`, `GET /api/waitlist`, `POST /api/waitlist/add`, `PUT /api/waitlist/{id}/status`
* **Services & Core Files:** `app.api.staff_routes`, `app.api.waitlist_routes`, `app.api.salon_routes`, `Frontend/src/features/partner/StaffManagement.js`, `Frontend/src/features/partner/LiveWaitlist.js`, `Frontend/src/features/marketplace/ShopOwnerDashboard.js`
* **Functionalities:**
  * **Merchant Onboarding & Catalog Builder:** Enables salon owners to register their business, upload cover banners and showcase galleries, configure custom operating schedules per day of week, and curate service menus with prices, durations, and category tags.
  * **Staff Directory & Skills Matrix:** Registers stylists, colorists, and aestheticians; assigns service capabilities; and manages individual work schedules.
  * **Daily Attendance & Leave Tracking:** Records daily clock-in/clock-out timestamps in `staff_attendance` and manages paid/unpaid leave approvals in `staff_leaves`.
  * **Automated Commission Engine:** Calculates staff compensation based on completed service appointments, applying flat-rate or tiered percentage commissions recorded in `commissions_collection`.
  * **Live Walk-In Waitlist:** Digital queue management system (`waitlist_collection`) allowing salon hosts to register walk-in guests, compute dynamic estimated wait times, and broadcast SMS/push ready notifications.

---

### Module 9: AI Business Insights, Predictive Analytics & No-Show Predictor

* **Endpoints:** `GET /api/insights/dashboard`, `GET /api/insights/services-breakdown`, `GET /api/insights/customer-retention`, `GET /api/insights/churn-risk`, `GET /api/appointments/noshow-risk`, `POST /api/appointments/send-reminder`, `GET /api/invoices/analytics/revenue`, `POST /api/invoices/create`
* **Services & Core Files:** `app.api.insights_routes`, `app.api.noshow_routes`, `app.api.invoice_routes`, `Frontend/src/features/partner/BusinessInsights.js`, `Frontend/src/features/partner/NoShowPredictor.js`
* **Functionalities:**
  * **Executive Salon Dashboard:** Visualizes Gross Merchandise Value (GMV), net revenue, booking conversion rates, average ticket size, and staff utilization rates.
  * **Service Profitability Matrix:** Breaks down revenue by service category (hair, skin, nails, spa) to highlight high-margin offerings.
  * **Predictive No-Show Risk Engine (`_calculate_noshow_score`):** Analyzes incoming appointments using a multi-factor risk model:
    * First-time client penalty ($+30\text{ pts}$) vs repeat client discount.
    * Time of day risk (early morning before 9 AM or late evening after 7 PM adds $+20\text{ pts}$).
    * High-risk days of week (Mondays and Fridays add $+15\text{ pts}$).
    * Historical client cancellations ($\ge 2$ cancellations adds $+25\text{ pts}$).
    * Same-day impulsive bookings ($+10\text{ pts}$).
  * **Targeted Automated Reminders:** Enables single-click dispatch of SMS or email appointment confirmations specifically targeting high-risk bookings to protect salon revenue.
  * **Automated Invoice Generation:** Creates standardized commercial invoices (`invoices_collection`) with tax breakdowns (GST/VAT), payment method tracking, and downloadable records.

---

### Module 10: B2B Marketing, Campaigns, Coupons & Automated Retention

* **Endpoints:** `GET /api/campaigns`, `POST /api/campaigns/create`, `PUT /api/campaigns/{id}`, `POST /api/campaigns/{id}/send`, `POST /api/campaigns/ai-generate`, `GET /api/campaigns/automations`, `PUT /api/campaigns/automations/{id}/toggle`, `GET /api/coupons/owner/list`, `POST /api/coupons/owner/create`, `PATCH /api/coupons/owner/{id}/toggle`, `POST /api/coupons/validate`, `POST /api/coupons/redeem`
* **Services & Core Files:** `app.api.campaign_routes`, `app.api.coupon_routes`, `Frontend/src/features/partner/MarketingTools.js`
* **Functionalities:**
  * **Multi-Channel Promotional Campaigns:** Broadcasts targeted marketing messages across SMS, Email, and in-app notifications filtered by client segment (all clients, VIP clients, dormant clients inactive for $>45$ days).
  * **AI Promotional Copywriter (`/api/campaigns/ai-generate`):** Leverages LLM prompting to draft high-converting seasonal promotion text, discount announcements, and beauty holiday copy.
  * **Smart Coupon Engine:** Supports percentage-off and fixed-amount discounts with fine-grained restrictions: minimum spend thresholds, maximum discount caps, per-user usage limits, overall redemption quotas, and expiration dates.
  * **Lifecycle Retention Automations (`automations_collection`):** Event-triggered marketing sequences:
    * *Birthday Rewards:* Auto-dispatches personalized discount vouchers on the client's birthday.
    * *Dormant Win-Back:* Dispatches re-engagement offers when a client has not booked in 60 days.
    * *Post-Appointment Review Request:* Triggers feedback requests 2 hours after service completion.

---

### Module 11: E-Commerce, Shoppable Routines & B2B Inventory Management

* **Endpoints:** `GET /api/ecommerce/products`, `GET /api/ecommerce/cart`, `POST /api/ecommerce/cart`, `DELETE /api/ecommerce/cart/{id}`, `POST /api/ecommerce/checkout`, `GET /api/ecommerce/orders`, `POST /api/orders/create`, `GET /api/orders/my-orders`, `GET /api/orders/{id}`, `PATCH /api/orders/{id}/cancel`, `GET /api/inventory`, `POST /api/inventory`, `PUT /api/inventory/{id}`, `DELETE /api/inventory/{id}`, `POST /api/inventory/adjust`, `GET /api/inventory/alerts/low-stock`
* **Services & Core Files:** `app.api.ecommerce_routes`, `app.api.orders_routes`, `app.api.inventory_routes`, `Frontend/src/features/ecommerce/EcommerceStore.js`, `Frontend/src/features/ecommerce/ShoppableRoutines.js`, `Frontend/src/features/ecommerce/CartDrawer.js`
* **Functionalities:**
  * **Consumer Retail Store:** Browse curated beauty products categorized by skin concern, brand, and ingredient profile with live inventory status.
  * **AI Shoppable Routines (`ShoppableRoutines.js`):** Translates the user's diagnostic analysis directly into a pre-populated shopping cart containing their complete tailored AM/PM skincare regimen with 1-click bundle checkout.
  * **Salon Retail Inventory Management:** Tracks salon on-premise retail stock levels in `inventory_collection`; logs inventory adjustments (restock, damaged goods, in-salon usage, sales); and triggers alerts when stock drops below threshold.
  * **B2B Wholesale Procurement:** Wholesale beauty catalog (`b2b_products`) enabling salons to order professional-grade backbar supplies and retail stock directly through the platform (`b2b_orders`).

---

### Module 12: Customer Loyalty, Gamification & Social Beauty Reels

* **Endpoints:** `GET /api/loyalty/wallet`, `POST /api/loyalty/earn`, `POST /api/loyalty/redeem`, `GET /api/loyalty/tiers`, `POST /api/loyalty/referral/apply`, `GET /api/gamification/status`, `GET /api/reels/feed`, `GET /api/reels/owner/my-reels`, `POST /api/reels/upload`, `POST /api/reels/{id}/like`, `POST /api/reels/{id}/save`, `POST /api/reels/{id}/view`, `DELETE /api/reels/{id}`
* **Services & Core Files:** `app.api.loyalty_routes`, `app.api.gamification_routes`, `app.api.reels_routes`, `Frontend/src/features/loyalty/LoyaltyWallet.js`, `Frontend/src/features/reels/ReelsFeed.js`
* **Functionalities:**
  * **Four-Tier Loyalty Wallet:** Tracks rewards points across four ascending tiers (*Bronze, Silver, Gold, Platinum*). Points accrue from diagnostic scans, appointment completions, e-commerce purchases, and client referrals.
  * **Tier Multipliers & Redemption:** Higher tiers earn points at accelerated rates ($1.0\times\text{--}2.0\times$). Points are redeemable during appointment or cart checkout for instant currency discounts.
  * **Habit Gamification & Badges:** Awards achievement badges (`user_badges`) for behavioral milestones: "Scan Pioneer" (first scan), "Routine Devotee" (7-day routine streak), "Glow Master" (measurable skin improvement over 30 days).
  * **Short-Form Video Reels Feed ("Beauty Reels"):** High-engagement vertical video feed (`reels_collection`) showcasing makeup transformations, salon styling tutorials, and skincare advice. Features real-time like/save counters, view metric tracking, and shoppable product tagging overlays enabling viewers to buy featured products directly from the video.

---

### Module 13: Payments, Subscriptions & Monetization Engine

* **Endpoints:** `GET /api/payments/config`, `POST /api/payments/create-order`, `POST /api/payments/verify`, `POST /api/payments/refund`, `GET /api/payments/my-history`, `GET /api/premium/pricing`, `GET /api/premium/features`, `POST /api/premium/upgrade`, `POST /api/premium/downgrade`, `GET /api/premium/usage`
* **Services & Core Files:** `app.api.payment_routes`, `app.api.premium_routes`, `Frontend/src/pages/PremiumPage.js`
* **Functionalities:**
  * **Razorpay Gateway Integration:** Generates verified order IDs (`create-order`) for appointment deposits, e-commerce carts, and subscription plans.
  * **Cryptographic Webhook Signature Verification:** Validates Razorpay payment payloads using HMAC-SHA256 signatures (`verify`) to guarantee non-repudiation and prevent transaction spoofing.
  * **Automated Refund Pipeline:** Processes merchant-initiated appointment cancellations and returns funds via Razorpay refund APIs.
  * **SaaS Tier Management:** Enforces tiered subscription access (*Basic, Gold, Premium*) with monthly quota meters, unlocking advanced PDF exports, expert dermatologist reviews, and unlimited skin journey tracking.

---

### Module 14: Enterprise Multi-Tenancy, Developer API & Form Builder

* **Endpoints:** `GET /api/organizations/tree`, `PATCH /api/organizations/{id}`, `DELETE /api/organizations/{id}`, `POST /api/organizations/{id}/assign-member`, `GET /api/webhooks/keys`, `POST /api/webhooks/keys/generate`, `DELETE /api/webhooks/keys/{id}`, `GET /api/webhooks`, `POST /api/webhooks/register`, `POST /api/webhooks/{id}/test`, `DELETE /api/webhooks/{id}`, `GET /api/forms/templates`, `POST /api/forms/templates`, `DELETE /api/forms/templates/{id}`, `POST /api/forms/submit`, `GET /api/forms/submissions`
* **Services & Core Files:** `app.api.org_routes`, `app.api.webhook_routes`, `app.api.form_routes`, `Frontend/src/features/partner/DeveloperAPI.js`
* **Functionalities:**
  * **Franchise Organization Tree:** Manages multi-branch salon enterprises (`organizations`, `franchises`), supporting centralized billing, consolidated reporting, and branch manager delegation.
  * **Developer API Gateway:** Provisions B2B developer API keys (`api_keys_collection`) with rate limiting and scoped entitlements for external salon POS and booking integrations.
  * **Event-Driven Webhook Dispatcher:** Outbound webhook publisher (`webhooks_collection`) emitting signed JSON events (`appointment.created`, `appointment.cancelled`, `analysis.completed`) to third-party endpoints.
  * **Custom Consultation Form Builder:** Salon owners design custom client intake forms (pre-treatment questionnaires, medical contraindication waivers, consent signatures), persisting responses in `form_submissions_collection`.

---

### Module 15: Enterprise Security, RBAC & Platform Administration

* **Endpoints:** `POST /api/auth/customer/signup`, `POST /api/auth/shop-owner/signup`, `POST /api/auth/login`, `POST /api/auth/refresh`, `POST /api/auth/logout`, `GET /api/auth/me`, `POST /api/twofa/enable`, `POST /api/twofa/verify`, `POST /api/twofa/disable`, `GET /api/admin/users`, `POST /api/admin/update-role`, `GET /api/admin/stats`, `GET /api/admin/audit-logs`, `GET /api/salons/admin/pending`, `PATCH /api/salons/admin/{id}/verify`, `PATCH /api/salons/admin/{id}/deactivate`, `GET /api/security-admin/dashboard`, `GET /api/security-admin/alerts`, `GET /api/security-admin/ip-list`, `POST /api/security-admin/ip-list`, `GET /api/feature-flags`, `PATCH /api/feature-flags/{id}`, `POST /api/support/create`, `GET /api/support/admin/all`, `PATCH /api/support/admin/{id}/status`
* **Services & Core Files:** `app.api.auth_routes`, `app.api.twofa_routes`, `app.api.admin_routes`, `app.api.security_admin_routes`, `app.api.feature_flag_routes`, `app.api.support_routes`, `app.api.rbac_enterprise_routes`, `app.services.security_service`, `app.services.admin_service`, `app.services.rbac_service`
* **Functionalities:**
  * **Dual Authentication Pipeline:** Segregated registration workflows for retail consumers (`/customer/signup`) and commercial salon partners (`/shop-owner/signup`), secured with password complexity checks, Argon2/bcrypt hashing, and email verification OTPs.
  * **RFC 6238 TOTP Two-Factor Authentication:** Generates QR codes via `pyotp`, validates one-time passwords, and provides emergency alphanumeric backup codes.
  * **Security Operations Center (SOC) Console:** Monitors failed authentication attempts, detects brute-force anomalies, maintains dynamic IP blocklists/allowlists (`ip_management`), and terminates active user sessions (`active_sessions`).
  * **Dynamic Feature Flagging:** Enables platform administrators to dark-launch, canary test, or kill-switch specific features without redeploying code.
  * **Salon Moderation Gate:** All newly registered salons remain locked in an unverified state until platform administrators verify licenses, address, and credentials.
  * **Centralized Support Ticketing:** Unified grievance management (`support_tickets`) enabling clients and salon owners to submit disputes, track ticket statuses, and exchange resolution notes with platform staff.

---

## 2. Module Linkages

### Architectural & Data Interconnections

The modules of AI Beauty Consultant operate as a tightly synchronized distributed network bound by shared MongoDB schemas, event-driven triggers, asynchronous task queues, and cryptographic authentication tokens:

```
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│                   AI BEAUTY CONSULTANT DATA & MODULE INTERCONNECTIONS                          │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

 ┌──────────────┐   1:1    ┌──────────────┐    1:N   ┌───────────────────┐    1:N   ┌────────────────┐
 │    users     ├─────────►│user_settings ├─────────►│ analysis_results  ├─────────►│analysis_history│
 └──────┬───────┘          └──────────────┘          └─────────┬─────────┘          └────────────────┘
        │                                                      │
        │ 1:1                                                  │ 1:1 Diagnostic Profile
        ▼                                                      ▼
 ┌──────────────┐   1:N    ┌──────────────┐          ┌───────────────────┐    1:N   ┌────────────────┐
 │ loyalty_wal. ├─────────►│ user_badges  │          │  Beauty Passport  ├─────────►│  Intake Forms  │
 └──────────────┘          └──────────────┘          └─────────┬─────────┘          └────────────────┘
        ▲                                                      │ Stylist Look-Up
        │ Points Accrual                                       ▼
        │                  ┌──────────────┐    1:N   ┌───────────────────┐    1:N   ┌────────────────┐
        ├──────────────────┤ appointments │◄─────────┤      salons       ├─────────►│  salon_staff   │
        │                  └──────┬───────┘          └─────────┬─────────┘          └───────┬────────┘
        │                         │                            │                            │
        │                         │ 1:1                        │ 1:N                        │ 1:N
        │                         ▼                            ▼                            ▼
        │                  ┌──────────────┐          ┌───────────────────┐          ┌────────────────┐
        │                  │slot_bookings │          │  salon_services   │          │staff_attendance│
        │                  └──────────────┘          └───────────────────┘          └────────────────┘
        │                                                      │
        │                                                      │ Recommended Services
        │                                                      ▼
        │                  ┌──────────────┐    1:N   ┌───────────────────┐    1:N   ┌────────────────┐
        ├──────────────────┤ecommerce_ord.│◄─────────┤     products      │◄─────────┤   inventory    │
        │                  └──────────────┘          └─────────┬─────────┘          └────────────────┘
        │                                                      │ Tagged In
        │                                                      ▼
        │                                            ┌───────────────────┐    1:N   ┌────────────────┐
        └────────────────────────────────────────────┤       reels       ├─────────►│ campaigns/auto │
                                                     └───────────────────┘          └────────────────┘
```

#### Detailed Cross-Module Data Flows

1. **AI Analysis Engine (Module 1) $\longrightarrow$ Beauty Intelligence & Regimens (Module 2):**  
   The diagnostic metrics ($S_{\text{acne}}, S_{\text{oil}}, S_{\text{hyd}}$, etc.) and face shape generated by Module 1 serve as the direct input parameters for Module 2. The rules engine maps these scores to AM/PM regimens and queries the product catalog to assemble tailored routines.
2. **AI Analysis Engine (Module 1) $\longrightarrow$ Conversational Consultant (Module 3):**  
   When a user sends a message to the AI Consultant, Module 3 queries `analysis_results` for the user's latest diagnostic record, dynamically injecting their skin metrics, face shape, and tone into the LLM system prompt for context-rich advice.
3. **AI Analysis Engine (Module 1) $\longrightarrow$ Virtual Try-On Studio (Module 4):**  
   Cheek skin hex values and undertones detected in Module 1 are dispatched to Module 4's foundation matching engine, eliminating manual shade guesswork by matching against commercial product databases.
4. **AI Analysis Engine (Module 1) $\longrightarrow$ Verified Beauty Passport & Progress (Module 6):**  
   Every completed scan writes immutable records to `analysis_results` and `analysis_history`. Module 6 aggregates these scans to plot long-term healing trajectories and compiles the shareable Beauty Passport.
5. **AI Analysis (Module 1) & Passport (Module 6) $\longrightarrow$ Salon Marketplace & Booking (Module 7):**  
   The `/api/recommend-services` bridge converts high skin concern scores (e.g., severe acne) into recommended clinical salon services (e.g., Salicylic Peels). When the client books an appointment, the salon stylist queries the client's verified Beauty Passport via `/api/passport/client/{booking_id}` to inspect allergies and skin history before administering treatment.
6. **Marketplace Bookings (Module 7) $\longrightarrow$ Predictive Analytics & No-Show Engine (Module 9):**  
   Every appointment created in Module 7 triggers Module 9's heuristic ML no-show evaluator. The system scores booking lead times, historical client cancellations, and schedule time to compute risk percentages and prompt staff to send automated confirmations.
7. **Salon Operations (Module 8) $\longrightarrow$ Marketplace Slot Engine (Module 7):**  
   Operating hours configured in Module 8 and real-time attendance logs from `staff_attendance` directly constrain the available booking slots surfaced to clients in Module 7, guaranteeing clients can only book available staff.
8. **Salon Operations (Module 8) $\longrightarrow$ Automated Commission Accounting (Module 8 & 9):**  
   When an appointment transitions to `completed` in Module 7, the system triggers Module 8's commission worker, calculating staff compensation based on service pricing and recording it in `commissions_collection`.
9. **Beauty Intelligence (Module 2) $\longrightarrow$ E-Commerce & Shoppable Routines (Module 11):**  
   The AM/PM regimen generated in Module 2 powers the "Shoppable Routines" drawer in Module 11, populating the user's cart with matched cleansers, serums, and sunscreens with a single click.
10. **E-Commerce (Module 11) & Booking (Module 7) $\longrightarrow$ Loyalty, Gamification & Reels (Module 12):**  
    Every financial transaction (booking an appointment or completing a retail order) awards loyalty points to the user's wallet based on their current tier multiplier. In tandem, video creators in Module 12 tag retail products from Module 11 directly in social reels.
11. **All Commerce Modules (7, 11, 13) $\longrightarrow$ Payments & Security Governance (Module 13 & 15):**  
    All financial checkouts invoke Module 13's Razorpay engine for payment order generation and cryptographic webhook signature verification. Every status change, login event, and permission mutation logs an immutable record into Module 15's `salon_events` and `audit_logs` collections.

---

### End-to-End Operational Workflows & State Machine Governance

#### System-Wide Operational Flowchart

```
                          [USER / CLIENT TOUCHPOINT]
                                      │
                 ┌────────────────────┴────────────────────┐
                 ▼                                         ▼
      [Camera Capture / Upload]                 [Marketplace Exploration]
                 │                                         │
                 ▼                                         ▼
      [Image Quality Gating]                    [Geo / Places Salon Search]
      (Blur, Lighting, Framing)                            │
                 │                                         ▼
                 ▼                              [Select Services & Slot]
      [MediaPipe 468 Face Mesh]                            │
                 │                                         ▼
                 ▼                              [Atomic Slot Reservation]
      ┌──────────────────────┐                  (TTL Lock in slot_bookings)
      │  ASYNC ANALYSIS QUEUE│                             │
      ├──────────────────────┤                             ▼
      │ • EfficientNetV2-S   │                  [Razorpay Payment Order]
      │ • DenseNet-201 CNN   │                             │
      │ • 8 Diagnostic Scores│                             ▼
      │ • Color & Undertone  │                  [HMAC Signature Verified]
      └──────────┬───────────┘                             │
                 │                                         ▼
                 ▼                              (State: appointment_confirmed)
      (State: analysis_done)                               │
                 │                                         ▼
     ┌───────────┴───────────┐                  [Predictive No-Show ML]
     ▼                       ▼                  (Score: Risk 0 - 100%)
[Beauty Passport &      [Personalized AM/PM                │
 Progress Dashboard]     Shoppable Routine]                ▼
     │                       │                  [Targeted Reminder Sent]
     │                       ▼                             │
     │                 [1-Click Cart]                      ▼
     │                       │                  [Client Attends Salon]
     │                       ▼                  (Stylist Reads Passport)
     │                 [Razorpay Pay]                      │
     │                       │                             ▼
     │                       ▼                  (State: appointment_completed)
     │                 (State: order_paid)                 │
     │                                                     ▼
     └───────────────────────┬─────────────────────────────┘
                             │
                             ▼
             [Loyalty Wallet Points Accrued]
             [Achievement Badges Awarded]
```

---

#### Formal State Machine Governance

To ensure transactional integrity across distributed asynchronous operations, AI Beauty Consultant governs critical entity lifecycles through deterministic Finite State Machines (FSM):

##### 1. Analysis Job Lifecycle State Machine

| Current State | Permitted Action | Target State | Trigger Type | Required Preconditions |
| --- | --- | --- | --- | --- |
| `pending` | `start_processing` | `running` | Worker Thread | Background thread acquires task from queue. |
| `pending` | `cancel_job` | `cancelled` | Client / Timeout | Job cancelled or expired in queue. |
| `running` | `complete_analysis` | `done` | Automated System | CV/CNN pipeline finishes and writes to MongoDB. |
| `running` | `fail_analysis` | `error` | Automated System | Quality gate failure or unhandled exception. |
| `done` | `expire_job` | `expired` | System TTL (10m) | Memory/cache cleanup after TTL elapses. |

##### 2. Salon Partner Lifecycle State Machine

| Current State | Permitted Action | Target State | Trigger Type | Required Preconditions |
| --- | --- | --- | --- | --- |
| `registered` | `submit_for_review` | `pending_verification` | Salon Owner | Profile, location, and service menu created. |
| `pending_verification` | `verify_salon` | `verified` | Platform Admin | Admin validates business licenses and address. |
| `pending_verification` | `reject_salon` | `rejected` | Platform Admin | Credentials invalid or fraudulent. |
| `verified` | `deactivate_salon` | `deactivated` | Platform Admin | Terms violation or partner request. |
| `deactivated` | `reactivate_salon` | `verified` | Platform Admin | Dispute resolved and compliance restored. |

##### 3. Appointment & Slot Booking Lifecycle State Machine

| Current State | Permitted Action | Target State | Trigger Type | Required Preconditions |
| --- | --- | --- | --- | --- |
| `slot_locked` | `payment_success` | `confirmed` | Webhook / System | Razorpay HMAC signature successfully verified. |
| `slot_locked` | `lock_timeout` | `expired` | System TTL (15m) | Client abandoned checkout; slot released. |
| `confirmed` | `complete_service` | `completed` | Salon Owner / Staff | Client attended; service rendered. |
| `confirmed` | `client_cancel` | `cancelled` | Client | Cancelled prior to salon cut-off window. |
| `confirmed` | `record_no_show` | `no_show` | Salon Owner | Client failed to arrive for scheduled slot. |
| `cancelled` | `issue_refund` | `refunded` | System / Admin | Refund processed via Razorpay API. |

##### 4. E-Commerce Retail Order Lifecycle State Machine

| Current State | Permitted Action | Target State | Trigger Type | Required Preconditions |
| --- | --- | --- | --- | --- |
| `cart_created` | `initiate_checkout` | `payment_pending` | Customer | Order summary and shipping address confirmed. |
| `payment_pending` | `verify_payment` | `paid` | Webhook / System | Cryptographic payment signature valid. |
| `payment_pending` | `payment_failed` | `failed` | Payment Gateway | Card declined or transaction abandoned. |
| `paid` | `begin_fulfillment`| `processing` | Merchant / Warehouse | Inventory verified and allocated. |
| `processing` | `dispatch_order` | `shipped` | Logistics Courier | Tracking number attached to order. |
| `shipped` | `confirm_delivery` | `delivered` | Courier Webhook | Package delivered to recipient. |
| `paid` / `processing` | `cancel_order` | `refunded` | Customer / Admin | Order cancelled prior to dispatch. |

##### 5. Support & Grievance Ticket Lifecycle State Machine

| Current State | Permitted Action | Target State | Trigger Type | Required Preconditions |
| --- | --- | --- | --- | --- |
| `open` | `assign_agent` | `in_progress` | Support Staff | Admin or agent claims ticket for investigation. |
| `in_progress` | `resolve_ticket` | `resolved` | Support Staff | Remediation provided and communicated to user. |
| `resolved` | `reopen_ticket` | `in_progress` | Customer | User indicates issue remains unresolved. |
| `resolved` | `close_ticket` | `closed` | System / Admin | No further responses within 72 hours. |

---

## 3. Key Features

### Important Features & Unique Capabilities

#### 1. Mathematical & Algorithmic Formulation of the 8 Skin Metrics

The diagnostic engine in `app/ml/analysis_cv.py` calculates 8 physical skin metrics using a hybrid combination of convolutional neural networks and classical computer vision formulations:

* **Noise Attenuation & Retinex Lighting Normalization:**  
  Raw images undergo bilateral filtering to preserve edge gradients while removing camera sensor noise:
  $$I_{\text{clean}}(x, y) = \frac{1}{W_p} \sum_{q \in \Omega} I(q) \, g_s(\|p - q\|) \, g_r(|I(p) - I(q)|)$$
  Followed by Single-Scale Retinex (SSR) lighting correction to normalize uneven shadows and highlights:
  $$R(x, y) = \log(I(x, y)) - \log(I(x, y) * G(x, y))$$
  where $G(x, y)$ is a Gaussian kernel.

* **Metric 1: Acne Severity Index ($S_{\text{acne}}$):**  
  Combines DenseNet-201 probability ($P_{\text{cnn}}$) with CIELAB color-space K-Means clustering on the cheek regions. Clustering separates pixels into normal skin and erythematous (red) clusters. The red cluster ratio $r_{\text{red}}$ is evaluated above a baseline natural blush threshold of $0.10$ and smoothed using a sigmoid transfer function:
  $$S_{\text{kmeans}} = \min\left( \max(0.0, (r_{\text{red}} - 0.10) \times 2.5) \times \frac{1}{1 + e^{-2(\Delta a^* - 2.0)}}, \; 0.95 \right)$$
  The final score blends CNN and CV predictions:
  $$S_{\text{acne}} = \begin{cases} 0.70 \, P_{\text{cnn}} + 0.30 \, S_{\text{kmeans}} & \text{if } P_{\text{cnn}} > 0.60 \\ 0.30 \, P_{\text{cnn}} + 0.70 \, S_{\text{kmeans}} & \text{otherwise} \end{cases}$$
  *(When DenseNet is not loaded, $S_{\text{acne}} = S_{\text{kmeans}}$)*.

* **Metric 2: Oiliness Index ($S_{\text{oil}}$):**  
  Evaluates CLAHE-enhanced HSV Value-channel luminance contrast between the T-Zone and cheek regions:
  $$R_{\text{oil}} = \frac{\bar{V}_{\text{tzone}}}{\bar{V}_{\text{cheeks}}}$$
  $$S_{\text{cv}} = \text{clip}\left( (R_{\text{oil}} - 1.0) \times 2.5, \; 0.05, \; 0.95 \right)$$
  $$S_{\text{oil}} = \max\left( S_{\text{cv}}, \; P_{\text{cnn\_oily}} \right)$$

* **Metric 3: Texture Roughness ($S_{\text{texture}}$):**  
  Measures micro-roughness via the Shannon Information Entropy ($H$) of grayscale cheek pixel distributions:
  $$H = -\sum_{i=0}^{255} P(i) \log_2 P(i)$$
  $$S_{\text{texture}} = \text{clip}\left( \frac{H - 5.5}{2.0}, \; 0.10, \; 0.95 \right)$$

* **Metric 4: Hydration Level ($S_{\text{hyd}}$):**  
  Derived from cheek epidermal reflectance and normalized grayscale brightness:
  $$S_{\text{hyd}} = \text{clip}\left( \frac{\bar{I}_{\text{cheek}}}{255.0} \times 100, \; 30.0, \; 95.0 \right) \times \frac{1}{100.0}$$

* **Metric 5: Tone Evenness ($S_{\text{even}}$):**  
  Calculates the inverse standard deviation ($\sigma$) of cheek pixel intensity distributions:
  $$S_{\text{even}} = \text{clip}\left( 100.0 - (\sigma_{\text{cheek}} \times 2.0), \; 30.0, \; 95.0 \right) \times \frac{1}{100.0}$$

* **Metric 6: Barrier Health Index ($S_{\text{barrier}}$):**  
  Composite physical barrier integrity formulation:
  $$S_{\text{barrier}} = \left( (S_{\text{hyd}} \times 100 \times 0.60) + (S_{\text{even}} \times 100 \times 0.40) \right) \times \frac{1}{100.0}$$

* **Metric 7: Enlarged Pores Index ($S_{\text{pores}}$):**  
  Derived structural proxy metric calculated from micro-roughness:
  $$S_{\text{pores}} = \text{clip}\left( (S_{\text{texture}} \times 100) \times 0.85, \; 30.0, \; 90.0 \right) \times \frac{1}{100.0}$$

* **Metric 8: Elasticity Index ($S_{\text{elast}}$):**  
  Composite firmness formulation balancing hydration volume with surface tension:
  $$S_{\text{elast}} = \text{clip}\left( (S_{\text{hyd}} \times 100 \times 0.50) + (S_{\text{texture}} \times 100 \times 0.50), \; 40.0, \; 95.0 \right) \times \frac{1}{100.0}$$

---

#### 2. 468-Point Geometric Face Shape Classification Ratios

When host memory gates the EfficientNetV2-S neural network, the system computes facial ratios from MediaPipe 3D coordinates:

* **Facial Height-to-Width Ratio ($R_{\text{hw}}$):**  
  $$R_{\text{hw}} = \frac{\text{dist}(\text{pt}_{10}, \text{pt}_{152})}{\text{dist}(\text{pt}_{234}, \text{pt}_{454})}$$
  where $\text{pt}_{10}$ is the forehead top, $\text{pt}_{152}$ is the chin bottom, and $\text{pt}_{234}, \text{pt}_{454}$ are the zygomatic cheek arches.
* **Jaw-to-Cheek Ratio ($R_{\text{jc}}$):**  
  $$R_{\text{jc}} = \frac{\text{dist}(\text{pt}_{172}, \text{pt}_{397})}{\text{dist}(\text{pt}_{234}, \text{pt}_{454})}$$
* **Forehead-to-Cheek Ratio ($R_{\text{fc}}$):**  
  $$R_{\text{fc}} = \frac{\text{dist}(\text{pt}_{103}, \text{pt}_{332})}{\text{dist}(\text{pt}_{234}, \text{pt}_{454})}$$
* **Mandibular Jaw Angle ($\theta_{\text{jaw}}$):**  
  $$\theta_{\text{jaw}} = \arccos\left( \frac{\vec{BA} \cdot \vec{BC}}{\|\vec{BA}\| \|\vec{BC}\|} \right) \times \frac{180^\circ}{\pi}$$
  where $A = \text{pt}_{127}$, $B = \text{pt}_{172}$, and $C = \text{pt}_{152}$.

Decision boundaries map these continuous metrics into discrete classifications (*Oval, Round, Square, Heart, Diamond, Long, Pear, Triangle*).

---

#### 3. Heuristic Machine Learning No-Show Risk Model

The appointment no-show engine computes a risk probability score $S_{\text{noshow}} \in [0, 100]$:
$$S_{\text{noshow}} = \min\left( \sum_{i=1}^{5} W_i F_i, \; 100 \right)$$
where the feature indicators and penalty weights are:
* **$F_1$ (Client History):** $W_1 = 30$ if total completed appointments $C = 0$; $W_1 = 10$ if $1 \le C < 3$; $W_1 = 0$ if $C \ge 3$.
* **$F_2$ (Time Vulnerability):** $W_2 = 20$ if appointment hour $< 9\text{ AM}$ or $\ge 7\text{ PM}$.
* **$F_3$ (Day of Week):** $W_3 = 15$ if day is Monday or Friday.
* **$F_4$ (Cancellation Track Record):** $W_4 = 25$ if past cancellations $\ge 2$; $W_4 = 10$ if cancellations $= 1$.
* **$F_5$ (Impulsive Booking):** $W_5 = 10$ if $(\text{Date}_{\text{appt}} - \text{Date}_{\text{created}}) = 0\text{ days}$.

---

#### 4. Model Memory Guard Architecture

To eliminate out-of-memory crashes on memory-constrained hosting tiers, `model_memory_guard.py` enforces hardware checks before importing deep-learning frameworks:

```python
def has_sufficient_memory(min_gb: float = 1.0, label: str = "Model") -> bool:
    total_ram = get_total_ram_gb()     # Reads psutil + Linux /sys/fs/cgroup/memory.max
    available = get_available_ram_gb()
    if total_ram < min_gb:
        _log.warning(f"[{label}] Skipped: Host has {total_ram:.2f}GB < {min_gb:.2f}GB required.")
        return False
    return True
```
* **Deferred Import Gate:** PyTorch and TensorFlow are **never** imported at global application startup. They are imported only inside the loader function *after* `has_sufficient_memory()` validates that the host has sufficient headroom.
* **Container Cgroup Awareness:** Reads `/sys/fs/cgroup/memory/memory.limit_in_bytes` and `/sys/fs/cgroup/memory.max` to prevent over-reporting host RAM inside virtualized containers.

---

#### 5. Cryptographic Signed URL Biometric Protection

To satisfy global data privacy standards (GDPR / CCPA) regarding biometric facial scans, images are protected by HMAC-SHA256 tokens:
$$\text{Signature} = \text{HMAC-SHA256}\left( K_{\text{jwt}}, \; \text{filename} \parallel \text{exp} \right)$$
* Public static directory mounting is disabled for `/static/uploads/`.
* Any request to `/api/analyze/secure-image/{filename}` requires valid Unix timestamp expiration (`exp`) and hex signature (`sig`).
* Strict path traversal sanitization rejects requests containing `..`, `/`, or `\`.

---

#### 6. Dynamic Loyalty & Referral Engine

Loyalty wallets compute points according to dynamic tier rules:

| Tier | Minimum Lifetime Points | Earning Multiplier | VIP Benefits |
| --- | --- | --- | --- |
| **Bronze** | 0 | $1.0\times$ (1 pt per \$1 spent) | Standard rewards access |
| **Silver** | 1,000 | $1.25\times$ | Free monthly routine consultation |
| **Gold** | 5,000 | $1.50\times$ | Priority booking & 10% coupon stackability |
| **Platinum**| 15,000 | $2.0\times$ | Dedicated VIP support, free express shipping |

---

### Business Benefits

* **Unified End-to-End Beauty Ecosystem:**  
  Consolidates fragmented customer journeys into a single cohesive platform—from initial AI photo diagnostics and personalized product recommendations to appointment discovery, one-click routine purchasing, and social commerce.
* **Objective, Science-Backed Diagnostics Driving Consumer Trust:**  
  Replaces subjective counter advice with quantitative physical skin metrics, MediaPipe 3D face shape detection, and explainable AI rubrics, dramatically reducing return rates and increasing e-commerce conversion rates.
* **Turnkey SaaS Enablement for Independent Salons:**  
  Equips salon owners with modern enterprise tools: online booking calendars, atomic slot protection, staff commission tracking, daily attendance management, marketing automations, and AI-driven no-show risk reduction.
* **Significant Revenue Protection via Predictive No-Show Analytics:**  
  Identifies high-risk appointment slots in advance and automatically triggers targeted confirmations, protecting salon schedules and mitigating the $15\%\text{--}30\%$ industry-average revenue loss from unfulfilled appointments.
* **Zero-Crash Cloud Efficiency & Infrastructure Agility:**  
  The Model Memory Guard architecture ensures the entire application runs smoothly on affordable, low-RAM cloud hosting tiers without OOM failures, scaling gracefully to GPU-accelerated deep learning when hardware allows.
* **Enterprise Security & Compliance Readiness:**  
  Guarantees zero-trust protection over sensitive biometric facial data via HMAC-signed URLs, role-based access control, TOTP two-factor authentication, audit logging, and encrypted user credentials.

---

*(End of Reference Document)*
