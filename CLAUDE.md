# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Footbolski is a mobile-first PWA for a private recreational football group (~20 people). It handles event scheduling, player registration with waitlist, payment tracking, AI-powered team splitting (Claude API), drag-and-drop formation editing, and push/SMS reminders. No user accounts: identity is a name stored in localStorage, with secrets guarding admin and organiser actions (see Key Patterns).

Deployed on a self-hosted homeserver (a laptop) via Coolify. All infrastructure is Coolify-managed — no local database or services run on the development machine.

## Development Commands

### Frontend (from `frontend/`)
```bash
npm install
npm run dev          # Vite dev server at http://localhost:5174
npm run build        # tsc && vite build
npx tsc --noEmit     # type-check without emitting
```

### Backend (from `backend/`)
```bash
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

#### Local database (Docker copy of prod)

Local dev runs against a **Docker Postgres copy of prod**, not prod itself — `backend/.env` `DATABASE_URL` points at `localhost:5435` (the prod URL is kept commented in `.env` for reference; never point local dev/alembic at it). Bring the DB up and refresh it from prod (read-only `pg_dump`) with:

```bash
docker compose up -d db   # local Postgres 18, host port 5435, data in the footbolski_pgdata volume
# refresh the copy from prod:
docker exec footbolski-db-local sh -c "pg_dump --no-owner --no-privileges -Fc -f /tmp/prod.dump '<PROD_DATABASE_URL>'"
docker exec -e PGPASSWORD=footbolski footbolski-db-local sh -c "pg_restore --no-owner --clean --if-exists -h 127.0.0.1 -U footbolski -d footbolski /tmp/prod.dump"
```

With the local copy you can test migrations instantly: `uv run alembic upgrade head`. New migrations: `uv run alembic revision --autogenerate -m "..."`. On **deploy**, Coolify still runs `alembic upgrade head && uvicorn app.main:app ...` (backend `Dockerfile` `CMD`) against the real DB — so migrations reach prod only via deploy, not from local. A read-only **Postgres MCP** (`postgres-mcp`, restricted mode) is also configured in `.mcp.json` for querying the DB from Claude Code.

### No tests
This project has no test suite. There are no test files or test directories.

## Architecture

### Frontend (`frontend/src/`)
- **React 18 + TypeScript + Vite + Tailwind CSS** PWA with service worker (`sw.ts`)
- **Routing**: React Router v7 (library mode, `BrowserRouter`) — routes defined in `main.tsx`
  - `/` → HomePage (next upcoming event), `/events` → list, `/events/:id` → detail, `/pitch` → formation editor, `/players` → player cards
- **Server state**: TanStack Query with 15s polling (`refetchInterval`) — no WebSockets
- **Client state**: Zustand for session name only (`store/session.store.ts`)
- **HTTP**: All API calls go through the shared Axios instance in `lib/axios.ts` (base URL from `VITE_API_BASE_URL` env var, defaults to `http://localhost:8000/api/v1`)
- **Services layer**: `services/*.service.ts` wrap Axios calls; hooks in `hooks/` wrap services with TanStack Query
- **UI components**: `components/ui/` for primitives (Button, Modal, Field, etc.), `components/features/` for domain components, `components/layout/` for AppShell/TopBar/BottomNav
- **Design**: Dark pitch theme — base colors `#0A1A0F`/`#111D14`, accent `#3DDB6A`. Custom color scale under `pitch-*` in Tailwind config. Fonts: Space Grotesk (headings), Inter (body). Layout respects iOS safe-area insets (`env(safe-area-inset-*)`) for standalone mode
- **PWA install**: Icons in `public/icons/` (regular + maskable + apple-touch-icon), manifest in `vite.config.ts` (the linked one) and `public/manifest.json`. `components/features/pwa/InstallBanner.tsx` (hook `usePwaInstall`) shows a **non-dismissible** install banner until the app is installed — native prompt on Android/Chrome, Share→Add-to-Home-Screen instructions on iOS. After install (standalone), `NotificationPrompt.tsx` (hook `usePushOptIn`) asks the user to enable push. The service worker (`sw.ts`) also does app-shell fallback for offline navigations and network-first caching for `/api/` GETs; `components/layout/OfflineIndicator.tsx` shows an offline pill. The SW is enabled in dev via `devOptions` so install/push can be tested locally
- **Maps**: `lib/maps.ts` `mapsUrl()` builds an address link that opens Apple Maps on iOS and Google Maps elsewhere. Venue names/addresses on event cards and detail pages are tappable maps links

