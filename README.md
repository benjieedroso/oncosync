# OncoSync

Django + HTMX + Tailwind (CDN) PWA for recording breast and thyroid clinical case findings with image markers, treatment plans, and shareable case links.

---

## Product Requirements Document (PRD)

### Overview
OncoSync is a clinical case-record application for documenting breast and thyroid cases. It supports a multi-step case creation workflow, optional image marker placement, treatment plans, case sharing via read-only links with QR codes, printable PDF reports, user management (superuser-only), and persisted toast notifications. The app is mobile-first with a bottom tab navigation on mobile and is installable as a PWA.

### Target Users
- **Doctors / clinical staff** — create and manage case records
- **Superusers (administrators)** — create/delete staff accounts via User Management

### Core Features

#### 1. Authentication
- Django built-in auth (login/logout)
- Superuser can create new staff accounts via `/users/`
- Superuser can delete staff accounts (with username confirmation modal)
- Regular users cannot access user management

#### 2. Case Creation Workflow (3 steps)
- **Step 1 — Patient & Plans:** MRN, patient name, clinical notes (optional), treatment plans (auto-labeled Plan A, Plan B, Plan C...)
- **Step 2 — Case Type:** Breast or Thyroid only
- **Step 3 — Markers:** Optional; click on diagram images to place markers (name, size, details, class/grade)
- Each step persists to the database on submit/action
- Review page is the final overview with edit/share/export options

#### 3. Markers
- Optional (0, 1, or more markers per case)
- Placed on default breast/thyroid diagram images
- Fields: name, size, details, class/grade
- Saved on add/delete with toast notification
- Case can be reviewed/shared/printed with no markers

#### 4. Case List
- Search by MRN or patient name
- Filter by case type (All / Breast / Thyroid)
- Desktop: table view; Mobile: individual cards (each case in its own card)

#### 5. Share & Export
- Shareable read-only link via UUID token
- QR code for the share link
- Printable report view (browser "Save as PDF")

#### 6. User Management (superuser only)
- List all accounts with role (Administrator / Staff)
- Create new accounts (username + password)
- Delete accounts with username confirmation modal
- Deleting a user cascades-deletes all cases they created

#### 7. Notifications (persisted model)
- `Notification` model stores user, message, level (info/success/warning/danger), read status, link
- Rendered as toast pop-ups (auto-remove after 2 seconds)
- Persisted in the database (not just flash alerts)
- Unread count badge logic ready for bell UI

