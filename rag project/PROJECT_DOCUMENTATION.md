# Caldim Steel Estimation System — Technical Overview, Modules & Credentials

**Generated:** December 7, 2026  
**Workspace:** `steel-estimation-client` (Frontend) & `steel-estimation-backend` (Backend)

---

## 1. Detailed Tech Stack

### 1.1 Frontend (`client/`)
| Category | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | React (`react`, `react-dom`) | `^18.3.1` | Component-based SPA UI |
| **Build Tooling** | Create React App (`react-scripts`) | `5.0.1` | Webpack bundling, dev server, ESLint |
| **Routing** | `react-router-dom` | `^6.28.0` | Client-side routing with `React.lazy` code-splitting |
| **UI Component Libraries** | `@mui/material`, `@mui/icons-material` | `^7.3.6` | Material UI components and icons |
| | `@emotion/react`, `@emotion/styled` | `^11.14.0` / `^11.14.1` | CSS-in-JS styling engine for MUI |
| **CSS & Utility Styling** | `tailwindcss`, `postcss`, `autoprefixer` | `^3.3.3` / `^8.4.32` / `^10.4.16` | Utility-first CSS styling |
| **Icons & Animation** | `lucide-react`, `framer-motion` | `^0.294.0` / `^12.38.0` | Vector icons and UI animations |
| **3D Visualization** | `three`, `@react-three/fiber`, `@react-three/drei`, `three-mesh-bvh` | `^0.181.2` / `^8.0.0` / `^9.0.0` / `0.5.24` | Interactive 3D stair, landing, and structural steel models |
| **Charts & Data Viz** | `recharts` | `^3.6.0` | Dashboard & report analytics charts |
| **HTTP & Validation** | `axios`, `ajv` | `^1.13.2` / `^8.17.1` | API communication and JSON schema validation |
| **Document Export** | `jspdf`, `jspdf-autotable` | `^4.2.1` / `^5.0.7` | Client-side PDF estimate & report generation |
| | `exceljs`, `xlsx`, `file-saver` | `^4.4.0` / `^0.18.5` / `^2.0.5` | Excel workbook import/export |
| **Notifications & Dates** | `react-hot-toast`, `react-toastify`, `date-fns` | `^2.6.0` / `^11.0.5` / `^2.30.0` | Toast notifications and date formatting |

### 1.2 Backend (`server/`)
| Category | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime & Framework** | Node.js, `express` | `v24.11.1` / `^4.18.2` | REST API server (`server/server.js`) |
| **Primary Database** | Microsoft SQL Server (`mssql`) | `^12.2.0` | Primary relational database (`MISC_DB`) |
| **Secondary / Legacy DBs** | `mongoose` (MongoDB), `mysql2` (MySQL) | `^7.0.3` / `^3.20.0` | Optional MongoDB for Customer Master; MySQL disabled in `.env` |
| **Authentication & Crypto** | `jsonwebtoken`, `bcryptjs`, `crypto-js` | `^9.0.0` / `^2.4.3` / `^4.1.1` | JWT auth (`7d`), password hashing, data encryption |
| **Security Middleware** | `helmet`, `cors`, `express-rate-limit`, `hpp`, `xss-clean`, `express-mongo-sanitize`, `express-validator` | `^7.0.0`, `^2.8.5`, `^6.10.0`, `^0.2.3`, `^0.1.4`, `^2.2.0`, `^7.0.1` | CSP headers, CORS whitelist, rate limiting, XSS/HPP/injection protection |
| **Excel & File Uploads** | `multer`, `exceljs`, `xlsx` | `^1.4.5-lts.1` / `^4.3.0` / `^0.18.5` | Secure file uploads and Excel pricing ingestion |
| **Logging & Scheduling** | `winston`, `morgan`, `node-cron`, `compression`, `dotenv` | `^3.19.0`, `^1.10.0`, `^4.2.1`, `^1.7.4`, `^16.0.3` | Structured logging, HTTP logs, overdue cron jobs, env config |

---

## 2. Important Modules & Explanations

### 2.1 Backend Modules (`server/src/`)

1. **Server Entry & Security Gateway (`server/server.js`)**
   - Bootstraps the Express server on port `5000`, creates required storage directories (`secure_uploads`, `logs`, `templates`, `backups`, `uploads/attachments`), loads system configurations, and initializes cron jobs.
   - Enforces Helmet CSP headers, dynamic CORS, XSS/HPP sanitization, API/Auth rate limiters, Morgan + Winston request logging, global error handling, and graceful shutdown.

