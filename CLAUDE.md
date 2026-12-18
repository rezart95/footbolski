# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Footbolski is a mobile-first PWA for a private recreational football group (~20 people). It handles event scheduling, player registration with waitlist, payment tracking, AI-assisted team splitting (Claude judges players, a solver builds the teams), drag-and-drop formation editing, and WhatsApp invites, payment requests and Man of the Match ballots. No user accounts: identity is a name stored in localStorage, with secrets guarding admin and organiser actions (see Key Patterns).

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

## Architecture

### Frontend (`frontend/src/`)
- **React 18 + TypeScript + Vite + Tailwind CSS** PWA with a service worker (`sw.ts`)
- **Routing**: React Router v7 (library mode, `BrowserRouter`), routes in `main.tsx`
  - Public, bare layout (opened from WhatsApp links): `/invite/:token`, `/motm/:token`, and `/` as the landing page for browsers with no session name
  - In the app shell: `/` HomePage (next match), `/events`, `/events/:id` (the match sheet: list, payments, teams, pitch), `/you`, `/players`, `/admin`, `/terms`
- **Server state**: TanStack Query with 15s polling (`refetchInterval`), no WebSockets
- **Client state**: Zustand (`store/session.store.ts`) holds the session name, the WhatsApp-group flag, the admin key and the per-event organiser tokens, all mirrored in localStorage
- **HTTP**: every call goes through the Axios instance in `lib/axios.ts` (base URL from `VITE_API_BASE_URL`, default `http://localhost:8000/api/v1`). Its interceptor attaches `X-Admin-Key` and the event's `X-Event-Token`
- **Services layer**: `services/*.service.ts` wrap Axios; hooks in `hooks/` wrap services with TanStack Query
- **UI components**: `components/ui/` primitives (Button, Modal, Field, Notice...), `components/features/` per domain (events, players, teams, formation, admin, landing...), `components/layout/` AppShell/TopBar/BottomNav
- **Design**: the "printed match poster" system in `DESIGN.md` (read it before touching UI): paper ground, ink type, red and blue only for Team A and Team B, ochre only for money, flat fields with no gradients, shadows or rounded corners; Anybody (display) and Schibsted Grotesk (body), self-hosted. Product intent is in `PRODUCT.md`. The old dark green pitch theme is gone apart from the frozen MOTM ballot page
- **PWA install**: icons in `public/icons/`, manifest in `vite.config.ts`. `InstallBanner.tsx` (hook `usePwaInstall`) shows a non-dismissible install banner until the app is installed: the native prompt on Android/Chrome, Share, then Add to Home Screen instructions on iOS. The service worker also does an app-shell fallback for offline navigations and network-first caching for `/api/` GETs, with an offline pill (`OfflineIndicator.tsx`). The SW is enabled in dev via `devOptions`
- **Maps**: `lib/maps.ts` `mapsUrl()` opens Apple Maps on iOS and Google Maps elsewhere; venue names and addresses are tappable

### Backend (`backend/app/`)
- **FastAPI + async SQLAlchemy 2.x + asyncpg + Alembic**
- **API routes**: `api/v1/router.py` aggregates all route modules — health, venues, players, events, registrations, teams, uploads, links (invite and ballot tokens), webhooks, admin, internal, consent, stats
- **Dependency injection**: `SessionDep` (annotated async session) in `dependencies.py`
- **Service layer**: Business logic in `services/` — route handlers are thin, services do the work
- **Models**: SQLAlchemy models in `models/`, Pydantic schemas in `schemas/`
- **Config**: pydantic-settings in `core/config.py`, reads from `backend/.env`
- **Database URL** uses `postgresql+asyncpg://` (async driver)
- **Seeding**: `core/seed.py` seeds venues and players on startup (idempotent)
- **Migrations**: Alembic in `backend/alembic/`, sequential numbering (`0001_`, `0002_`, ...)

### AI team splitting (`backend/app/agent/`)
- The model never assigns players to teams. `graph.py` is a small LangGraph pipeline: Claude **judges** each player (strict tool schema, validated, retried once, falls back to composite ratings), `services/team_solver.py` **solves** the split (exhaustive search up to 22 players), then Claude **explains** the finished split. `judgments.py` holds the contract and `prompts.py` the two system prompts; `agent_router.py` is the entrypoint (`run_split`)
- Called by `POST /api/v1/events/:id/teams/generate` (organiser only). The match row is locked for the whole call, so a retry waits and then gets a 409. With no Claude key the endpoint returns 503; if the model's output is unusable the split still runs on the composite ratings
- `services/team_balance.py` has the composite rating, name-to-registration mapping and the snake-draft used when `team_a`/`team_b` are missing from the result

