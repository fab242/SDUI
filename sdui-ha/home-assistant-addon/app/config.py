"""
config.py - Lädt Accounts aus Umgebungsvariablen.

Ein Account braucht: Name, Rolle, Zugangsdaten, ggf. eine Stundenplan-ID.
Neue Module (Nachrichten, Hausaufgaben, ...) lesen einfach weitere Felder
aus demselben Account-Objekt, ohne dass sich an der Struktur etwas ändert.
"""
from __future__ import annotations
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
def slugify(text: str) -> str:
    text = (text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
                .replace("Ä", "Ae").replace("Ö", "Oe").replace("Ü", "Ue")
                .replace("ß", "ss"))
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return text or "account"
@dataclass
class Account:
    name: str
    role: str
    username: str
    password: str
    timetable_id: str | None = None
    slug: str = field(init=False)
    def __post_init__(self) -> None:
        self.slug = slugify(self.name)
@dataclass
class Settings:
    slink: str
    ha_url: str
    ha_token: str
    interval: int
    state_dir: Path
    entity_prefix: str
    accounts: list[Account]
    days_ahead: int = 7
    infopoint_url: str = ""
    infopoint_username: str = ""
    infopoint_password: str = ""
    infopoint_account_slug: str = ""
    news_account_slug: str = ""
    news_user_id: str = ""
def _account_from_env(index: int) -> Account | None:
    prefix = f"ACCOUNT_{index}_"
    name = os.getenv(prefix + "NAME")
    if not name:
        return None
    role = os.getenv(prefix + "ROLE", "kind").strip().lower()
    if role not in ("kind", "erwachsener"):
        raise ValueError(
            f"{prefix}ROLE muss 'kind' oder 'erwachsener' sein, ist: {role!r}"
        )
    username = os.getenv(prefix + "USER", "")
    password = os.getenv(prefix + "PASSWORD", "")
    if not username or not password:
        raise ValueError(f"{prefix}USER / {prefix}PASSWORD fehlen für Account {name!r}.")
    timetable_id = os.getenv(prefix + "TIMETABLE_ID")
    if role == "kind" and not timetable_id:
        raise ValueError(
            f"{prefix}TIMETABLE_ID fehlt für Kind-Account {name!r}. "
            f"Steht in der URL https://sdui.app/timetable/users/<ID>"
        )
    return Account(
        name=name.strip(),
        role=role,
        username=username,
        password=password,
        timetable_id=timetable_id,
    )
def load_settings() -> Settings:
    accounts: list[Account] = []
    index = 1
    while True:
        acc = _account_from_env(index)
        if acc is None:
            break
        accounts.append(acc)
        index += 1
    if not accounts:
        raise SystemExit(
            "Keine Accounts konfiguriert. Mindestens ACCOUNT_1_NAME / "
            "ACCOUNT_1_ROLE / ACCOUNT_1_USER / ACCOUNT_1_PASSWORD setzen."
        )
    slugs = [a.slug for a in accounts]
    if len(slugs) != len(set(slugs)):
        raise SystemExit(f"Account-Namen ergeben doppelte IDs: {slugs}. Bitte eindeutiger benennen.")
    ha_token = os.getenv("HA_TOKEN", "")
    if not ha_token:
        raise SystemExit("HA_TOKEN fehlt.")
    return Settings(
        slink=os.getenv("SDUI_SLINK", ""),
        ha_url=os.getenv("HA_URL", "http://homeassistant.local:8123").rstrip("/"),
        ha_token=ha_token,
        interval=int(os.getenv("SDUI_INTERVAL", "900")),
        state_dir=Path(os.getenv("SDUI_STATE_DIR", "/data")),
        entity_prefix=os.getenv("SDUI_ENTITY_PREFIX", "sdui"),
        accounts=accounts,
        days_ahead=int(os.getenv("SDUI_DAYS_AHEAD", "7")),
        infopoint_url=os.getenv("INFOPOINT_URL", "").rstrip("/") + "/",
        infopoint_username=os.getenv("INFOPOINT_USERNAME", ""),
        infopoint_password=os.getenv("INFOPOINT_PASSWORD", ""),
        infopoint_account_slug=os.getenv("INFOPOINT_ACCOUNT_SLUG", ""),
        news_account_slug=os.getenv("SDUI_NEWS_ACCOUNT_SLUG", "").strip(),
        news_user_id=os.getenv("SDUI_NEWS_USER_ID", "").strip(),
    )
