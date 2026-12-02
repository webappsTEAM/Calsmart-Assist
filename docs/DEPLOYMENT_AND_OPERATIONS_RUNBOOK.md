# CALDIM IntelliSolve AI — Production Deployment & Operator Runbook

## 1. System Architecture & Topology

CALDIM IntelliSolve AI (`Calsmart-Assist`) is an enterprise-grade AI consultation, RAG orchestration, and visitor continuity platform.

```
                         [ Internet / Visitors / Staff ]
                                       │
                                       ▼ HTTPS (Port 443 / 80)
                     ┌───────────────────────────────────┐
                     │          Nginx Reverse Proxy       │
                     │  - Client Max Body: 30MB          │
                     │  - Security Headers (HSTS, CSP)   │
                     │  - Gzip Compression & Static Cache│
                     └─────────────────┬─────────────────┘
                                       │
            ┌──────────────────────────┴──────────────────────────┐
            ▼ /                                                   ▼ /api/ & /media/
┌──────────────────────────────┐                       ┌──────────────────────────────┐
│        Frontend SPA          │                       │     Backend Django WSGI      │
│   (Vite + React 18 + TS)     │                       │     (Gunicorn 3 Workers)     │
│   - Visual Solution Cards    │                       │   - Visitor Session Auth     │
│   - Multi-Tab Diagram Engine │                       │   - Strict FIFO Queue        │
│   - Command Center (8 Mods)  │                       │   - Intent Classification    │
└──────────────────────────────┘                       │   - RAG & Claim Validation   │
                                                       └──────────────┬───────────────┘
                                                                      │
                              ┌───────────────────────────────────────┴──────────────────────────────┐
                              ▼                                       ▼                              ▼
                 ┌─────────────────────────┐             ┌─────────────────────────┐    ┌─────────────────────────┐
                 │   PostgreSQL 16 Engine  │             │      Redis 7 Store      │    │    External Services    │
                 │   - Persistent Volume   │             │   - Message Queue       │    │  - Google Gemini 1.5/2.5│
                 │   - Healthcheck Probes  │             │   - Healthcheck Probes  │    │  - SMTP Email Service   │
                 └─────────────────────────┘             └─────────────────────────┘    └─────────────────────────┘
```

---

## 2. Environment Configuration

### Mandatory Secrets
Production requires copying `.env.production.example` to `.env` or `backend/.env`.

| Parameter | Description | Production Rule |
| :--- | :--- | :--- |
| `SECRET_KEY` | Django cryptographic signing key | Unique, 50+ random characters. Never use default. |
| `DEBUG` | Django debug mode | **MUST be `False`**. |
| `ALLOWED_HOSTS` | Whitelisted host headers | Domain names and reverse proxy hostnames only. |
| `CORS_ALLOWED_ORIGINS` | Permitted frontend origins | Restrict strictly to authorized frontend domains. |
| `DATABASE_URL` | PostgreSQL connection string | `postgres://caldim_user:PASSWORD@db:5432/caldim_db` |
| `REDIS_URL` | Redis connection string | `redis://redis:6379/0` |
| `GEMINI_API_KEY` | Google Gemini API key | Production Google Cloud Service / API key. |
| `STAFF_API_KEY` | Optional service token (disabled by default) | Keep empty in production unless strictly needed; interactive staff use individual login tokens. |
| `BACKGROUND_WORKER_MODE` | Chat queue & transcript job runner mode | **`external`** in production with `worker` service running. |
| `OTP_SMS_PROVIDER` | Mobile SMS OTP gateway mode | `disabled` (Email OTP enforced) or `webhook` with `OTP_SMS_WEBHOOK_URL`. |
| `EXTERNAL_RESEARCH_PROVIDER` | Live web research adapter | `disabled` unless an authorized search integration is enabled. |
| `SESSION_COOKIE_SECURE`| Cookie transmission over HTTPS only | **`True`** |
| `CSRF_COOKIE_SECURE` | CSRF cookie over HTTPS only | **`True`** |

---

## 3. Production Deployment with Docker Compose

### Prerequisites
- Docker Engine 24.0+ and Docker Compose v2.20+
- Minimum 4GB RAM, 2 vCPUs, 20GB SSD storage

