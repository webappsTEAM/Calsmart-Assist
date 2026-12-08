# CAL Logistics — Integrated Warehouse Management System (WMS)
## Project Overview, Tech Stack, Modules & Credentials

---

## 1. Technology Stack

### Frontend
- **Framework:** React `18.3.1` + TypeScript
- **Build Tool:** Vite (`@vitejs/plugin-react` `4.3.1`) — base path `/calwms/`
- **Styling:** Tailwind CSS `3.4.11` + PostCSS + Autoprefixer
- **Routing:** React Router DOM `6.26.1`
- **State & Data Fetching:** TanStack React Query `5.56.2`, Zustand `5.0.0`, Axios `1.7.7`
- **3D Digital Twin & Charts:** Three.js `0.187.0` (`@types/three`), SVG Isometric 3D Visualizer, Recharts `2.12.7`, Lucide React `0.441.0`
- **Testing:** Vitest, Testing Library (`@testing-library/react`, `@testing-library/jest-dom`)

### Backend
- **Framework:** NestJS `10.4.0` + TypeScript (Node.js / Express)
- **ORM & Database:** TypeORM (`@nestjs/typeorm` `10.0.2`) + PostgreSQL (`pg` `8.12.0`)
- **Authentication & Security:** Passport + JWT (`@nestjs/jwt` `10.2.0`, `passport-jwt`), `bcryptjs`, Helmet `8.0.0`, `@nestjs/throttler` `6.2.1`, `class-validator` / `class-transformer`
- **API Docs & Real-Time:** Swagger (`@nestjs/swagger` `7.4.0`), Socket.IO (`@nestjs/platform-socket.io`), KafkaJS `2.2.4`, Redis `4.7.0` (`@nestjs/cache-manager`)
- **File Storage:** AWS S3 SDK (`@aws-sdk/client-s3`, `@aws-sdk/s3-request-presigner`)
- **Testing:** Jest

### Deployment & Infrastructure
- **CI/CD:** GitHub Actions (`.github/workflows/deploy.yml`) deploying to VPS on push to `main` via SSH (`deploy/update.sh`)
- **Process Manager:** PM2 (`calwms-backend` on port `3010`, `calwms-frontend` on port `4100`)
- **Reverse Proxy & DB:** Nginx (`/calwms/` & `/api/v1`), Docker Compose PostgreSQL (port `5435` on VPS)

---

## 2. Important Modules & Explanations

1. **Dashboard & 3D Digital Twin (`DashboardPage`, `WarehouseDigitalTwin3D`, `PickPathGuiderTab`)**
   - Live facility overview with an interactive 3D warehouse twin (zones, segregated storage sections, racks, bins, staging bays, dock doors), operations overview, and **Operator Pick Path Guider** showing active picking tasks with bright blinking bin targets and shortest pick paths.

2. **Warehouse & Location Master (`WarehouseMasterPage`, `WarehouseModule`)**
   - Multi-facility setup wizard (All-in-One Studio): Facility details, Storage Types/Zones, Storage Sections, Storage Bins (Rack Generator & Single Bin), Picking Areas, Dock Doors, Staging Areas (Inbound/Outbound), Initial Quant placement, and 3D layout configuration.

3. **Product & Material Master (`ProductMasterPage`, `ProductsModule`)**
   - Centralized SKU catalog with multi-facility assignment (`warehouseIds`), physical dimensions & weight, Inventory Control flags (Batch, Lot, Serial, Expiry, QC), Storage Rules (Ambient, Cold Chain, Frozen, Dry, Hazmat), and Packaging/UOM conversions.

4. **Customer Onboarding & Business Partners (`CustomersPage`, `CustomersModule`)**
   - Manages Customers, Consignors (pickup origins), Consignees (delivery destinations), KYC documents, GST/PAN verification, and facility mappings.

5. **Inbound & Receiving (`InboundMasterPage`, `InboundModule`)**
   - End-to-end inbound workflow: Inbound Receipts, Gate Entry & Dock Assignment, Physical Receiving & QC inspection, Discrepancy management, and GRN posting.