### Messaging and the scheduler
- **WhatsApp only** (Web Push and SMS were removed), sent as template messages through Twilio (`twilio_gateway.py`, `message_delivery.py`, `message_templates.py`). Inbound replies and delivery receipts arrive at `POST /api/v1/webhooks/whatsapp`, which checks the Twilio signature and fails closed
- A Coolify scheduled task calls `POST /internal/run-scheduler` every 15 minutes (internal secret). `scheduler_service.run_tick` runs the jobs in `scheduled_jobs.py`: the invite ladder (`ladder_schedule.py`, days before kickoff, widening audience), payment reminders and post-match payment requests, and the Man of the Match ballot and result (switched off by `MOTM_MESSAGES_ENABLED=false`)
- Every send is guarded by a durable record (`action_tokens`, `reminders`), nothing goes outside 08:00-22:00 local (`QUIET_HOURS_*`), and each player has a per-match budget (`MAX_MESSAGES_PER_EVENT`). The heartbeat is read at `GET /internal/scheduler-health`
- Event times are Warsaw wall-clock; all comparisons go through `core/clock.py`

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

Backend reads all config from `backend/.env`. Key variables: `DATABASE_URL`, `CLAUDE_API_KEY`, `TWILIO_*` (account SID, auth token, WhatsApp number, `TWILIO_WEBHOOK_URL`), `MINIO_*` (a bucket-scoped MinIO user, never root), `CORS_ORIGINS`, `ADMIN_ACCESS_KEY`, `INTERNAL_API_SECRET`, `ENVIRONMENT` (`production` disables `/docs` and `/openapi.json`), and **`APP_PUBLIC_URL`** (must be `https://footbolski.org` in prod — it's the base URL in the links inside WhatsApp messages; if unset it defaults to `http://localhost:5174`, which breaks every link on phones). Full list in `backend/app/core/config.py`.

## Versioning and releases

Semantic versioning, history in `CHANGELOG.md` (Keep a Changelog format). A minor version for each feature that reaches the group, a patch for fixes and maintenance. Versions before 1.22.1 were reconstructed from git history.

To release `X.Y.Z`:
1. Bump `version` in `backend/pyproject.toml` (then `uv lock` in `backend/`) and run `npm version X.Y.Z --no-git-tag-version` in `frontend/`. The backend reads its version from `pyproject.toml` (`app/core/version.py`) and reports it at `GET /api/v1/health` and in the README version line.
2. Add the `## [X.Y.Z] - YYYY-MM-DD` section and its compare link to `CHANGELOG.md`, and update the README's version line.
3. After the release commit is on `main`: `git tag -a vX.Y.Z -m "Footbolski X.Y.Z"`, `git push origin vX.Y.Z`, then `gh release create vX.Y.Z --title "X.Y.Z" --notes "<that changelog section>"`.

## Tests

`cd backend && uv run pytest`. The tests cover the money split, the team solver, organiser access, upload detection and the join/leave rules. The database tests need `docker compose up -d db` and use their own `footbolski_test` database (created on first run); without it they are skipped. There are no frontend tests. Add a test with any change to money, access or the list rules.

## Deployment

Both apps (`frontend/`, `backend/`) deploy from `main` on a self-hosted Coolify instance with the **Dockerfile** build pack: deploys are started from Coolify (a push to `main` has not been seen to start one on its own, so trigger both apps after merging). The backend `Dockerfile` `CMD` runs `alembic upgrade head && uvicorn app.main:app ...`, so migrations apply automatically on every deploy (and only then: never point local alembic at prod). The frontend `Dockerfile` builds with `node:22-alpine` and serves the static `dist/` via `nginx:1.27-alpine`. Public traffic reaches the homeserver through Cloudflare, which terminates HTTPS. Photos live in MinIO; the public media hostname serves downloads only.

Infrastructure specifics (Coolify resource IDs, LAN addresses, Cloudflare account, MCP setup) are deliberately **not** in this public file. They live in the gitignored `CLAUDE.local.md`, which Claude Code loads automatically when present.
