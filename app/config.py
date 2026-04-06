from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://localhost:5432/arcsearch"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # Spotify
    spotify_client_id: str = ""
    spotify_client_secret: str = ""
    spotify_redirect_uri: str = "http://localhost:8000/api/spotify/auth/callback"

    # Anthropic
    anthropic_api_key: str = ""

    # FAISS
    faiss_index_path: str = "./ml/models/arcs.faiss"

    # Auth
    secret_key: str = "change-me-in-production"

    # CORS
    frontend_url: str = "http://localhost:5173"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
