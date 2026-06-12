from collections.abc import Generator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg2://vsaadmin:VirtualSalesAgent07@kryptos-vsa-postgres.postgres.database.azure.com:5432/ai_sales_agent?sslmode=require"
    auto_create_tables: bool = False

    # Tavus
    tavus_api_key: str = ""
    tavus_persona_id: str = "pcf79cebb1b2"
    tavus_replica_id: str = "r291e545fd67"
    tavus_objectives_id: str = "oe40519aee897"
    tavus_base_url: str = "https://tavusapi.com"

    # Stripe
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_success_url: str = "https://your-app.com/payment/success"
    stripe_cancel_url: str = "https://your-app.com/payment/cancel"

    # JWT Auth
    jwt_secret_key: str = "change-this-to-a-random-secret-key-in-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

engine = create_engine(
    settings.database_url, pool_pre_ping=True, future=True,
    connect_args={"sslmode": "require"},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()