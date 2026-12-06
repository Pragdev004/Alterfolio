from uuid import UUID

from pydantic import SecretStr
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
    public_base_url: str = "http://127.0.0.1:8000"  # where a broker sends the browser back after login (Feature 033); register it at the broker
    frontend_url: str = "http://localhost:5173"  # where that callback then lands the user (the app screen)
    # Alterfolio's OWN registered app per broker (Feature 033), set once in backend/.env: users never type a key, they only log in at the broker.
    zerodha_api_key: str | None = None
    zerodha_api_secret: SecretStr | None = None
    broker_autosync: bool = True  # sync authorised brokers once a minute while the market is open (Feature 033)
    # Sign-in (Feature 034). Optional: with no cookie the app is the single local user, as before, unless auth_required is set.
    otp_provider: str = "console"  # "console" prints the code in the server window (free, local only); "live" uses the SMTP / Twilio settings below
    auth_secret: SecretStr | None = None  # keys the code hashes; unset = a random per-process secret (pending codes do not survive a restart)
    auth_cookie_secure: bool = False  # set true behind HTTPS
    auth_required: bool = False  # true = no cookie means 401 on user routes (use this on any server other people can reach)
    smtp_host: str | None = None  # Gmail: smtp.gmail.com with an App Password; set smtp_host and smtp_from (and user, password) for email delivery
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None
    twilio_account_sid: str | None = None  # set these three to turn SMS delivery on
    twilio_auth_token: SecretStr | None = None
    twilio_from: str | None = None
    quote_stale_after_days: int = 7  # a quote older than this is reported STALE and not valued
    market_timeout_seconds: float = 3.0