2. **Authentication & Access Control (`controllers/authController.js`, `routes/authRoutes.js`, `middleware/auth.js`, `middleware/adminCheck.js`)**
   - Handles user registration (with automatic 30-day free trial provisioning), login, password hashing via `bcryptjs` (12 rounds), and JWT issuance (`7d` expiry).
   - `middleware/auth.js` validates `Bearer` tokens, loads the user from MSSQL `users`, and attaches `req.user`, `req.userId`, and `req.userRole`.

3. **Stair & Railing Calculation Engine (`services/calculation/StairCalculationService.js`, `StairFlightCalculationService.js`, `stairGeometry.service.js`, `routes/calculationRoutes.js`)**
   - Exposed via `/api/calculate/full`, `/api/calculate/stair-flight`, and `/api/calculate/stair-flight-full` (plus `/api/mysql` alias).
   - Computes stair geometry (risers, rise/run, slope, angle, code compliance), stringer linear footage & steel weights (including scrap), stair pans & grating, guardrail/wall-rail linear footage, galvanized labor benchmarks (`GALVANIZED_LABOR_MASTER`), mounting charges, shop/field man-hours, and tax/totals into the `systemCalc` object.

4. **Project & Estimation Management (`routes/projects.js`, `routes/estimations.js`, `controllers/estimation.controller.js`, `repositories/estimation.repository.js`, `services/EstimationStatusService.js`, `services/StatusEngine.js`)**
   - Manages CRUD operations for projects and versioned estimates (`estimates`, `takeoff_items`).
   - Supports workflow status transitions (`assign`, `start`, `review`, `submit`), project timeline tracking, estimation duplication, and uniform status indicator computation (`Due`, `Lapsed`, `Submitted`).

5. **Dashboard, Calendar & Scheduled Jobs (`services/DashboardService.js`, `services/CalendarService.js`, `jobs/overdue.job.js`, `utils/cron.js`)**
   - `DashboardService` aggregates project counts (`received`, `due`, `lapsed`, `submitted`) and sorts the 10 most recent projects.
   - `node-cron` runs background schedules (e.g., `overdue.job.js`) to flag overdue estimations.

6. **Pricing, System Configuration & Excel Ingestion (`routes/priceRoutes.js`, `routes/adminRoutes.js`, `routes/excelRoutes.js`, `services/excelService.js`, `utils/configManager.js`, `utils/excelLookup.js`)**
   - `priceRoutes.js` serves company-scoped steel/labor pricing (`pricing` table).
   - `adminRoutes.js` exposes `GET/PUT /api/admin/config` for global rates (`steel_price_per_lb`, `shop_hourly_rate`, `field_hourly_rate`, `tax_rate`, `galvanize_rate`, `powder_coat_rate`, `mounting_embedded_rate`, `mounting_anchored_rate`, `anchor_bolt_rate`, `por_rok_anchor_rate`, `company_logo`).
   - `excelService.js` securely parses uploaded `.xlsx/.xls/.csv` files (ignoring macros and ActiveX), validates pricing sheets, encrypts sensitive data, and updates database rates.

7. **Customers, Dictionary, Notes & Attachments (`routes/customer.routes.js`, `routes/dictionary.js`, `routes/notes.js`, `routes/attachments.js`, `middleware/upload.js`, `middleware/attachmentUpload.js`)**
   - Provides Customer Master endpoints, steel section/lookup dictionary queries, project sticky notes CRUD, and secure file attachment uploads stored under `uploads/attachments`.

8. **Engineering & Utility Helpers (`utils/aiscCalculator.js`, `utils/imperialConverter.js`, `utils/validator.js`, `utils/logger.js`)**
   - Implements AISC structural calculations, imperial feet-inches-fraction parsing, payload validation, and Winston file/console logging.

---

### 2.2 Frontend Modules (`client/src/`)

1. **Routing, Layouts & Auth Context (`App.jsx`, `routes/AppRoutes.jsx`, `layouts/MainLayout.jsx`, `contexts/AuthContext.jsx`, `contexts/EstimationContext.jsx`, `components/auth/Login.jsx`, `Register.jsx`, `components/common/PrivateRoute.jsx`)**
   - Uses `React.lazy()` and `Suspense` for route-level code-splitting (reducing initial bundle size by ~40%).
   - Wraps authenticated pages in `PrivateRoute` + `MainLayout` and manages JWT session state and active estimation state.

2. **Dashboard & Management Pages (`pages/Dashboard/Dashboard.jsx`, `pages/Estimations/EstimationList.jsx`, `EstimationDetail.jsx`, `pages/Customers/CustomerDashboard.jsx`, `pages/Calendar/Calendar.jsx`, `pages/Reports/Reports.jsx`, `pages/Settings/PricingSettings.jsx`)**
   - **Dashboard**: Displays KPI summary cards, Recharts visualizations, and recent projects.
   - **EstimationList & EstimationDetail**: Searchable/filterable project list, detailed project metadata, status workflow, and `ProjectHistory.jsx`.
   - **CustomerDashboard, Calendar & Reports**: Customer master UI, deadline calendar, and analytical reports.
   - **PricingSettings**: Admin UI to configure global steel, labor, tax, and finish rates.

