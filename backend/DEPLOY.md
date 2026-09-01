# MoeFront Backend — Production Deployment Runbook

Target: `itpc-remote` (192.168.1.84), replacing the old monolith at
`127.0.0.1:8000`. The Cloudflare tunnel (`https://moefront.com` → local
`127.0.0.1:8000`) is untouched.

The new backend starts on a **fresh database** (no data migration). The old
monolith's SQLite file must be backed up before the swap.

## 1. Backup the old database

```sh
ssh MoeAdmin@192.168.1.84
cd /path/to/old-monolith
cp ./db.sqlite3 ./db.sqlite3.bak.$(date +%Y%m%d%H%M%S)
```

Confirm the timestamped backup exists before continuing.

## 2. Stop the old container

```sh
docker compose down
```

`127.0.0.1:8000` must be free — the new container will fail to bind while the
old one is still up (port conflict).

## 3. Ship the new backend code

Copy the `backend/` directory (or the git checkout on `backend-complete`) to
the server, then write the environment file:

```sh
cd /path/to/moefront-backend/backend
cp .env.example .env
$EDITOR .env
```

Required values:

| Variable | Value |
|----------|-------|
| `SECRET_KEY` | long random string (required — startup fails without it) |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `moefront.com,api.moefront.com` |
| `TRIPCODE_BYPASS` | non-empty to allow raw tripcode segments |
| `TURNSTILE_SITE_KEY` | Cloudflare Turnstile site key |
| `TURNSTILE_SECRET_KEY` | Cloudflare Turnstile secret key (empty skips validation) |
| `DJANGO_SUPERUSER_USERNAME/EMAIL/PASSWORD` | initial admin (seeded idempotently) |

## 4. Build and start

```sh
docker compose up -d --build
```

The entrypoint runs `migrate` → `seed_superuser` → `collectstatic` → gunicorn
(3 workers) on `0.0.0.0:8000`, exposed only on `127.0.0.1:8000`. SQLite lives
in `./data/db.sqlite3` and uploaded media in `./data/media` (both persisted via
the `./data` volume).

## 5. Verify

```sh
# Local healthcheck (HTTP 200 expected)
curl -f http://127.0.0.1:8000/api/messages/

# Container health status (should be "healthy")
docker compose ps

# Through the tunnel, from anywhere
curl -f https://moefront.com/api/messages/
```

Optional sanity checks:

```sh
# Token login with the seeded superuser
curl -X POST http://127.0.0.1:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "<DJANGO_SUPERUSER_USERNAME>", "password": "<DJANGO_SUPERUSER_PASSWORD>"}'
```

## 6. Rollback

If the healthcheck fails or the site misbehaves:

1. Keep the old compose file and image (do not delete them during the swap).
2. Stop the new container: `docker compose down` (new backend dir).
3. From the old monolith directory: `docker compose up -d` — the old container
   serves `127.0.0.1:8000` again on the same port, tunnel intact.
4. Restore data if needed from the timestamped `db.sqlite3.bak.*` file.

## Notes

- Fresh DB by design: no legacy rows are migrated. Old data remains in the
  timestamped backup only.
- Static files are collected into `./staticfiles` (volume) and served by
  WhiteNoise from the gunicorn workers.
- `docker compose logs -f` is the first stop when debugging a container that
  exits or fails its healthcheck.