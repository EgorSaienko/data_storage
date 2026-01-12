from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://user:password@localhost:5432/traveler_db"
    host: str = "0.0.0.0"
    port: int = 4567
    
    class Config:
        env_file = ".env"


settings = Settings()
