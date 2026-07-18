# Configuration

All env vars are loaded by Pydantic Settings from `.env`. See `.env.example` for defaults.

## App

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `APP_NAME` | str | `circuitlens-backend` | — |
| `ENVIRONMENT` | str | `development` | `production` disables debug features |
| `DEBUG` | bool | `true` | — |
| `API_V1_PREFIX` | str | `/api/v1` | — |
| `API_KEY` | str | `""` | Leave empty to disable auth in dev |
| `LOG_LEVEL` | str | `INFO` | — |
| `HOST` | str | `0.0.0.0` | Server bind address |
| `PORT` | int | `8000` | Server port |

## Google AI

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `GOOGLE_API_KEY` | str | **required** | Google AI Studio API key |
| `GEMINI_MODEL` | str | `gemini-1.5-pro` | Chatbot model |
| `GEMINI_VERIFICATION_MODEL` | str | `gemini-1.5-flash` | Verification model |

## Database

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `SURREALDB_URL` | str | `ws://localhost:8000/rpc` | SurrealDB connection |
| `SURREALDB_USER` | str | `root` | — |
| `SURREALDB_PASS` | str | `root` | — |
| `SURREALDB_NAMESPACE` | str | `circuitlens` | — |
| `SURREALDB_DATABASE` | str | `main` | — |

## Redis / Celery

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `REDIS_URL` | str | `redis://localhost:6379/0` | Redis + Celery broker fallback |
| `REDIS_CHAT_TTL_SECONDS` | int | `3600` | Chat history TTL |
| `CELERY_BROKER_URL` | str\|null | — | Falls back to `REDIS_URL` |
| `CELERY_RESULT_BACKEND` | str\|null | — | Falls back to `REDIS_URL` |
| `CELERY_TASK_TIME_LIMIT_SECONDS` | int | `300` | — |

## Storage

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `STORAGE_BACKEND` | str | `local` | `local` or `s3` |
| `LOCAL_STORAGE_PATH` | str | `./storage` | Local file path |
| `S3_BUCKET` | str\|null | — | S3 bucket name |
| `S3_REGION` | str\|null | — | — |
| `AWS_ACCESS_KEY_ID` | str\|null | — | — |
| `AWS_SECRET_ACCESS_KEY` | str\|null | — | — |

## ML Pipeline

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `ML_DEVICE` | str | `cpu` | `cpu` or `cuda` |
| `ML_INFERENCE_MODE` | str | `in_process` | `in_process` or `remote` |
| `ML_INFERENCE_SERVICE_URL` | str\|null | — | Remote inference endpoint |
| `MODEL_WEIGHTS_DIR` | str | `app/ml_models/weights` | — |
| `COMPONENT_DETECTOR_WEIGHTS` | str | `component_detector.pt` | — |
| `LEG_DETECTOR_WEIGHTS` | str | `leg_detector.pt` | — |
| `WIRE_SEGMENTER_WEIGHTS` | str | `wire_segmenter.pt` | — |
| `YOLO_INFERENCE_CONFIDENCE` | float | `0.5` | — |
| `VLM_FALLBACK_CONFIDENCE_THRESHOLD` | float | `0.6` | Below this → VLM re-classifies |
| `HUMAN_REVIEW_CONFIDENCE_THRESHOLD` | float | `0.4` | Below this → flagged for human |

## VLM / LLM / Chat / SPICE

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `VLM_PROVIDER` | str | `google` | VLM backend |
| `VLM_MODEL_NAME` | str | `gemini-2.0-flash` | — |
| `VLM_API_KEY` | str\|null | — | Falls back to `GOOGLE_API_KEY` |
| `VLM_MAX_BATCH_SIZE` | int | `10` | — |
| `LLM_VERIFICATION_ENABLED` | bool | `true` | Post-netlist sanity check |
| `LLM_VERIFICATION_MODEL` | str | `gemini-1.5-flash` | — |
| `CHAT_HISTORY_MAX_TURNS` | int | `20` | — |
| `SPICE_ENGINE` | str | `ngspice` | Simulation engine |
| `SPICE_TIMEOUT_SECONDS` | int | `30` | ngspice timeout |
| `SPICE_DEFAULT_TEMP_CELSIUS` | float | `27.0` | Simulation temp |

## Auth

| Variable | Type | Default | Description |
|----------|------|---------|-------------|
| `SECRET_KEY` | str | `change-me-in-production` | JWT signing key |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | int | `1440` | Token expiry |
