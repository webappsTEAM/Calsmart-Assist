# CalSteel (by Caldim) — Project Description, Tech Stack & Credentials

> **Event:** PSG College Expo / Conference Showcase  
> **Tagline:** *From 2D Structural Blueprints to Complete 3D Models & BOM in Minutes.*

---

## 1. Project Description

**CalSteel** is an AI-powered structural steel takeoff, estimation, and 3D reconstruction platform developed by **Caldim**. It automates the end-to-end journey from raw **2D structural PDF blueprints** to **verified structural members, an engineering-validated Bill of Materials (BOM), and a connected 3D structural model (IFC export)** in just a few minutes.

### The Real-World Problem
In the structural steel industry, converting 2D construction drawings into a buildable 3D model and cost estimate is slow and error-prone:
- **Structural Engineers** spend hours cross-referencing dense 2D framing plans, grid lines, and member schedules.
- **3D Modelers / Detailers** manually place columns, beams, and braces one by one into 3D software.
- **Steel Estimators** manually measure lengths, look up AISC profiles, and calculate steel weights, bolts, and welds in spreadsheets.
- **High Cost of Errors:** One missed member or misread callout leads to inaccurate bids, material waste, and fabrication delays.

### How CalSteel Solves It
CalSteel combines **Computer Vision, YOLO object detection, OCR, and Structural Engineering rules** into a single interactive pipeline—cutting estimation and modeling time from **days down to minutes**, while keeping engineers in control with a visual review workspace.

---

## 2. End-to-End Project Pipeline

1. **Drawing Ingestion & Preprocessing** (`workers/ingest.py`, `api/v1/drawings.py`)
   - Uploads multi-page structural PDFs (up to 500 MB), renders page previews/thumbnails, handles sheet rotation, and separates active framing plan zones from title blocks, notes, and schedules.
2. **Multi-Modal AI & Computer Vision Extraction** (`main.py`, `workers/analyse.py`, `app/engineering/`)
   - **Text, Callouts & Profiles:** Extracts vector text or runs OCR (`EasyOCR` / `Tesseract`) and matches AISC steel shapes (`shapes.py`, `callouts_sheet_extractor.py`).
   - **Grid & Floor Registration:** Reconstructs structural grid lines and aligns pages across floor elevations (`grid_geometry_pass.py`, `grid_reconcile.py`, `gemini_grid_prompt.py`, `floors.py`).
   - **Columns:** Combines **Ultralytics YOLO** column detection (`yolo_column_detector.py` with `yolo11s.pt` / `yolo26n.pt`), HSS square/symbol classifiers, and column/base-plate schedule linking (`column_schedule.py`, `base_plate_schedule.py`, `plan_column_schedule_linker.py`).
   - **Beams, Joists & Walls:** Detects span lines, resolves leader callouts (`beam_leader_resolver.py`), filters boundaries (`beam_boundary_filter.py`), and handles unlabeled members/walls (`wall_extraction.py`).
   - **Braces & Connections:** Runs a 4-layer brace classifier (`brace_classifier.py`, `braces.py`) and parses shear/moment connections and welds (`connections.py`, `extended_shear_plate.py`, `moment_connections.py`, `local_weld_parser.py`).
3. **Interactive Takeoff & Review Workspace** (`frontend/`)
   - Displays detected members overlaid on the blueprint with hover tooltips, scale & T.O.S. controls, zoom/pan/ruler/crop tools, and quick member editing/undo.
4. **Engineering Build Engine & BOM Generation** (`workers/build.py`, `engineering/build.py`, `api/v1/bom.py`)
   - Applies engineering configurations (`config_router.py`), computes reactions (`reactions.py`), checks standards (`aws_standards_service.py`, `rag_service.py`), builds column/brace schedules (`schedulers.py`), and generates a complete **Bill of Materials (BOM)** with lengths, weights, and connection materials.