#### 8. UI / UX
- Brand color: green (brand-900 / #14532d)
- Mobile bottom tab bar (Cases / New / Users for superusers)
- Sticky top bar at 0px
- Separate mobile cards (not line-separated single block)
- Confirmation modals instead of browser `alert()`/`confirm()` dialogs
- Print-optimized styles (`.no-print` hides nav/modals/toasts)

#### 9. PWA (Progressive Web App)
- **Installable:** The app is a PWA with a manifest and service worker
- **Chrome/Edge (desktop & Android):** Look for the install icon (⚙️ or 📱) in the browser address bar, or click the "Install OncoSync" button that appears in the top bar when available
- **Safari (iOS):** Tap the Share button → "Add to Home Screen"
- **Offline:** The service worker caches the app shell for offline use
- **Icons:** PNG icons at 16, 32, 192, 512, and 180 (apple-touch-icon) sizes

---

## Tech Stack
- Python / Django (latest)
- PostgreSQL (PostgreSQL only — no SQLite)
- Django templates + Tailwind CSS (CDN) + HTMX
- `qrcode` (pure-Python SVG output, no Pillow needed)
- PWA: manifest + service worker (installable)
- Built-in Django auth

---

## Setup (Windows / PowerShell)

```powershell
cd C:\Users\benji\oncosync

# (Optional) Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install -r requirements.txt

# PostgreSQL connection (defaults to localhost:5432 / oncosync; set DB_SSLMODE=disable for local non-TLS Postgres)
$env:DB_PASSWORD='oncosync'
$env:DB_SSLMODE='disable'

# Apply migrations
python manage.py migrate

# Create a superuser (admin)
python manage.py createsuperuser

# Run the dev server
python manage.py runserver
```

Then open **http://127.0.0.1:8000/** and sign in with your superuser credentials.

### Environment Variables
`config/settings.py` loads `KEY=VALUE` lines from a local `.env` file automatically (real environment variables take precedence). Copy `.env.example` to `.env` and fill in the values:

```powershell
Copy-Item .env.example .env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `DJANGO_SECRET_KEY` | `django-insecure-change-me...` | Secret key — set a long random value in production |
| `DJANGO_DEBUG` | `1` | Set to `0` in production |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,testserver,.wasmer.app` | Comma-separated allowed hosts |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://oncosync.wasmer.app`, `https://*.wasmer.app` | Extra comma-separated origins (scheme + host), e.g. `https://oncosync.example.com`; the defaults are always included |
| `DJANGO_SECURE_SSL_REDIRECT` | `1` when `DEBUG=0` | Set to `0` only for plain-HTTP testing |
| `DB_HOST` / `DB_PORT` | `localhost` / `5432` | PostgreSQL host and port (Wasmer injects these) |
| `DB_NAME` | `oncosync` | Database name |
| `DB_USER` / `DB_USERNAME` | `oncosync` | Database user (Wasmer injects `DB_USERNAME`) |
| `DB_PASSWORD` | (empty) | Database password |
| `DB_SSLMODE` | `require` | PostgreSQL SSL mode (`disable` for local non-TLS Postgres) |

## Deploy to Wasmer Edge

1. Push this repo to GitHub (`benjieedroso/oncosync`). Wasmer detects Python via `requirements.txt` and `.python-version` (3.13).
2. In the Wasmer dashboard open the app → **Databases** → **Add database** → choose engine **PostgreSQL** (MySQL is the default — do not leave it on MySQL), region `fr-roub1`. Wasmer injects `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USERNAME`, `DB_PASSWORD`.
3. Set app secrets/env: `DJANGO_SECRET_KEY` (long random string), `DJANGO_DEBUG=0`, optionally `DJANGO_ALLOWED_HOSTS` / `DJANGO_CSRF_TRUSTED_ORIGINS` for a custom domain (defaults already allow `.wasmer.app`).
4. Deploy. Anybuild auto-detects Django and runs `collectstatic` at build time and migrations after deploy; `config.wsgi:app` is the WSGI entry point.
5. Create the admin user after the first deploy (Wasmer app shell/SSH): `python manage.py createsuperuser`.

### Build / install / start commands (if asked by Wasmer)

Anybuild detects these automatically. If your Wasmer app config has override fields, use:

| Step | Value |
|------|-------|
| **Install** | **Leave empty** (auto-detected). If a value is mandatory, use `uv init`. |
| **Build** | `python manage.py collectstatic --noinput` (or leave empty) |
| **Start** | `uvicorn config.wsgi:app --interface=wsgi --host 0.0.0.0 --port $PORT` (or leave empty) |
| **After deploy / release** | `python manage.py migrate` (or leave empty) |

Notes:
- **Do not set `pip install -r requirements.txt` as the Install override.** Anybuild's override replaces its `uv init` step and runs *before* the repo is copied into the image, so it fails with `Could not open requirements file: ... 'requirements.txt'`. Anybuild installs dependencies itself when the Install field is empty.
- `requirements.txt` pins `psycopg[binary]==3.3.4`. Anybuild installs for the `wasix_wasm32` target and pulls the WASIX-built `psycopg-binary` wheel (which bundles `libpq`). Keep the `[binary]` extra — plain `psycopg` fails on WASIX with `no pq wrapper available`.
- Do **not** add the WASIX registry URL to `requirements.txt`; Anybuild adds it automatically.
- `uvicorn` is added by Anybuild for Django projects; start is on `0.0.0.0:$PORT`.

---

## Usage Flow

1. **Sign in** with your superuser or staff account.
2. Click **New case** (top bar on desktop, bottom tab on mobile).
3. **Step 1:** Enter MRN, patient name, optional clinical notes, and add treatment plans (auto-labeled Plan A, B, C...). Save.
4. **Step 2:** Select case type — Breast or Thyroid. Save.
5. **Step 3:** Click on the diagram image to place markers. Enter name, size, details, class/grade. Save each marker. Markers are optional — you can continue without any.
6. **Review:** View the case overview with patient details, plans, markers, share link, QR code, and print/PDF export.
7. **Share:** Copy the read-only link or scan the QR code to open the public view.
8. **Print:** Use "Print / Save as PDF" to export a report.

---

## Project Structure
```
oncosync/
├── config/              # Django project (settings, urls, wsgi, asgi)
├── cases/               # Main app
│   ├── models.py        # Case, Plan, Marker, Notification
│   ├── forms.py         # CaseForm, PlanFormSet, CaseTypeForm, MarkerForm, UserCreateForm
│   ├── views.py         # Case CRUD, markers, user management, share, print, notifications
│   ├── urls.py          # App URL routes
│   ├── templates/cases/ # Case templates
│   │   ├── case_list.html
│   │   ├── case_form.html
│   │   ├── case_select_type.html
│   │   ├── case_markers.html
│   │   ├── case_detail.html
│   │   ├── case_print.html
│   │   ├── case_share.html
│   │   ├── case_share_unavailable.html
│   │   ├── user_management.html
│   │   └── partials/    # HTMX partials (marker list, errors)
│   ├── static/          # Static assets (default diagram images, icons)
│   ├── migrations/      # DB migrations (incl. 0003_notification)
│   └── context_processors.py  # unread_notifications context
├── templates/           # Base layout and auth templates
│   ├── base.html        # Base layout, top bar, bottom nav, toasts, confirm modal
│   ├── manifest.webmanifest # PWA manifest
│   ├── service-worker.js      # PWA service worker
│   └── registration/login.html
├── static/              # PWA icons (icon-192.svg, icon-512.svg)
├── db.sqlite3           # SQLite database (gitignored)
├── manage.py
└── README.md
```

---

## Notes
- The share link is a **public read-only page** (anyone with the token link can view). Treat it as sensitive clinical data.
- Default diagram images are bundled in `cases/static/cases/images/defaults/`.
- `db.sqlite3` is gitignored and no longer used — the app stores data in PostgreSQL.
- For production, set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, the Wasmer database variables, and HTTPS.
- Deployed on Wasmer Edge; see [Deploy to Wasmer Edge](#deploy-to-wasmer-edge).

---

## Running Checks
```powershell
python manage.py check
```
