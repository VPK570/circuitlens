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
    environment: str = Field(default="development")
    debug: bool = Field(default=True)
    api_v1_prefix: str = "/api/v1"
    api_key: str = Field(default="", description="Leave empty to disable auth in dev.")
    log_level: str = Field(default="INFO")

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000

    # --- Google AI Studio ---
    google_api_key: str = Field(..., description="Google AI Studio API key")
    gemini_model: str = Field(default="gemini-1.5-pro", description="Gemini model for chatbot")
    gemini_verification_model: str = Field(default="gemini-1.5-flash", description="Faster model for verification")

    # --- SurrealDB ---
    surrealdb_url: str = Field(default="ws://localhost:8000/rpc")
    surrealdb_user: str = Field(default="root")
    surrealdb_pass: str = Field(default="root")
    surrealdb_namespace: str = Field(default="circuitlens")
    surrealdb_database: str = Field(default="main")

    # --- Redis (Celery broker/backend + chat/session cache) ---
    redis_url: str = "redis://localhost:6379/0"
    redis_chat_ttl_seconds: int = 3600

    # --- Celery ---
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None
    celery_task_time_limit_seconds: int = 300

    # --- Object storage for uploaded images / weights ---
    storage_backend: str = "local"
    local_storage_path: str = "./storage"
    s3_bucket: str | None = None
    s3_region: str | None = None
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None

    # --- ML pipeline ---
    ml_device: str = "cpu"
    ml_inference_mode: str = "in_process"
    ml_inference_service_url: str | None = None
    model_weights_dir: str = Field(default="app/ml_models/weights")
    component_detector_weights: str = Field(default="component_detector.pt")
    leg_detector_weights: str = Field(default="leg_detector.pt")
    wire_segmenter_weights: str = Field(default="wire_segmenter.pt")
    yolo_inference_confidence: float = Field(default=0.5)

    # Confidence thresholds
    vlm_fallback_confidence_threshold: float = 0.6
    human_review_confidence_threshold: float = 0.4

    # --- VLM fallback (Gemini Vision) ---
    vlm_provider: str = "google"
    vlm_model_name: str = "gemini-2.0-flash"
    vlm_api_key: str | None = None
    vlm_max_batch_size: int = 10

    # --- LLM verification (post-netlist sanity check, Gemini) ---
    llm_verification_enabled: bool = True
    llm_verification_model: str = "gemini-1.5-flash"

    # --- RAG chatbot ---
    chat_history_max_turns: int = 20

    # --- SPICE simulation ---
    spice_engine: str = "ngspice"
    spice_timeout_seconds: int = 30
    spice_default_temp_celsius: float = 27.0

    # --- Auth (placeholder) ---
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
    return Settings()


settings = get_settings()