### Step 1: Clone Repository and Configure Environment
```bash
git clone https://github.com/caldim/calsmart-assist.git /opt/calsmart-assist
cd /opt/calsmart-assist

cp .env.production.example backend/.env
# Edit backend/.env and insert secure production credentials:
nano backend/.env
```

### Step 2: Build and Start Services
```bash
docker compose build --pull
docker compose up -d
```

### Step 3: Verify Container Health
```bash
docker compose ps
```
All containers (`caldim_db`, `caldim_redis`, `caldim_backend`, `caldim_worker`, `caldim_frontend`) must report healthy/running status.

### Step 4: Bootstrap Initial Staff Admin User
```bash
docker compose exec backend python manage.py seed_staff_user --username admin --role admin --email ops@caldimengg.in --full-name "CALDIM Ops Admin" --password "<STRONG_PASSWORD>"
```

### Step 5: Verify Background Worker & Document Retention Cleanup
```bash
# Inspect worker logs & DB heartbeat
docker compose logs -f worker

# Run an immediate manual retention cleanup sweep (dry-run or live)
docker compose exec backend python manage.py cleanup_expired_documents --dry-run
docker compose exec backend python manage.py cleanup_expired_documents
```

---

## 4. Database Operations & Disaster Recovery Runbook

### Storage Modes
- **Production Mode:** PostgreSQL 16+ via `DATABASE_URL` or `POSTGRES_*` settings.
- **Local/Development Mode:** SQLite (`backend/db.sqlite3`) automatically enabled if no `DATABASE_URL` is set.

### 4.1 Automated Online Backup
Run the backup script directly on host or within the backend container:
```bash
# On host:
python scripts/backup_db.py

# Inside Docker backend:
docker compose exec backend python /app/scripts/backup_db.py
```
**Output:**
- Creates a timestamped snapshot: `backups/caldim_db_backup_YYYYMMDD_HHMMSS.sqlite3` (or `.dump` for Postgres).
- Generates a cryptographic SHA-256 integrity file: `*.meta.json`.

### 4.2 Automated Backup Verification (Sandboxed Restoration Test)
The verification engine performs an end-to-end restoration test inside an isolated temporary sandbox without disturbing live operations:
```bash
# On host:
python scripts/verify_backup.py

# Inside Docker backend:
docker compose exec backend python /app/scripts/verify_backup.py
```
**Verification Checks:**
1. Validates file existence and calculates SHA-256 matching `*.meta.json`.
2. Restores data to a transient sandbox database.
3. Executes `PRAGMA integrity_check;` (or Postgres catalog check).
4. Inspects schema across 47 tables including `django_migrations`, `visitors_visitor`, `conversations_conversation`, `conversations_conversationmessage`, `staff_lead`, and `knowledge_knowledgedocument`.
5. Updates metadata record to `"verified": true`.

### 4.3 Production Restoration Runbook
To restore from a verified backup archive:
```bash
# Display recent backups
python scripts/restore_db.py

# Restore specific snapshot
python scripts/restore_db.py caldim_db_backup_20261106_095012.sqlite3
```
*Note: The script automatically takes a `.pre_restore.bak` snapshot of the active database before executing the restoration.*

### 4.4 Automated Cron & Worker Schedule
- `caldim_worker` (`python manage.py run_background_worker`) continuously runs:
  - Leased FIFO conversation message execution + stale lease recovery (`recover_stale_leases()`).
  - Consent-verified consultation transcript PDF email generation & bounded exponential SMTP retries.
  - Server-side inactivity timeout sweeps (`close_inactive_sessions()`).
  - Periodic expired temporary document physical purge (`cleanup_expired_visitor_documents`, every 5 minutes).
Add database backup schedule to system crontab (`crontab -e`):
```cron
# Daily database backup at 02:00 UTC
0 2 * * * cd /opt/calsmart-assist && /usr/bin/python3 scripts/backup_db.py >> /var/log/caldim_backup.log 2>&1

# Automated backup verification daily at 02:30 UTC
30 2 * * * cd /opt/calsmart-assist && /usr/bin/python3 scripts/verify_backup.py >> /var/log/caldim_verify.log 2>&1
```

---

## 5. Structured Logging & Observability

