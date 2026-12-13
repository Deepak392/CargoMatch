from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    postgres_password: str = "local_dev_postgres"
    neo4j_password: str = "local_dev_neo4j"
    postgres_host: str = "postgres"
    cloud_demo_database_url: str = ""
    neo4j_uri: str = "bolt://neo4j:7687"
    redis_url: str = "redis://redis:6379/0"
    frontend_origin: str = "http://localhost:3000"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/auth/google/callback"
    dispatch_osrm_url: str = ""
    dispatch_intercity_enabled: bool = False
    google_routes_api_key: str = ""
    driver_portal_origin: str = ""
    vapid_private_key: str = ""
    vapid_public_key: str = ""
    vapid_subject: str = ""
    admin_token: str = ""
    gemini_api_key: str = ""
    gemini_model: str = ""
    llm_timeout_s: float = 20.0

    @property
    def google_sign_in_enabled(self):
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def database_url(self):
        if self.cloud_demo_database_url:
            return make_url(self.cloud_demo_database_url).set(drivername="postgresql+psycopg")
        return URL.create("postgresql+psycopg", username="cargo", password=self.postgres_password, host=self.postgres_host, database="cargomatch")

settings = Settings()
