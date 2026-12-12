from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="RECALL_")

    # SQLite for local runs; set RECALL_DATABASE_URL=postgresql+psycopg://... in production
    database_url: str = "sqlite:///./recall.db"
    # Pause with no keypad in "Number + sum" mode, in milliseconds
    hold_ms: int = 4000
    # Network/clock slack when checking that an answer did not come too early
    timing_slack_ms: int = 600
    # A round left unanswered this long can no longer be answered
    round_ttl_s: int = 180
    # Rounds in the daily challenge before it ends even without a miss
    daily_max_rounds: int = 9
    # Comma-separated origins allowed to call the API from a browser (the web page itself needs none)
    cors_origins: str = ""


settings = Settings()