6. **Putaway Management & Quality Inspection (`PutawayMasterPage`, `QualityMasterPage`)**
   - Directs received stock to optimal storage bins and enforces inbound QC hold/quarantine/release workflows.

7. **Inventory Management & Handling Units (`InventoryMasterPage`, `HandlingUnitsPage`, `InventoryModule`)**
   - Tracks physical on-hand, available-to-promise (ATP), reserved, allocated, QC hold, quarantine, and damaged quantities per bin/batch/lot, with inter-bin transfers, cycle counts, adjustments, handling unit (pallet/carton) tracking, and full transaction ledger.

8. **Order Management (`OrdersPage`, `OrdersModule`)**
   - Creates and manages Customer Sales Orders, filtering SKUs from Finished Goods zones of the selected facility, with item quantities, UOMs, and fulfillment tracking.

9. **Inline Order Transfer (`InlineOrderTransferPage`, `InlineTransfersModule`)**
   - Manages production material requests for both **Within Warehouse / Facility** (manual Production Area, Line, Location) and **Warehouse-to-Warehouse** transfers. Supports live stock availability checks, transactional stock reservation, automatic Warehouse Execution picking task generation, W2W dispatch (`IN_TRANSIT`), partial/full receipt confirmation, cancellation with reservation release, and full audit trail.

10. **Outbound Picking & Warehouse Task Execution (`OutboundMasterPage`, `WarehouseExecutionPage`, `ExecutionModule`)**
    - Generates and assigns picking/internal-transfer tasks (`TSK-...`) to warehouse operators, tracks task start/scan/completion, and updates inventory.

11. **Packing & Staging (`PackingAndStagingPage`)**
    - Manages packing workstations, packing work orders, handling unit packing, and inbound/outbound staging area reconciliation.

12. **Dock & Yard Management & Gate Operations (`DockAndYardPage`, `GateOperationsPage`)**
    - Controls dock door scheduling, yard queue management, vehicle check-in/check-out, and outbound gate pass clearance.

13. **Fleet, Dispatch, Routes & Shipments (`Vehicles`, `Drivers`, `DispatchPage`, `RouteManagementPage`, `ShipmentsPage`)**
    - Manages vehicles and drivers, generates Dispatch Gate Passes (for both Customer Orders and Warehouse-to-Warehouse Inline Transfers with auto-filled source/destination warehouse pickup & drop locations), AI route insights, and shipment tracking.

14. **Logistics Marketplace (`LogisticsTruckPage`)**
    - Multi-role freight spot bidding and live GPS tracking across Shipper, Transporter, and Driver portals.

15. **User Access, Roles & Platform Foundation (`UserAccessPage`, `PlatformFoundationPage`)**
    - Role-based access control (RBAC), module permissions, multi-tenant company management, and audit logs.

---

## 3. Project Credentials

### Application Login Credentials (Seeded in `users.service.ts`)
| Role | Email / Username | Password |
|---|---|---|
| **Super Admin** | `superadmin@callogistics.com` (username: `superadmin`) | `SuperAdmin@123` |
| **Company Admin** | `admin@callogistics.com` | `Admin@123` |
| **Transporter Portal** | `transporter@callogistics.com` | `Transporter@123` |

---

## 4. VPS Deployment Details

| Setting | Value |
|---|---|
| **Live URL** | `https://caldimproducts.com/calwms/` |
| **VPS Host IP** | `187.127.135.34` |
| **SSH Port** | `22` |
| **VPS User (observed in deploy session)** | `caldim` |
| **VPS Password / SSH Secret** | Stored in GitHub Repository Secrets (`VPS_HOST`, `VPS_USER`, `VPS_PASSWORD`) — not stored in plaintext in the codebase |
| **Deploy Path** | `/var/www/calwms` |
| **Backend PM2 Process** | `calwms-backend` (Port `3010`) |
| **Frontend PM2 Process** | `calwms-frontend` (Port `4100`) |
| **PostgreSQL Port (VPS Docker)** | `5435` |

