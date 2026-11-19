"""Übersetzt die sicheren HA-App-Optionen in die bestehende ENV-Konfiguration."""
from __future__ import annotations

import json
import os
from pathlib import Path


def value(options: dict, key: str, default: str = "") -> str:
    return str(options.get(key, default)).strip()


options_file = Path("/data/options.json")
if not options_file.exists():
    raise SystemExit("App-Konfiguration fehlt: /data/options.json")
options = json.loads(options_file.read_text(encoding="utf-8"))

mapping = {
    "PLAN_URL": "plan_url",
    "SCHOOL_USER": "school_user",
    "SCHOOL_PASS": "school_pass",
    "KLASSE": "klasse",
    "PLAN_NEXT_DAY_FROM": "plan_next_day_from",
    "CHECK_WINDOW_STARTS": "check_window_starts",
    "CHECK_WINDOW_MINUTES": "check_window_minutes",
    "CHECK_INTERVAL_MINUTES": "check_interval_minutes",
    "RUN_AT_START": "run_at_start",
    "NOTIFY_ALWAYS": "notify_always",
    "NOTIFY_ON_EMPTY": "notify_on_empty",
    "DUMP_RAW": "dump_raw",
    "VERBOSE": "verbose",
    "WA_PROVIDER": "wa_provider",
    "WAHA_URL": "waha_url",
    "WAHA_SESSION": "waha_session",
    "WAHA_CHAT_ID": "waha_chat_id",
    "WAHA_TEST_CHAT_ID": "waha_test_chat_id",
    "WAHA_PRODUCTION_ENABLED": "waha_production_enabled",
    "WAHA_APIKEY": "waha_apikey",
}
for environment, key in mapping.items():
    os.environ[environment] = value(options, key)

os.environ.update({
    "PYTHONUNBUFFERED": "1",
    "TZ": "Europe/Berlin",
    "DATA_DIR": "/data",
    "HTTP_ENABLED": "true",
    "HTTP_PORT": "8199",
    "HA_URL": "http://supervisor/core",
    "HA_TOKEN": os.environ.get("SUPERVISOR_TOKEN", ""),
})

if not os.environ["SCHOOL_USER"] or not os.environ["SCHOOL_PASS"]:
    raise SystemExit("Schulzugang fehlt. Bitte school_user und school_pass konfigurieren.")

print(
    "Vertretungsplan-App bereit: Status unter Port 8199, "
    f"Prüffenster {os.environ['CHECK_WINDOW_STARTS']}.",
    flush=True,
)
os.execvp("python", ["python", "/app/vertretungsplan.py"])