### Backend (`backend/app/`)
- **FastAPI + async SQLAlchemy 2.x + asyncpg + Alembic**
- **API routes**: `api/v1/router.py` aggregates all route modules — health, venues, players, events, registrations, teams, uploads, push
- **Dependency injection**: `SessionDep` (annotated async session) in `dependencies.py`
- **Service layer**: Business logic in `services/` — route handlers are thin, services do the work
- **Models**: SQLAlchemy models in `models/`, Pydantic schemas in `schemas/`
- **Config**: pydantic-settings in `core/config.py`, reads from `backend/.env`
- **Database URL** uses `postgresql+asyncpg://` (async driver)
- **Seeding**: `core/seed.py` seeds venues and players on startup (idempotent)
- **Migrations**: Alembic in `backend/alembic/`, sequential numbering (`0001_`, `0002_`, ...)

### AI Team Splitting (`backend/app/agent/`)
- `agent_router.py`: Calls Claude API directly via the `anthropic` SDK to split players into balanced teams
- `prompts.py`: System prompt instructing Claude to balance teams by skill, stamina, position, goalkeeper rotation, and physical attributes
- `tools.py`: Placeholder for future LangGraph tools
- Called internally by `POST /api/v1/events/:id/teams/generate` — not exposed as a chat interface
- Falls back to algorithmic snake-draft in `services/team_service.py` if Claude API is unavailable

### Push Notifications & Reminders
- **Web Push (VAPID)** via `pywebpush` — subscriptions stored in `push_subscriptions` table
- **SMS** via Twilio — max 2 per player per event, configurable cooldown
- `services/notification_service.py`: send_push() and send_sms()
- `services/reminder_service.py`: Reminder logic with cooldown enforcement
- Frontend service worker (`sw.ts`) handles incoming push events
- **Opt-in**: `lib/push.ts` `enablePushForUser()` subscribes the browser and binds it to a display name. It's triggered by `NotificationPrompt.tsx`, shown only once the app is installed (standalone). **iOS only allows Web Push for installed PWAs (16.4+)** — a Safari tab cannot receive push. Push also requires HTTPS and `VAPID_*` keys set in the backend env, or `send_push` no-ops

## Key Patterns

- **No accounts, but secrets where it matters**: Identity is `session_name` in localStorage, so a name proves nothing. Anything that must not be callable by whoever types the right name is guarded by a secret (all in `dependencies.py`, all fail closed):
  - **Admin key** (`ADMIN_ACCESS_KEY`, header `X-Admin-Key`): phone numbers, scouting notes, card edits/deletion, creating someone else's card. Admins enter it once per device on `/admin` (`AdminUnlock`); it's kept in localStorage and sent by the axios interceptor. The admin/editor names in `player_service` only separate roles among key holders.
  - **Organiser token** (header `X-Event-Token`): returned once by `POST /events` (only its SHA-256 is stored, `events.creator_token_hash`) and kept by the creating browser (`session.store` `eventTokens`). Cancel, delete, set cost, split teams, move players, rate guests and remind need it or the admin key (`event_service.assert_organiser`). Events created before tokens (`organiser_locked: false`) fall back to the organiser-name check.
  - **Internal secret** (`INTERNAL_API_SECRET`, header `X-Internal-Secret`): the scheduler tick and the operator `/admin` router.
