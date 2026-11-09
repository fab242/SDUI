"""Startet SDUI Termine-Chat mit Home-Assistant-App-Optionen."""
from __future__ import annotations
import json
import os
from pathlib import Path

options = json.loads(Path("/data/options.json").read_text(encoding="utf-8"))

def value(name: str, default="") -> str:
    return str(options.get(name, default)).strip()

mapping = {
    "WAHA_URL": "waha_url",
    "WAHA_SESSION": "waha_session",
    "WAHA_TERMINE_CHAT_ID": "waha_termine_chat_id",
    "WAHA_APIKEY": "waha_apikey",
    "POLL_SECONDS": "poll_seconds",
    "DRY_RUN": "dry_run",
    "DRY_RUN_SEND_TO_FABIAN": "dry_run_send_to_fabian",
    "WAHA_FABIAN_CHAT_ID": "waha_fabian_chat_id",
    "WAHA_TEST_CHAT_ID": "waha_test_chat_id",
    "TEST_BUTTON_ENTITY": "test_button_entity",
    "SEND_EXISTING_ON_FIRST_RUN": "send_existing_on_first_run",
    "RESEND_ALL_NOW": "resend_all_now",
}
for environment, option in mapping.items():
    os.environ[environment] = value(option)

supervisor_token = os.environ.get("SUPERVISOR_TOKEN", "").strip()
configured_token = value("ha_token")
if supervisor_token:
    os.environ["HA_URL"] = "http://supervisor/core"
    os.environ["HA_TOKEN"] = supervisor_token
else:
    os.environ["HA_URL"] = value("ha_url", "http://homeassistant:8123").rstrip("/")
    os.environ["HA_TOKEN"] = configured_token

os.environ["DATA_DIR"] = "/data"
os.environ["PYTHONUNBUFFERED"] = "1"
os.environ["TZ"] = "Europe/Berlin"

if not os.environ["HA_TOKEN"]:
    raise SystemExit("HA-Zugriffstoken fehlt.")
if value("dry_run_send_to_fabian", "false").lower() in {"1", "true", "yes", "on"}:
    if value("dry_run", "true").lower() not in {"1", "true", "yes", "on"}:
        print("Testversand an die Testgruppe wird ignoriert, weil Dry Run ausgeschaltet ist.", flush=True)
    elif not (value("waha_test_chat_id") or value("waha_fabian_chat_id")):
        raise SystemExit("Testversand ist aktiv, aber weder Test-Chat-ID noch Fabian-Chat-ID ist gesetzt.")

os.execvp("python", ["python", "/app/app.py"])
