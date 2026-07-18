from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    app_name: str = "circuitlens-backend"
    environment: str = Field(default="development")  # development | staging | production
    debug: bool = Field(default=True)
    api_v1_prefix: str = "/api/v1"

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000

    # --- SurrealDB ---
    surreal_url: str = "ws://localhost:8000/rpc"
    surreal_user: str = "root"
    surreal_password: str = "root"
    surreal_namespace: str = "circuitlens"
    surreal_database: str = "main"

    # --- Redis (Celery broker/backend + chat/session cache) ---
    redis_url: str = "redis://localhost:6379/0"
    redis_chat_ttl_seconds: int = 60 * 60 * 24 * 7  # 7 days

    # --- Celery ---
    celery_broker_url: str | None = None  # falls back to redis_url if unset
    celery_result_backend: str | None = None  # falls back to redis_url if unset
    celery_task_time_limit_seconds: int = 300

    # --- Object storage for uploaded images / weights ---
    storage_backend: str = "local"  # local | s3
    local_storage_path: str = "./storage"
    s3_bucket: str | None = None
    s3_region: str | None = None
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None

    # --- ML pipeline ---
    ml_weights_dir: str = "./app/ml_models/weights"
    component_detector_model: str = "yolov8n-components-v1.pt"
    wire_segmenter_model: str = "unet-wires-v1.pt"
    leg_detector_model: str = "yolov8n-pose-legs-v1.pt"
    ml_device: str = "cpu"  # cpu | cuda | mps
    ml_inference_mode: str = "in_process"  # in_process | remote_service
    ml_inference_service_url: str | None = None  # required if remote_service

    # Confidence thresholds — drive VLM-fallback / human-review routing.
    # Anything below this triggers a VLM check; below human_review_threshold
    # additionally gets flagged needs_review for the editor.
    vlm_fallback_confidence_threshold: float = 0.6
    human_review_confidence_threshold: float = 0.4

    # --- VLM fallback ---
    vlm_provider: str = "anthropic"  # anthropic | openai | self_hosted
    vlm_model_name: str = "claude-sonnet-4-6"
    vlm_api_key: str | None = None
    vlm_max_batch_size: int = 10  # crops per single VLM call, cost control

    # --- LLM verification (post-netlist sanity check) ---
    llm_verification_enabled: bool = True
    llm_verification_model: str = "claude-sonnet-4-6"

    # --- RAG chatbot ---
    chat_history_max_turns: int = 20

    # --- SPICE simulation ---
    spice_engine: str = "ngspice"  # ngspice | pyspice
    spice_timeout_seconds: int = 30
    spice_default_temp_celsius: float = 27.0

    # --- Auth (placeholder, add when needed) ---
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 60 * 24

    @property
    def effective_celery_broker_url(self) -> str:
        return self.celery_broker_url or self.redis_url

    @property
    def effective_celery_result_backend(self) -> str:
        return self.celery_result_backend or self.redis_url

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — import this, not Settings() directly,
    so env is parsed once per process."""
    return Settings()


settings = get_settings()
