import os
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Config:
    token: str
    base_url: str
    db_path: str

    @classmethod
    def from_env(cls) -> "Config":
        token = os.environ.get("TELEGRAM_TOKEN", "").strip()
        if not token:
            raise ValueError("Set TELEGRAM_TOKEN")
        base_url = (
            os.environ.get("TELEGRAM_BASE_URL", "https://api.telegram.org")
            .strip()
            .rstrip("/")
        )
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("TELEGRAM_BASE_URL must be an HTTP(S) URL")
        if parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise ValueError(
                "TELEGRAM_BASE_URL must not contain credentials or a query"
            )
        db_path = os.environ.get("DB_PATH", "data/orders.sqlite3").strip()
        if not db_path:
            raise ValueError("DB_PATH must not be empty")
        return cls(token=token, base_url=base_url, db_path=db_path)
