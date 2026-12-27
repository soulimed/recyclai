"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the RECYCLAI API."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "RECYCLAI"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True

    api_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    database_url: str = (
        "postgresql+psycopg2://recyclai:recyclai@localhost:5432/recyclai"
    )

    upload_dir: str = "./data/uploads"
    max_upload_size_mb: int = 25
    report_dir: str = ""  # empty → {upload_dir}/reports
    vision_storage_dir: str = ""  # empty → vision_artifact_dir

    # Phase 7B authentication — JWT secret MUST be set for shared deployment
    # Empty secret is rejected at startup when environment != development
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    auth_cookie_secure: bool = False

    # Phase 6B assistant — optional LLM (never commit secrets; default none)
    openai_api_key: str = ""
    llm_provider: str = "none"  # none | openai | openai_compatible
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = ""  # optional OpenAI-compatible base URL
    llm_timeout_seconds: float = 30.0
    assistant_enable_llm_polish: bool = False  # if true and provider configured, polish wording only

    # Optional Phase 2 external providers (empty = disabled)
    manufacturer_api_key: str = ""
    manufacturer_api_base_url: str = ""
    component_db_api_key: str = ""
    datasheet_api_key: str = ""

    # Phase 4A vision — never silently download large weights
    vision_artifact_dir: str = "./data/vision/artifacts"
    vision_dataset_dir: str = "./data/vision"
    vision_yolo_weights: str = ""  # path to custom PCB-trained .pt; empty = demo (no detections)
    vision_yolo_device: str = "cpu"
    vision_confidence_threshold: float = 0.25
    vision_iou_threshold: float = 0.45
    vision_max_detections: int = 100
    # Phase 8F — inference profile (post-filter; no retraining)
    # baseline_v1 | precision_v1 | path stem under data/vision/inference_profiles/
    vision_inference_profile: str = "precision_v1"
    vision_ocr_enabled: bool = True
    vision_ocr_lang: str = "en"
    vision_demo_mode: bool = True  # when no weights: run pipeline, return 0 detections + label

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
