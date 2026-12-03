from uuid import UUID

from pydantic_settings import BaseSettings, SettingsConfigDict

# The single local user (U7). Real auth later replaces the get_current_user_id dependency only.
DEFAULT_USER_ID = UUID("00000000-0000-0000-0000-000000000001")


class Settings(BaseSettings):
    """No field is required: tests and /health run with no .env and no database."""

    model_config = SettingsConfigDict(env_prefix="ALTERFOLIO_", env_file=".env", extra="ignore")

    database_url: str | None = None
    user_id: UUID = DEFAULT_USER_ID
    ledger_corporate_actions_path: str = "config/ledger_corporate_actions.toml"  # relative to the working dir (backend/)
    statutory_charges_path: str = "config/statutory_charges.toml"  # rates for the net-of-charges view (Feature 017)
    config_dir: str = "config"  # universe and reviewed corporate-action files (Feature 020)
    reference_dir: str = "data/reference"  # niftyindices constituent files, fetched by scripts/fetch_reference.py
    fundamentals_dir: str = "data/reference/fundamentals"  # statement records written by scripts/fetch_fundamentals.py (Feature 020)
    benchmarks_path: str = "config/benchmarks.toml"  # 10-year G-Sec yield for the earnings-yield check (Feature 021)
    quote_stale_after_days: int = 7  # a quote older than this is reported STALE and not valued
    market_timeout_seconds: float = 3.0
