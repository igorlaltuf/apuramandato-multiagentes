from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MAPA_", env_file=".env", extra="ignore")
    mode: Literal["dummy", "integrated"] = "dummy"
    data_dir: Path = Path("data/runtime")
    sample_dir: Path = Path("data/sample")
    model: str = "gpt-4o-mini"
    auditor_model: str = "gpt-4.1"
    a2a_url: str = ""
    max_revisions: int = 2
    max_context_tokens: int = 5000
    consensus_weights_file: str = ""
    semantic_calibration_file: str = ""
    serve_token: SecretStr = SecretStr("")

    @property
    def database(self) -> Path:
        return self.data_dir / "evidence.db"

    @property
    def checkpoints(self) -> Path:
        return self.data_dir / "checkpoints.db"

    @property
    def public_sources(self) -> Path:
        return self.data_dir / "public_sources.db"
