
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # Hugging Face configuration
    hf_token: str = ""
    model_id: str = "Qwen/Qwen2.5-7B-Instruct"

    # Optional OpenAI-compatible endpoint (e.g., Ollama http://localhost:11434/v1)
    llm_base_url: str = ""
    llm_api_key: str = ""

    # LLM configuration
    max_llm_retries: int = 3
    llm_timeout: int = 60

    # Application paths
    output_dir: Path = PROJECT_ROOT / "outputs"
    examples_dir: Path = PROJECT_ROOT / "examples"

    # Input and output files
    project_description_file: Path = PROJECT_ROOT / "project_description.txt"
    project_profile_file: Path = PROJECT_ROOT / "project_profile.json"
    billing_file: Path = PROJECT_ROOT / "outputs" / "mock_billing.json"
    report_file: Path = PROJECT_ROOT / "outputs" / "cost_optimization_report.json"

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
