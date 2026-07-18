# Deployment

## Docker

```sh
docker build -t circuitlens-backend .
docker run -p 8000:8000 --env-file .env circuitlens-backend
```

The Dockerfile installs core + simulation deps. ML deps (`torch`, `ultralytics`, `opencv`) are excluded — mount weights separately if needed.

## Docker Compose

```sh
docker compose up --build
```

Services:

| Service | Image | Port | Notes |
|---------|-------|------|-------|
| `api` | build from `Dockerfile` | 8000 | FastAPI app, hot-reloads `./app` in dev |
| `worker` | build from `Dockerfile` | — | Celery worker, `-Q default` |
| `surrealdb` | `surrealdb/surrealdb:latest` | 8001 | In-memory mode (`--user root --pass root`) |
| `redis` | `redis:7-alpine` | 6379 | Broker + chat cache |

## Production Concerns

- Set `ENVIRONMENT=production`, `DEBUG=false`
- Set a strong `SECRET_KEY` and `API_KEY`
- Use a persistent SurrealDB (not `memory` mode — mount a volume or use file backend)
- Set `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` explicitly if not using Redis defaults
- Configure S3 storage via `STORAGE_BACKEND=s3` and the `S3_*` env vars
- ngspice must be installed on the host or in the container for simulation to work
