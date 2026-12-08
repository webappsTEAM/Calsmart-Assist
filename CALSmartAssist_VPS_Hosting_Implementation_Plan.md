# CALSmartAssist — VPS Hosting Implementation Plan

- **Repository**: `https://github.com/webappsTEAM/Calsmart-Assist.git`
- **Target URL**: `https://caldimproducts.com/CALSmartAssist`
- **VPS Host**: `187.127.135.34` (`/var/www/CALSmartAssist`)
- **Isolation Guarantee**: Dedicated directory, dedicated Docker PostgreSQL & Redis containers, dedicated PM2 processes, free ports, and an additive Nginx snippet (`/etc/nginx/snippets/calsmartassist.conf`) — zero modifications to any other hosted project.

---

## 1. Stack & Subpath Alignment

| Layer | Technology | Subpath Adjustment for `/CALSmartAssist` |
| :--- | :--- | :--- |
| **Frontend** | React + Vite + TypeScript (`frontend/`) | Set `base: '/CALSmartAssist/'` in `frontend/vite.config.ts`; update `API_BASE` in `frontend/src/services/api.ts` to `${import.meta.env.BASE_URL}api/v1` and prefix `/media/` paths with `import.meta.env.BASE_URL`. |
| **Backend** | Python / Django (`backend/config/settings.py`) | Configure `ALLOWED_HOSTS=caldimproducts.com,localhost,127.0.0.1`, `CSRF_TRUSTED_ORIGINS=https://caldimproducts.com`, `CORS_ALLOWED_ORIGINS=https://caldimproducts.com`, `DEBUG=False`, and `TRUSTED_PROXY_COUNT=1`. |
| **Worker** | Django Background Worker | Run `python manage.py run_background_worker` in a dedicated PM2 process (`calsmartassist-worker`). |

---

## 2. Isolated Port & Resource Allocation

Verified against active `ss -tln` listeners and `docker ps` on the VPS:

| Service | Container / Process Name | Bound Address & Free Port | Notes |
| :--- | :--- | :--- | :--- |
| **PostgreSQL 16** | `calsmartassist_db` | `127.0.0.1:5438` | `5432–5437` are already used |
| **Redis 7** | `calsmartassist_redis` | `127.0.0.1:6381` | `6379–6380` are already used |
| **Django Backend (Gunicorn)** | `calsmartassist-backend` (PM2) | `127.0.0.1:8012` | `8001–8005`, `8010`, `8085`, `8100–8101` are already used |
| **Background Worker** | `calsmartassist-worker` (PM2) | Internal (DB + Redis) | Uses `127.0.0.1:5438` and `127.0.0.1:6381` |

---

## 3. Execution Steps

1. **Clone Repository**:
   - Clone `https://github.com/webappsTEAM/Calsmart-Assist.git` into `/var/www/CALSmartAssist`.
2. **Start Isolated PostgreSQL & Redis**:
   - Launch `calsmartassist_db` (`postgres:16-alpine` on `127.0.0.1:5438`) and `calsmartassist_redis` (`redis:7-alpine` on `127.0.0.1:6381`) with persistent volumes (`calsmartassist_pgdata`, `calsmartassist_redisdata`).
3. **Configure Backend Environment**:
   - Create Python venv (`/var/www/CALSmartAssist/backend/venv`) and install `requirements.txt`.
   - Create `/var/www/CALSmartAssist/backend/.env` with generated `SECRET_KEY`, `STAFF_ACCESS_TOKEN`, `DATABASE_URL`, `REDIS_URL`, `GEMINI_API_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `CORS_ALLOWED_ORIGINS`.
   - Run `python manage.py migrate --noinput` and `python manage.py collectstatic --noinput`.
4. **Build Frontend**:
   - Configure `base: '/CALSmartAssist/'` and `API_BASE` subpath resolution.
   - Install dependencies (`npm ci`) and build (`npm run build`) to `/var/www/CALSmartAssist/frontend/dist`.
5. **Start Backend & Worker via PM2**:
   - Start `calsmartassist-backend` (Gunicorn on `127.0.0.1:8012`) and `calsmartassist-worker` (`python manage.py run_background_worker`).
   - Save PM2 process list (`pm2 save`).
6. **Configure Nginx Snippet**:
   - Create `/etc/nginx/snippets/calsmartassist.conf` and include it in `/etc/nginx/sites-enabled/caldimproducts.conf`:
     - `location = /CALSmartAssist` → `return 301 /CALSmartAssist/;`
     - `location ^~ /CALSmartAssist/api/` → `proxy_pass http://127.0.0.1:8012/api/;`
     - `location ^~ /CALSmartAssist/media/` → `alias /var/www/CALSmartAssist/backend/media/;`
     - `location ^~ /CALSmartAssist/static/` → `alias /var/www/CALSmartAssist/backend/staticfiles/;`
     - `location /CALSmartAssist/` → `alias /var/www/CALSmartAssist/frontend/dist/; try_files $uri $uri/ /CALSmartAssist/index.html;`
   - Validate with `sudo nginx -t` and reload Nginx (`sudo systemctl reload nginx`).
7. **Post-Deploy Verification**:
   - Verify `https://caldimproducts.com/CALSmartAssist/` returns `HTTP 200` and loads JS/CSS bundles cleanly.
   - Verify `/CALSmartAssist/api/v1/` health/catalog endpoints respond `200`.
   - Verify existing hosted apps (such as `/interior`) remain completely untouched and online.
