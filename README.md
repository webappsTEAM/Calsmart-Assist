# CALDIM IntelliSolve AI

> **Autonomous Industrial Business Consulting & Customer Engagement Platform**  
> Primary Milestone: **PSG Alumni Expo 2026** (Coimbatore)  
> Long-Term Objective: Permanent CALDIM AI Business Advisory System  

---

## Executive Summary

**CALDIM IntelliSolve AI** is an enterprise-grade AI consultation platform developed for CALDIM Engineering. It powers an interactive exhibition kiosk experience at the PSG Alumni Expo 2026 and provides permanent online business consulting capabilities.

The platform operates in two synchronized modes:
1. **Mode A — Automatic Product Showcase (Idle / Kiosk):** Unattended full-screen display of CALDIM products (CAL Logistics 3D Warehouse Twin, CALems Enterprise Suite, CALTIMS, CALTRACK, CALBUY, Texora AI), verified capabilities, and client references. Fully browsable without registration.
2. **Mode B — Active AI Consultation:** Multi-turn diagnostic advisor powered by Google Gemini 3.8 Flash, grounded strictly in verified CALDIM product blueprints and RAG knowledge chunks. Features interactive workflow diagrams, Recharts financial cost/ROI comparisons, structured executive proposals, and Zoho SMTP delivery.

---

## Key Features & Deliverables

- **5-Day Expo Continuity:** Visitors returning across any of the 5 expo days can verify their identity via OTP and resume their previous consultation topic with zero context loss. Accurately tracked as **1 Unique Visitor** with multiple visits.
- **Strict Grounding & Product Suitability:** Classifies product fit into *Direct Fit*, *Fit with Customization*, *Partial Fit*, *Planned Capability*, or *No Appropriate Fit*. Never invents features or customer claims.
- **Interactive Visuals:** Visual pipeline renderer for flowcharts, system architectures, and Recharts cost & ROI comparisons.
- **Executive Proposal Generator:** Generates professional solution roadmaps and downloadable PDFs using ReportLab.
- **Consented Zoho SMTP Dispatch:** Directly connected to official company credentials (`support@caldimengg.in`) with idempotency keys preventing duplicate emails.
- **Staff Command Center & Analytics:** Real-time visitor counts, daily visits, returning visitor ratios, industry breakdown charts, lead priority toggles, and instant CSV/Excel export.
- **Kiosk Privacy & Auto-Reset:** 60-second inactivity detection with gentle countdown before safely clearing personal data and returning to the public showcase. Emergency manual reset button in navigation.

---

## Tech Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite, TypeScript, Tailwind CSS, Framer Motion, Recharts, Lucide Icons |
| **Backend** | Python 3.12, Django 5.x, Django REST Framework, ReportLab, OpenPyXL, PyPDF |
| **AI Engine** | Google Gemini 3.8 Flash via `google-genai` SDK + RAG Grounding Engine |
| **Email** | CALDIM Official Zoho SMTP (`smtp.zoho.com:587`) |
| **Storage** | SQLite / PostgreSQL + pgvector compatible |
| **Deployment** | Docker & Docker Compose with Nginx reverse proxy |

---

## Quick Start

### 1. Backend
```bash
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_caldim_data
python manage.py runserver 0.0.0.0:8000
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```

### 3. Run Automated Tests
```bash
cd backend
.\venv\Scripts\python manage.py test apps.core
```

---

## Documentation
- Detailed Developer Setup & Runbook: `docs/developer_setup_and_operator_runbook.md`
- Implementation Plan Artifact: `CALDIM_IntelliSolve_Implementation_Plan.md`
- Knowledge Base Sources: `callogisitic.txt` and `EMS.txt`