### Log Files
Logs are written in structured, rotation-enabled format under `backend/logs/`:
- **`app.log`**: Application info, visitor registrations, queue milestones, RAG queries, staff actions. Rotates at 10MB (max 10 backups).
- **`error.log`**: Application errors, AI API failures, database connection errors. Rotates at 10MB (max 5 backups).

### Real-Time Log Monitoring
```bash
# View backend application logs
docker compose logs -f backend

# View Nginx access & error logs
docker compose logs -f frontend

# Tail live application log file
tail -f backend/logs/app.log
```

---

## 6. Security & Access Control Reference

1. **Authentication Enforcement:**
   - Public/Visitor APIs require `X-Session-Token` or valid visitor session cookie.
   - Command Center APIs require `X-Staff-Token` matching `STAFF_ACCESS_TOKEN` or active Django staff session (`IsStaffOrSuperAdmin`).
2. **OTP Security:**
   - OTP codes are hashed via PBKDF2 with SHA256 before storage.
   - Plaintext OTPs are never stored or returned in HTTP response bodies.
   - 60-second cooldown and 5-attempt brute-force threshold.
3. **IDOR & Data Isolation:**
   - Conversation messages and uploaded documents are strictly scoped to the authenticated visitor ID.
   - Any attempt to access, download, or delete another visitor's resources returns HTTP 403 Forbidden.
4. **File Security:**
   - Magic byte header inspection validates MIME types before saving.
   - Maximum upload size capped at 25MB (Nginx configured to 30MB).
   - Strict file extensions: `.pdf`, `.docx`, `.xlsx`, `.csv`, `.png`, `.jpg`, `.jpeg`.

---

## 7. Incident Response & Troubleshooting

| Symptom | Probable Cause | Action |
| :--- | :--- | :--- |
| `HTTP 502 Bad Gateway` from Nginx | Backend container down or Gunicorn crashed | Check `docker compose logs backend`. Restart with `docker compose restart backend`. |
| `403 Forbidden` on Staff API | Invalid or missing `X-Staff-Token` | Verify `STAFF_ACCESS_TOKEN` in `backend/.env`. |
| Slow or timeout AI responses | Gemini API latency or network bottleneck | Verify `GEMINI_API_KEY` validity; check `proxy_read_timeout` in Nginx (set to 180s). |
| Database connection refused | Postgres container starting or misconfigured | Run `docker compose exec db pg_isready -U caldim_user`. Verify credentials in `DATABASE_URL`. |
| Queue message processing stall | Transient worker exception | Check `docker compose logs worker`; stale worker leases automatically recover via `recover_stale_leases()`. |
| Temporary document still listed or `410 Gone` | Expected behavior after retention expiry (default 120h) | Verify `Admin -> Expo Config -> Upload Retention`; run `python manage.py cleanup_expired_documents` if manual sweep needed. |
| Transcript report email shows `failed_permanent` | SMTP outage or rejected recipient | Verify Zoho SMTP credentials, check `SystemNotification` alerts, and click **Resend** under *Command Center -> Email & Notifications -> Transcript Jobs*. |

---

## 8. Product & Compliance Governance Sign-Off Checklist (Handover §5)

Before opening live public traffic, confirm the product owner's sign-off on these configurable defaults:

1. **Transcript Email Consent Default:** Default unchecked (`consent_email=False`) unless explicitly opted in during registration, Logout confirmation modal, or Privacy settings.
2. **Inactivity Closure Policy:** Auto-closed inactive sessions only email transcript reports if the visitor already opted in prior to timing out (`send_report_email` omitted on `inactivity_timeout`).
3. **Temporary Upload Retention Window:** Default `120` hours (`5 days`) prospective policy adjustable by Admin in *Expo Configuration*; manual deletion and automated cleanup physically purge stored files and `derived_artifacts`.
4. **SMS OTP Delivery Mode:** `OTP_SMS_PROVIDER=disabled` in production until an SMS webhook gateway (`OTP_SMS_WEBHOOK_URL`) is provisioned; Email OTP remains mandatory in Registered access mode.
5. **External Web Market Research:** `EXTERNAL_RESEARCH_PROVIDER=disabled` by default so external platforms are only shown as clearly labeled illustrative design patterns.

