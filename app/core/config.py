from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "FastAPI_new"
    DATABASE_URL: str = "sqlite:///./crm.db"


settings = Settings()
