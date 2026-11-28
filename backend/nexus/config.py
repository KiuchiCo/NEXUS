from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="NEXUS_", extra="ignore")

    database_url: str = "postgresql+psycopg://nexus:nexus@127.0.0.1:5433/nexus"
    # Signs session tokens and encrypts stored credentials. Must be set in production.
    secret_key: str = "dev-insecure-change-me"
    token_ttl_hours: int = 24 * 7
    data_dir: Path = ROOT / "backend" / "data"
    max_upload_mb: int = 20
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # Embeddings are always computed locally so memory text never leaves the machine for indexing.
    embedding_backend: str = "ollama"  # ollama | hash
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_embed_model: str = "nomic-embed-text"
    embedding_dim: int = 768
    scheduler_enabled: bool = True
    # Directories the Files integration may import from (comma separated).
    files_roots: str = str(Path.home() / "Documents")


settings = Settings()

if not settings.secret_key or settings.secret_key == "dev-insecure-change-me":
    # The default is public in this repo; persist a random key on first start instead.
    import os
    import secrets
    settings.secret_key = secrets.token_urlsafe(48)
    env = ROOT / ".env"
    with open(env, "a") as f:
        f.write(f"\nNEXUS_SECRET_KEY={settings.secret_key}\n")
    os.chmod(env, 0o600)
