"""Startet die Bridge mit den sicheren Home-Assistant-Add-on-Optionen."""
from __future__ import annotations

import json
import os
from pathlib import Path


def option(options: dict, name: str, default: str = "") -> str:
    value = options.get(name, default)
    return str(value).strip()


options_file = Path("/data/options.json")
if not options_file.exists():
    raise SystemExit("Add-on-Konfiguration fehlt: /data/options.json")
options = json.loads(options_file.read_text(encoding="utf-8"))

mapping = {
    "SDUI_SLINK": "slink",
    "SDUI_INTERVAL": "interval",
    "SDUI_DAYS_AHEAD": "days_ahead",
    "SDUI_ENTITY_PREFIX": "entity_prefix",
    "SDUI_LOG_LEVEL": "log_level",
    "ACCOUNT_1_NAME": "kind_name",
    "ACCOUNT_1_USER": "kind_username",
    "ACCOUNT_1_PASSWORD": "kind_password",
    "ACCOUNT_1_TIMETABLE_ID": "kind_timetable_id",
    "ACCOUNT_2_NAME": "adult_name",
    "ACCOUNT_2_USER": "adult_username",
    "ACCOUNT_2_PASSWORD": "adult_password",
    "INFOPOINT_URL": "infopoint_url",
    "INFOPOINT_USERNAME": "infopoint_username",
    "INFOPOINT_PASSWORD": "infopoint_password",
    "INFOPOINT_ACCOUNT_SLUG": "infopoint_account_slug",
    "SDUI_NEWS_ACCOUNT_SLUG": "news_account_slug",
    "SDUI_NEWS_USER_ID": "news_user_id",
    "SDUI_CLASSBOOK_ID": "classbook_id",
    "SDUI_CLASSBOOK_FALLBACK_COURSE_ID": "classbook_fallback_course_id",
    "SDUI_CLOUD_FALLBACK_KIND_ID": "kind_cloud_id",
    "SDUI_CLOUD_FALLBACK_ERWACHSENER_ID": "adult_cloud_id",
    "SDUI_USER_FALLBACK_KIND_ID": "kind_user_id",
    "SDUI_USER_FALLBACK_ERWACHSENER_ID": "adult_user_id",
}
for environment, key in mapping.items():
    os.environ[environment] = option(options, key)

supervisor_token = os.environ.get("SUPERVISOR_TOKEN", "").strip()
configured_token = option(options, "ha_token")

# Add-ons with homeassistant_api receive a Supervisor token.  This token is
# valid at the Supervisor proxy (/core), not at Home Assistant Core directly.
# A manually configured long-lived token remains a fallback for non-standard
# installations.
if supervisor_token:
    ha_url = "http://supervisor/core"
    ha_token = supervisor_token
    token_source = "Supervisor"
else:
    ha_url = option(options, "ha_url", "http://homeassistant:8123")
    ha_token = configured_token
    token_source = "Add-on-Konfiguration"

os.environ.update({
    "ACCOUNT_1_ROLE": "kind",
    "ACCOUNT_2_ROLE": "erwachsener",
    "PYTHONUNBUFFERED": "1",
    "PYTHONPATH": "/app",
    "TZ": "Europe/Berlin",
    "SDUI_STATE_DIR": "/data",
    "HA_URL": ha_url,
    "HA_TOKEN": ha_token,
})

if not os.environ["HA_TOKEN"]:
    raise SystemExit("HA-Token fehlt. Bitte in der Add-on-Konfiguration eintragen.")

print(
    f"HA-API: {ha_url}/api/ (Zugang: {token_source}; Token ist gesetzt)",
    flush=True,
)

os.execvp("python", ["python", "-m", "app.main"])
