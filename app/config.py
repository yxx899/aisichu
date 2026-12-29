from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env",),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    dashscope_api_key: str = ""
    qwen_model: str = "qwen-plus"
    qwen_vl_model: str = "qwen-vl-plus"
    tavily_api_key: str = ""

    jwt_secret: str = "photo-solver-jwt-secret-change-me"
    jwt_expire_days: int = 7

    sqlite_path: str = str(ROOT_DIR / "data" / "app.db")
    checkpoint_path: str = str(ROOT_DIR / "data" / "checkpoints.db")
    uploads_dir: str = str(ROOT_DIR / "uploads")

    oss_access_key_id: str = ""
    oss_access_key_secret: str = ""
    oss_bucket: str = ""
    oss_endpoint: str = "oss-cn-beijing.aliyuncs.com"
    oss_region: str = "cn-beijing"

    backend_public_base: str = "http://127.0.0.1:8001"

    @property
    def oss_enabled(self) -> bool:
        return bool(
            self.oss_access_key_id
            and self.oss_access_key_secret
            and self.oss_bucket
        )


settings = Settings()
