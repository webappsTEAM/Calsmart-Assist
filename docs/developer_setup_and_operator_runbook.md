# CALDIM IntelliSolve AI — Developer Setup & Operator Runbook

**Primary Event:** PSG Alumni Expo 2026  
**Hardware:** Laptop / Desktop with Exhibition Touch Monitor  
**Tech Stack:** React 18+ / TypeScript / Tailwind CSS + Django 5.x / DRF + Google Gemini 3.8 Flash + Zoho SMTP  

---

## 1. Quick Start & Developer Setup

### Prerequisites
- Python 3.12+
- Node.js v20+ / npm v10+

### Step 1: Backend Setup
```bash
cd backend
# Create virtual environment if not created
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run migrations & seed data
python manage.py migrate
python manage.py seed_caldim_data

# Start backend server (:8000)
python manage.py runserver 0.0.0.0:8000
```

### Step 2: Frontend Setup
```bash
cd frontend
npm install
npm run dev
# Running on http://localhost:5173
```

### Step 3: Run Automated Test Suite
```bash
cd backend
.\venv\Scripts\python manage.py test apps.core
```

---

## 2. Kiosk Operating Modes

### Mode A: Automatic Product Showcase (Idle Mode)
- **Purpose:** When unattended, the display rotates CALDIM company highlights, 3D Warehouse Digital Twin previews, verified capabilities, and approved client references.
- **Access:** Completely public. Visitors can explore product specifications, capabilities, and demo previews without registering.
- **Calls to Action (CTAs):**
  - **"Ask CALDIM AI (Start Consultation)"**: Opens the mandatory onboarding modal.
  - **"Continue My Previous Visit"**: For visitors returning on Days 2, 3, 4, or 5.

### Mode B: Active AI Consultation
- **Onboarding:** Requires Full Name, Company, Industry, Designation, Mobile, and Email.
- **Verification:** Sends a 6-digit OTP code to the mobile number (or universal test PIN `123456` in demonstration mode).
- **Consents:** Explicitly captures data storage consent (for 5-day continuity) and email delivery consent.
- **Multi-Turn Discovery:** Progressively analyzes operational friction, root causes, and scale before recommending a solution.
- **Visuals:** Renders interactive workflow flowcharts and Recharts cost & ROI comparison charts.
- **Proposals & Email:** Visitors can view an Executive Proposal, download a password-protected PDF, and trigger automated delivery via official CALDIM Zoho SMTP (`support@caldimengg.in`).

---

## 3. Returning Visitors & 5-Day Continuity

1. A visitor approaches the kiosk on Day 2 (or any subsequent expo day) and clicks **"Continue My Previous Visit"**.
2. They enter their registered mobile number or email address.
3. System verifies their identity via OTP (`123456` in demo mode).
4. System links their new visit to the existing canonical visitor record, incrementing the total visits count while preserving **Unique Visitors = 1**.
5. The AI greets them with a personalized, context-aware message based on their actual prior discussion topic.

---

## 4. Kiosk Operator Runbook & Privacy Security

### Inactivity Reset Behavior
- **60 Seconds:** If the visitor walks away, a gentle countdown prompt appears ("Still with us? Resetting in 15s...").
- **75 Seconds:** If no touch or key event occurs, the session terminates, all private inputs are cleared from memory, and the display safely returns to Mode A (Generic Product Showcase).
- **Manual Reset:** Operators can click the red **"Reset Kiosk"** button in the top navigation bar at any time to immediately wipe the screen between visitors.

### Network Outage / Gemini Fallback
- The application includes an integrated **deterministic grounded consultation engine**. If venue Wi-Fi drops or Gemini API encounters a latency spike, the platform gracefully switches to local grounded consulting without crashing or showing technical errors to visitors.

---

## 5. Staff Command Center & Lead Operations

- Navigate to the **"Staff Command Center"** tab in the navigation bar.
- **Key Metrics Available:**
  - Total Unique Visitors (deduplicated)
  - Total Multi-Day Visits & Returning Visitor Counts
  - Completed Consultations & Built Proposals
  - Successful Zoho SMTP Dispatches
  - Industry Breakdown & Most Demanded Solutions
- **Exporting Data:** Click **"Export All Leads (CSV/Excel)"** to immediately download a full report of all visitors, company details, contact info, and recommended solutions.

---

## 6. Backups & Disaster Recovery

### Create a Database Backup
```bash
python scripts/backup_db.py
# Saves timestamped copy to backups/caldim_db_backup_YYYYMMDD_HHMMSS.sqlite3
```

### Restore from Backup
```bash
python scripts/restore_db.py <backup_filename>
```