- **Public player data**: `GET /players` returns `PlayerRead`, which has no phone number and no scouting notes; those are only in `PlayerContactDetail` behind the admin key
- **Uploads**: `POST /uploads/player-photo` is public, so the file type comes from magic bytes (JPEG/PNG/WebP only, max 10 MB), never from the client's filename or content type
- **Optimistic updates**: Payment toggles and registration use TanStack Query mutations with optimistic UI
- **Waitlist auto-promotion**: When a confirmed player leaves, the first waitlisted player is promoted automatically (server-side in `registration_service.py`)
- **Event lifecycle**: Events are `upcoming` → `completed` (auto-transition 90 min after kickoff) or `cancelled` (manual by creator)
- **Player-registration linking**: Creating/updating a player card back-fills `player_id` on existing registrations matched by name
- **Payment info**: Events carry `price_per_person`, `pay_to_name`, `payment_method` (`blik`/`revolut`/`bank_transfer`, stored as a plain string, labels in `PAYMENT_METHOD_LABELS`), and `payment_details` (a free-text handle the payment goes to — BLIK phone / Revolut username / account, contextual to the method, never auto-filled). Set on the create-event form; shown on cards and the detail page via the copyable `PaymentHandle` chip
- **Priced after the match (Fame Sport / Multisport)**: when the create-event form leaves the price as "Set after the match", `price_per_person` stays null. Once the match is over the organiser enters the bill in the match sheet (`EventCostPanel`, `PATCH /events/:id/cost`, creator only). The server stores `total_cost` and `cost_set_at` and derives `price_per_person` = total ÷ confirmed players, rounded **up** to the next grosz (`event_service.split_cost`). The amount can be corrected until the payment requests go out. The scheduler (`scheduled_jobs.run_payment_requests`, also run for recently completed events) then sends the existing WhatsApp payment template `payment_request_delay_hours` (12) after `cost_set_at`, never outside quiet hours. A match with no amount sends no pre-match payment reminder and the organiser's Remind button is refused until an amount exists

## Environment Variables

Frontend uses `VITE_API_BASE_URL` (set in `.env.local`, not committed).

Backend reads all config from `backend/.env`. Key variables: `DATABASE_URL`, `CLAUDE_API_KEY`, `VAPID_PUBLIC_KEY`/`VAPID_PRIVATE_KEY`, `TWILIO_*`, `MINIO_*` (a bucket-scoped MinIO user, never root), `CORS_ORIGINS`, `ADMIN_ACCESS_KEY`, `INTERNAL_API_SECRET`, `ENVIRONMENT` (`production` disables `/docs` and `/openapi.json`), and **`APP_PUBLIC_URL`** (must be `https://footbolski.org` in prod — it's the base URL embedded in push-notification click links; if unset it defaults to `http://localhost:5174`, which breaks notification taps on phones). Full list in `backend/app/core/config.py`.

## Versioning and releases

Semantic versioning, history in `CHANGELOG.md` (Keep a Changelog format). A minor version for each feature that reaches the group, a patch for fixes and maintenance. Versions before 1.22.1 were reconstructed from git history.

To release `X.Y.Z`:
1. Bump `version` in `backend/pyproject.toml` (then `uv lock` in `backend/`) and run `npm version X.Y.Z --no-git-tag-version` in `frontend/`. The backend reads its version from `pyproject.toml` (`app/core/version.py`) and reports it at `GET /api/v1/health` and in the README version line.
2. Add the `## [X.Y.Z] - YYYY-MM-DD` section and its compare link to `CHANGELOG.md`, and update the README's version line.
3. After the release commit is on `main`: `git tag -a vX.Y.Z -m "Footbolski X.Y.Z"`, `git push origin vX.Y.Z`, then `gh release create vX.Y.Z --title "X.Y.Z" --notes "<that changelog section>"`.

## Deployment

Both apps (`frontend/`, `backend/`) deploy from `main` on a self-hosted Coolify instance with the **Dockerfile** build pack: pushing to `main` deploys. The backend `Dockerfile` `CMD` runs `alembic upgrade head && uvicorn app.main:app ...`, so migrations apply automatically on every deploy (and only then: never point local alembic at prod). The frontend `Dockerfile` builds with `node:22-alpine` and serves the static `dist/` via `nginx:1.27-alpine`. Public traffic reaches the homeserver through Cloudflare, which terminates HTTPS. Photos live in MinIO; the public media hostname serves downloads only.

Infrastructure specifics (Coolify resource IDs, LAN addresses, Cloudflare account, MCP setup) are deliberately **not** in this public file. They live in the gitignored `CLAUDE.local.md`, which Claude Code loads automatically when present.