5. **3D Structural Reconstruction & Exports** (`api/v1/model.py`, `services/ifc_export.py`, `api/v1/exports.py`)
   - Snaps 2D floor plans into a unified **3D node-and-member structural model** rendered in **Three.js** and exports to **IFC**, Excel/BOM, and PDF reports.

---

## 3. Why CalSteel Is Different

| Tool Category | Limitation | CalSteel Advantage |
| :--- | :--- | :--- |
| **2D Takeoff Tools** *(Bluebeam, PlanSwift)* | Manual clicking & measuring only; no 3D | **Automated AI/CV detection + 3D model** |
| **3D BIM Software** *(Tekla, Revit)* | Requires manual rebuilding from 2D PDFs | **Builds 3D directly from 2D PDFs** |
| **Generic AI / OCR** | Reads text, but misses structural geometry | **Understands grids, schedules & steel rules** |

---

## 4. Tech Stack

### Frontend
- **Framework:** Next.js `^16.2.6` (App Router), React `^19.0.0`, TypeScript `5.9.3`
- **3D Visualization:** Three.js (`^0.185.1`, `@types/three`)
- **State & Data:** TanStack React Query (`^5.101.4`), TanStack React Table (`^8.21.3`), Zustand (`^5.0.14`), Zod (`^4.4.3`)
- **Auth Client:** `@supabase/supabase-js` (`^2.110.8`), `@supabase/ssr` (`^0.10.3`)
- **UI & Exports:** `lucide-react`, `sonner`, `jspdf` (`^4.2.1`), `jspdf-autotable` (`^5.0.8`)

### Backend & AI / Computer Vision
- **API & Server:** Python, FastAPI (`>=0.115.0`), Uvicorn (`>=0.30.0`), Pydantic v2 (`>=2.0.0`), `pydantic-settings`
- **AI / ML & Vision:** Ultralytics YOLO (`>=8.3.0` — `yolo11s.pt`, `yolo26n.pt`), OpenCV (`>=4.9.0`), Google Gemini API (`GEMINI_API_KEY`), EasyOCR (`>=1.7.0`), Pytesseract (`>=0.3.10`)
- **PDF, Geometry & Engineering:** PyMuPDF / `fitz` (`>=1.24.0`), `pdf2image`, Pillow, NumPy, SciPy, Shapely (`>=2.0.0`)
- **BIM & File Exports:** `ifcopenshell` (`>=0.9.0` for IFC), `openpyxl` (`>=3.1.0` for Excel BOM)

### Database, Auth, Storage & Async Jobs
- **Database & Auth:** Supabase (PostgreSQL with Row-Level Security + JWT Auth)
- **File Storage:** Configurable (`local`, `supabase` bucket, or Cloudflare `r2`)
- **Background Workers:** Asyncio background worker queue (optional `redis_url` support)

---

## 5. Access & Credentials

> **Security Note:** Live API keys and `.env` secrets are intentionally omitted from this shareable document. Fill in your dedicated **Expo Demo Account** details below before sharing externally.

### Demo Application Access
- **Web App URL:** `<ADD_DEPLOYED_OR_LOCAL_URL>` *(default local: `http://localhost:3000`)*
- **Backend API URL:** `<ADD_API_URL>` *(default local: `http://127.0.0.1:8000`)*
- **Demo Login Email:** `<ADD_EXPO_DEMO_EMAIL>`
- **Demo Password:** `<ADD_EXPO_DEMO_PASSWORD>`

### Required Environment Variables (for Self-Hosting / Local Setup)
Configure these in `calsteel/backend/.env`:
- `SUPABASE_URL` — Supabase project URL
- `SUPABASE_ANON_KEY` — Supabase public anon key
- `SUPABASE_SERVICE_ROLE_KEY` — Supabase service role key (backend only)
- `GEMINI_API_KEY` — Google Gemini API key for AI grid/extraction prompts
- `STORAGE_BACKEND` — `local` | `supabase` | `r2` *(plus `R2_*` keys if using Cloudflare R2)*
- `REDIS_URL` — Optional (falls back to in-process asyncio worker queue if empty)