3. **Stair, Landing & Railing Configurator (`modules/Stair/StairConfig.jsx`, `StairFlight.jsx`, `modules/Landing/LandingConfig.jsx`, `modules/Rail/RailConfig.jsx`, `components/estimation/tabs/GuardRailTable.jsx`, `WallGrabRailTable.jsx`, `components/common/EstimationPreviewCard.jsx`, `modules/Stair/PricingOverridesModal.jsx`)**
   - Core estimation workspace where users configure multi-flight stairs, landings/platforms, guardrails, and wall grab rails.
   - `StairConfig.jsx` triggers live backend calculations via `services/estimationService.js` (`calculateFull`) and displays real-time steel weights, shop/field hours, and costs in `EstimationPreviewCard.jsx`.

4. **3D Structural Visualization (`components/3d/Scene.jsx`, `StructuralScene.jsx`, `StairModel.jsx`, `LandingModel.jsx`, `BridgeModel.jsx`, `StructuralModel.jsx`)**
   - Renders interactive 3D previews of configured stairs, landings, and structural steel assemblies using Three.js, `@react-three/fiber`, and `@react-three/drei`.

5. **Calculators, Productivity Tools & Export (`modules/Stair/components/CaldimCalculates.jsx`, `JobberCalculatorModal.jsx`, `JobberCalculatorPlus.jsx`, `ToolsDock.jsx`, `StickyNote.jsx`, `AttachmentViewer.jsx`, `SFEEstimateReport.jsx`, `services/exportService.js`, `utils/imperialConverter.js`)**
   - Provides imperial/architectural construction calculators, a floating tools dock, project sticky notes, attachment previews, and formatted PDF/Excel export (`jsPDF` + `ExcelJS`).

---

## 3. Project Credentials & Environment Configuration

> **Note:** The values below are sourced directly from `server/.env`, `client/.env`, and `server/scripts/seed_dummy_data.js` in the repository.

### 3.1 Application URLs & Ports
| Service | Variable | Value |
| :--- | :--- | :--- |
| **Backend API** | `PORT` (`server/.env`) | `5000` (`http://localhost:5000`) |
| **Frontend App** | `FRONTEND_URL` (`server/.env`) | `http://localhost:3000` (`http://localhost:3000`) |
| **Client API Base** | `REACT_APP_API_URL` (`client/.env`) | `http://localhost:5000` |
| **Environment** | `NODE_ENV` (`server/.env`) | `development` |

### 3.2 Database Credentials (`server/.env`)
| Database | Status | Key | Value |
| :--- | :--- | :--- | :--- |
| **MSSQL (Primary)** | Active | `MSSQL_SERVER` | `localhost` |
| | | `MSSQL_PORT` | `1433` |
| | | `MSSQL_DATABASE` | `MISC_DB` |
| | | `MSSQL_USER` | `sa` |
| | | `MSSQL_PASSWORD` | `Ranihams#204` |
| | | `MSSQL_TRUST_SERVER_CERTIFICATE` | `true` |
| **MongoDB** | Optional / Fallback | `MONGODB_URI` | `mongodb://localhost:27017/steel_estimation_secure` |
| **MySQL** | Disabled (commented) | `MYSQL_HOST` / `USER` / `PASSWORD` / `DATABASE` | `127.0.0.1` / `root` / *(empty)* / `MISC_DB` |

### 3.3 Security & Token Secrets (`server/.env`)
| Key | Value |
| :--- | :--- |
| `JWT_SECRET` | `your_very_long_and_complex_jwt_secret_minimum_32_chars` |
| `JWT_EXPIRES_IN` | `7d` |
| `ENCRYPTION_KEY` | `32_byte_encryption_key_for_data_123456` |
| `EXCEL_SALT` | `your_excel_processing_salt` |

### 3.4 Application / Seed User Credentials
| Account Type | Email / ID | Password / Notes | Source |
| :--- | :--- | :--- | :--- |
| **Admin Config** | `admin@steelestimate.com` | `ADMIN_PASSWORD_HASH=bcrypt_hash_here` *(placeholder in `.env`; no plaintext password stored)* | `server/.env` |
| **Seeded Admin User** | `vigneshgovardhan5163@gmail.com` (`SEED_USER_ID = 3`) | Password is stored hashed in MSSQL `users` table (not in repo). | `server/scripts/seed_dummy_data.js` |
| **New User Registration** | Any valid email + company | Register via UI (`/login` → Register) or `POST /api/auth/register` for a 30-day trial account. | `server/src/controllers/authController.js` |
