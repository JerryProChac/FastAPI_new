from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "FastAPI_new"
    DATABASE_URL: str = "sqlite:///./crm.db"

    # Optional: enables the LLM-backed command parser (app/command/llm_interpreter.py).
    # Falls back to the deterministic rule-based grammar when unset.
    ANTHROPIC_API_KEY: str | None = None
    COMMAND_LLM_MODEL: str = "claude-opus-5"

    # Optional: runs the self-correcting learning cycle on a fixed interval
    # (app/core/scheduler.py). Unset by default — /learning/run must be
    # triggered manually (e.g. by an external cron) until this is set.
    LEARNING_CYCLE_INTERVAL_MINUTES: int | None = None


settings = Settings()
