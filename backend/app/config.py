from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./skillbridge.sqlite3"
    jwt_secret: str = "local-demo-secret-change-before-deployment"
    access_token_minutes: int = 60
    demo_customer_password: str = "Customer123!"
    demo_provider_password: str = "Provider123!"
    demo_admin_password: str = "Admin123!"
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

settings = Settings()
