# MoeFront — Production Deployment Runbook

Target: `itpc-remote` (192.168.1.84), replacing the old monolith at
`127.0.0.1:8000`. The Cloudflare tunnel (`https://moefront.com` **and**
`https://www.moefront.com` → local `127.0.0.1:8000`) is untouched.

The new deploy is a **single container**: the Astro frontend is built inside
the image (multi-stage Dockerfile) and its `dist` is baked to
`/app/frontend_dist`, served by WhiteNoise at the site root; the Django REST
API is served by gunicorn in the same container. `PUBLIC_API_URL=''` keeps the
frontend same-origin with the API (no CORS, no hardcoded hosts).

The new backend starts on a **fresh database** (no data migration). The old
monolith's SQLite file must be backed up before the swap.

## 0. Repo layout and build context

Run every `docker compose` command **from `backend/`** — the compose file
lives there, and its `build.context: ..` + `env_file: .env` resolution depends
on that working directory:

```
moefront-backend/
├── .dockerignore          # context = repo root (excludes .env, data/, node_modules, .git, …)
├── backend/               # Django app + Dockerfile + docker-compose.yml + .env
└── frontend/              # Astro source (synced from MOEFRONTEND; baked into the image)
```

`docker-compose.yml` passes `PUBLIC_API_URL` and `PUBLIC_TURNSTILE_SITE_KEY`
from `backend/.env` into the image build (compose `build.args`). Vite inlines
these `PUBLIC_*` values into the baked frontend — they cannot be changed at
runtime.

## 1. Backup the old database and project

```sh
ssh MoeAdmin@192.168.1.84
cd /path/to/old-monolith
cp ./db.sqlite3 ./db.sqlite3.bak.$(date +%Y%m%d%H%M%S)
tar czf moefront-old-$(date +%Y%m%d%H%M%S).tar.gz . --exclude=node_modules
```

Confirm the timestamped backup exists before continuing.

## 2. Stop the old container

```sh
docker compose down
```

`127.0.0.1:8000` must be free — the new container will fail to bind while the
old one is still up (port conflict). Keep the old image and compose file (do
not delete them) — they are the rollback path.

## 3. Ship the new code and write the production .env

Copy the repo checkout (branch `backend-complete` — `backend/` **and** the
synced `frontend/`) to the server, then write the environment file:

```sh
cd /path/to/moefront-backend/backend
cp .env.example .env
$EDITOR .env
```

Required values in `backend/.env`:

| Variable | Value |
|----------|-------|
| `SECRET_KEY` | long random string (required — startup fails without it) |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `moefront.com,www.moefront.com,localhost,127.0.0.1` |
| `PUBLIC_API_URL` | **empty** (`PUBLIC_API_URL=`) — same-origin API |
| `PUBLIC_TURNSTILE_SITE_KEY` | real site key `0x4AAAAAADu2u2C7YbjBCy52` (baked into the frontend build) |
| `TURNSTILE_SITE_KEY` | Cloudflare Turnstile site key (server-side) |
| `TURNSTILE_SECRET_KEY` | Cloudflare Turnstile **secret** key — server-side ONLY, never exposed to the browser |
| `TRIPCODE_BYPASS` | non-empty to allow raw tripcode segments |
| `DJANGO_SUPERUSER_USERNAME/EMAIL/PASSWORD` | initial admin (seeded idempotently) |

> **Security note:** `TURNSTILE_SECRET_KEY` is the secret — it is read only by
> the backend at runtime. `PUBLIC_TURNSTILE_SITE_KEY` is public by design and
> is what the browser widget uses. Never commit either to git.

## 4. Build and start

```sh
docker compose up -d --build
```

The entrypoint runs `migrate` → `seed_superuser` → `collectstatic` → gunicorn
(3 workers). SQLite lives in `./data/db.sqlite3` and uploaded media in
`./data/media` (both persisted via the `./data` volume). The baked frontend
dist lives in the image at `/app/frontend_dist` (WhiteNoise serves it at the
site root, including `/action/` via `WHITENOISE_INDEX_FILE`).

## 5. Verify

```sh
# Local healthcheck (HTTP 200 expected)
curl -f http://127.0.0.1:8000/api/messages/

# Container health status (should be "healthy")
docker compose ps

# Frontend HTML at the site root and /action/ (WhiteNoise serves the baked dist)
curl -f http://127.0.0.1:8000/ | head
curl -f http://127.0.0.1:8000/action/ | head

# API JSON
curl -f http://127.0.0.1:8000/api/messages/

# Dynamic media (uploaded poster files) — 200, not a stale map
curl -f -o /dev/null http://127.0.0.1:8000/media/posters/poster.png

# Django admin
curl -f -o /dev/null http://127.0.0.1:8000/admin/

# Token login with the seeded superuser
curl -X POST http://127.0.0.1:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "<DJANGO_SUPERUSER_USERNAME>", "password": "<DJANGO_SUPERUSER_PASSWORD>"}'

# Both tunnel hosts — moefront.com AND www.moefront.com must answer 200,
# never 400 (ALLOWED_HOSTS now includes www)
curl -f https://moefront.com/
curl -f https://www.moefront.com/
curl -f https://www.moefront.com/api/messages/

# Browser check: the join form (/join/) renders the REAL Turnstile widget
# (site key 0x4AAAAAADu2u2C7YbjBCy52), messages/posters pages paginate,
# poster images load from /media/.
```

## 6. Rollback

If the healthcheck fails or the site misbehaves:

1. Keep the old compose file and image (do not delete them during the swap).
2. Stop the new container: `docker compose down` (new backend dir).
3. From the old monolith directory: `docker compose up -d` — the old container
   serves `127.0.0.1:8000` again on the same port, tunnel intact.
4. Restore data if needed from the timestamped `db.sqlite3.bak.*` file.

Code reverts via git on the delivery branch.

## Notes

- Fresh DB by design: no legacy rows are migrated. Old data remains in the
  timestamped backup only.
- Static files are collected into `./staticfiles` (volume) and served by
  WhiteNoise from the gunicorn workers.
- The frontend `dist` is baked at image build — to ship frontend changes you
  must rebuild the image (`docker compose up -d --build`), not just restart.
- `docker compose logs -f` is the first stop when debugging a container that
  exits or fails its healthcheck.