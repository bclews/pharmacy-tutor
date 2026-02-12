import os


class Settings:
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    INVITE_CODES: str = os.getenv("INVITE_CODES", "")
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", "/data/pharmacy_tutor.db")
    TEMPLATES_DIR: str = os.getenv("TEMPLATES_DIR", "/templates")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"


settings = Settings()
