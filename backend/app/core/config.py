from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")
    postgres_password: str = "local_dev_postgres"
    neo4j_password: str = "local_dev_neo4j"
    postgres_host: str = "postgres"
    neo4j_uri: str = "bolt://neo4j:7687"
    redis_url: str = "redis://redis:6379/0"
    frontend_origin: str = "http://localhost:3000"
    admin_token: str = ""
    gemini_api_key: str = ""
    gemini_model: str = ""
    llm_timeout_s: float = 20.0

    @property
    def database_url(self):
        return URL.create("postgresql+psycopg", username="cargo", password=self.postgres_password, host=self.postgres_host, database="cargomatch")

settings = Settings()
