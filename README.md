# eDiscovery platform

A Django web application for running litigation eDiscovery inside a law firm:
matters, custodians, legal holds, document ingestion, review/coding, full-text
search, and Bates-numbered productions — with an append-only audit log.

Single-firm install. Every user has a firm role (Administrator / Attorney /
Reviewer / Read-only) and is granted access **per matter** at one of four levels
(Matter lead / Attorney / Reviewer / Observer).

## Features

| Area | What's included |
|------|-----------------|
| **Matters** | Matter records, team membership with per-matter access levels, dashboard with review progress and recent activity |
| **Custodians** | Custodian directory per matter, employment status, per-custodian document view |
| **Legal holds** | Draft → activate → release lifecycle, per-custodian hold notices with tokenised public acknowledgement links, reminder tracking, acknowledgement rate |
| **Document ingestion** | Batch upload, SHA-256 hashing + de-duplication within a matter, sequential control numbers (`<MATTER>-0000001`), text + metadata extraction for PDF, DOCX, `.eml`, TXT/MD, HTML, CSV |
| **Review** | Responsiveness / privilege / confidentiality coding, key-doc flag, privilege basis, issue tags & general tags, reviewer assignments with progress, "save & next" review flow, bulk actions from search results |
| **Search** | PostgreSQL full-text search (`websearch` syntax, weighted `SearchVector` + GIN index) with an `icontains` fallback on other databases; filters for custodian, coding, tag, file type, date range, key-docs; saveable searches |
| **Productions** | Draft/lock/produced lifecycle, per-matter Bates prefix, automatic Bates numbering by page count, "eligible" = responsive & not withheld for privilege, partial-privilege docs flagged for redaction, `.dat` load file export |
| **Audit log** | Append-only `AuditLog` for uploads, downloads, coding, bulk actions, hold and production events; admin-only viewer with filters |

## Quick start (Postgres, recommended)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # edit DJANGO_SECRET_KEY

docker compose up -d db              # or point DATABASE_URL at your own Postgres
python manage.py migrate
python manage.py seed_demo           # demo matter + users (password: demo12345)
python manage.py runserver
```

Open http://127.0.0.1:8000 and sign in as `admin` / `demo12345`
(other demo users: `attorney`, `reviewer`, `paralegal`).

The public hold-acknowledgement link for a custodian is shown on each legal
hold's detail page.

## Quick start (no Postgres)

```bash
pip install -r requirements.txt
DATABASE_URL=sqlite:///db.sqlite3 python manage.py migrate
DATABASE_URL=sqlite:///db.sqlite3 python manage.py seed_demo
DATABASE_URL=sqlite:///db.sqlite3 python manage.py runserver
```

Full-text search degrades to substring matching; everything else is identical.

## Run with Docker

```bash
docker compose up --build        # web on :8000, Postgres on :5432
docker compose exec web python manage.py seed_demo
```

## Tests

```bash
python manage.py test
```

26 tests cover access control, ingestion/dedup/extraction, review coding and
bulk actions, full-text search, the hold acknowledgement flow, and Bates
numbering. Postgres is required for the FTS test (uses the test database on your
configured `DATABASE_URL`).

## Configuration

All via environment variables / `.env` (see `.env.example`):

| Variable | Default | Notes |
|----------|---------|-------|
| `DJANGO_SECRET_KEY` | dev key | set in production |
| `DJANGO_DEBUG` | `True` | set `False` in production (enables HSTS, secure cookies, SSL redirect, manifest static storage) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | comma-separated |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | — | comma-separated, needed behind HTTPS proxy |
| `DATABASE_URL` | local Postgres | any `dj-database-url` URL |
| `DJANGO_MEDIA_ROOT` | `./media` | uploaded document storage |

## Architecture

```
config/            settings, root urlconf, wsgi
accounts/          custom User + role, user management, auth views
matters/           Matter, MatterMembership, Custodian; MatterAccessMixin (per-matter authz)
documents/         Document, DocumentUpload; ingestion (hash/dedup), extract.py (text/metadata)
review/            DocumentReview, Tag, DocumentTag, ReviewAssignment; coding + bulk services
search/            SavedSearch; query.py builds the Document queryset (Postgres FTS / fallback)
holds/             LegalHold, HoldNotice; lifecycle + public acknowledgement
productions/       Production, ProductionDocument; Bates assembly + load file
audit/             AuditLog (generic FK), CurrentRequestMiddleware, record() helper
```

Access control: `matters.access.MatterAccessMixin` loads the matter from the URL,
enforces membership, and exposes `require_manage` / `require_review` flags that
map to the four per-matter access levels. `Matter.objects.accessible_to(user)`
scopes every list.

### Extension points

- **Async processing** — `documents.services.ingest_file` runs extraction
  synchronously. Move `_extract_into` + `reindex` into a Celery/RQ task for large
  loads.
- **OCR** — `documents/extract.py` records `unsupported`/`empty` for image-only
  PDFs; hook an OCR call in `_extract_pdf`.
- **Hold notice email** — `holds.views.HoldActivateView` marks notices "sent";
  add real delivery there and in `NoticeRemindView`.
- **Near-dup / email threading** — SHA-256 exact-dedup only today; add
  shingling/threading against `Document.extracted_text`.
- **Redaction / imaging** — productions record a `redacted` flag and a load
  file; image rendering and burned-in Bates stamps are not included.

## Not included / caveats

This is an MVP scaffold, not a validated legal-hold system of record. No
retention policy engine, no e-signature on acknowledgements, no production
packaging into TIFF/PDF sets, no SSO. Review the security checklist
(`python manage.py check --deploy`) before any real deployment.
