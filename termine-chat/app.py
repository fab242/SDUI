#!/usr/bin/env python3
"""Eigener SDUI-Termine-Chat: liest sensor.sdui_termine aus HA und sendet neue Termine einzeln via WAHA."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path

import requests


def env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or not value.strip():
        raise SystemExit(f"FEHLER: {name} ist nicht gesetzt.")
    return value.strip()


HA_URL = env("HA_URL").rstrip("/")
HA_TOKEN = env("HA_TOKEN")
WAHA_URL = env("WAHA_URL").rstrip("/")
WAHA_SESSION = env("WAHA_SESSION", "default")
WAHA_TERMINE_CHAT_ID = env("WAHA_TERMINE_CHAT_ID")
WAHA_APIKEY = os.getenv("WAHA_APIKEY", "").strip()
POLL_SECONDS = max(60, int(os.getenv("POLL_SECONDS", "300")))
DRY_RUN = os.getenv("DRY_RUN", "true").lower() in {"1", "true", "yes", "on"}
DRY_RUN_SEND_TO_FABIAN = os.getenv("DRY_RUN_SEND_TO_FABIAN", "false").lower() in {"1", "true", "yes", "on"}
WAHA_FABIAN_CHAT_ID = os.getenv("WAHA_FABIAN_CHAT_ID", "").strip()
SEND_EXISTING_ON_FIRST_RUN = os.getenv("SEND_EXISTING_ON_FIRST_RUN", "false").lower() in {"1", "true", "yes", "on"}
RESEND_ALL_NOW = os.getenv("RESEND_ALL_NOW", "false").lower() in {"1", "true", "yes", "on"}
STATE_FILE = Path(os.getenv("DATA_DIR", "/data")) / "state.json"
# Obergrenze der Versandhistorie. IDs aktuell vorhandener Termine werden nie verworfen,
# sonst gelten sie beim naechsten Lauf wieder als neu und werden erneut gesendet.
MAX_SENT_KEYS = max(1000, int(os.getenv("MAX_SENT_KEYS", "5000")))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("termine-chat")


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def set_status(status: str, **attributes: object) -> None:
    """Aktualisiert den vom Dashboard verwendeten Statussensor."""
    payload = {
        "state": status,
        "attributes": {
            "friendly_name": "SDUI Termine-Chat",
            "icon": "mdi:message-check-outline",
            "dry_run": DRY_RUN,
            "testversand_an_fabian": DRY_RUN_SEND_TO_FABIAN,
            "last_update": datetime.now().astimezone().isoformat(timespec="seconds"),
            **attributes,
        },
    }
    try:
        response = requests.post(
            f"{HA_URL}/api/states/sensor.termine_chat_status",
            json=payload,
            headers={"Authorization": f"Bearer {HA_TOKEN}"},
            timeout=20,
        )
        response.raise_for_status()
    except Exception as error:  # noqa: BLE001
        log.warning("Statussensor konnte nicht aktualisiert werden: %s", error)


def event_key(event: dict) -> str:
    raw = str(event.get("id") or "")
    if raw:
        return raw
    payload = "|".join(str(event.get(key) or "") for key in ("titel", "beginn", "ende", "beschreibung"))
    return hashlib.sha256(payload.encode()).hexdigest()


def format_date(value: str) -> str:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone().strftime("%d.%m.%Y")
    except Exception:
        return value or "Unbekannt"


WHATSAPP_RELEVANT = re.compile(
    r"\b(?:kurztest|test(?:s)?|klassenarbeit(?:en)?|klausur(?:en)?|"
    r"prüfung(?:en)?|pruefung(?:en)?|lernkontrolle(?:n)?|"
    r"hausaufgabe(?:n)?|abgabe(?:termin(?:e)?)?|abgeben|abgegeben|"
    r"einreichen|einzureichen)\b",
    re.IGNORECASE,
)


def is_whatsapp_relevant(event: dict) -> bool:
    if str(event.get("typ") or "").casefold() == "hausaufgabe":
        return True
    text = " ".join((
        str(event.get("titel") or ""),
        str(event.get("beschreibung") or ""),
    ))
    return bool(WHATSAPP_RELEVANT.search(text))


def format_message(event: dict) -> str:
    description = str(event.get("beschreibung") or "").strip() or "Keine weitere Beschreibung."
    return "\n".join((
        f"*Datum:* {format_date(str(event.get('beginn') or ''))}",
        f"*Termin:* {event.get('titel') or 'Ohne Titel'}",
        f"*Beschreibung:* {description}",
    ))


def get_events() -> list[dict]:
    response = requests.get(
        f"{HA_URL}/api/states/sensor.sdui_termine",
        headers={"Authorization": f"Bearer {HA_TOKEN}"}, timeout=20,
    )
    response.raise_for_status()
    events = response.json().get("attributes", {}).get("termine", [])
    return [event for event in events if isinstance(event, dict)]


def _send_to_chat(chat_id: str, text: str) -> None:
    headers = {"Content-Type": "application/json"}
    if WAHA_APIKEY:
        headers["X-Api-Key"] = WAHA_APIKEY
    response = requests.post(
        f"{WAHA_URL}/api/sendText",
        json={"session": WAHA_SESSION, "chatId": chat_id, "text": text},
        headers=headers, timeout=30,
    )
    response.raise_for_status()


def send_message(text: str) -> None:
    if DRY_RUN:
        log.info("DRY_RUN: würde an den Termine-Chat senden: %s", text.replace("\n", " | "))
        if DRY_RUN_SEND_TO_FABIAN:
            if not WAHA_FABIAN_CHAT_ID:
                log.warning("DRY_RUN-Testversand aktiv, aber WAHA_FABIAN_CHAT_ID fehlt.")
                return
            _send_to_chat(WAHA_FABIAN_CHAT_ID, text)
            log.info("DRY_RUN-Testnachricht an Fabian Herz gesendet.")
        return
    _send_to_chat(WAHA_TERMINE_CHAT_ID, text)


def trim_sent_keys(known: list[str], current: set[str]) -> list[str]:
    """Begrenzt die Historie, ohne IDs aktuell vorhandener Termine zu verwerfen.

    Entfernt werden nur die aeltesten Eintraege, die im Sensor nicht mehr vorkommen.
    """
    overflow = len(known) - MAX_SENT_KEYS
    if overflow <= 0:
        return known
    kept: list[str] = []
    for key in known:
        if overflow > 0 and key not in current:
            overflow -= 1
            continue
        kept.append(key)
    return kept


def run_once() -> None:
    state = load_state()
    if RESEND_ALL_NOW and not state.get("resend_all_now_consumed"):
        state["sent_event_keys"] = []
        state["resend_all_now_consumed"] = True
        save_state(state)
        log.info("Einmaliger Neuversand aktiviert: Versandhistorie wurde zurückgesetzt.")
    elif not RESEND_ALL_NOW and state.pop("resend_all_now_consumed", None) is not None:
        save_state(state)
        log.info("Einmaliger Neuversand ist wieder bereit.")
    # Reihenfolge erhalten (aelteste zuerst), Duplikate entfernen.
    known: list[str] = list(dict.fromkeys(str(k) for k in state.get("sent_event_keys", [])))
    sent = set(known)
    events = get_events()
    keys = {event_key(event) for event in events}
    if not events:
        # Leerer oder unvollstaendiger Sensor: Historie nicht anfassen, sonst wuerde
        # spaeter alles erneut gesendet.
        log.warning("Keine Termine vom Sensor erhalten - Versandhistorie bleibt unveraendert.")
        return
    if not state and not SEND_EXISTING_ON_FIRST_RUN:
        state["sent_event_keys"] = sorted(keys)
        state["last_check"] = datetime.now().isoformat(timespec="seconds")
        save_state(state)
        log.info("Erster Lauf: %d vorhandene Termine als bekannt markiert, nichts gesendet.", len(keys))
        return

    def remember(key: str) -> None:
        sent.add(key)
        known.append(key)
        state["sent_event_keys"] = trim_sent_keys(known, keys)
        # Nach jedem Termin sichern: bricht ein spaeterer Versand ab, werden bereits
        # gesendete Termine nicht wiederholt.
        save_state(state)

    for event in events:
        key = event_key(event)
        if key in sent:
            continue
        if not is_whatsapp_relevant(event):
            remember(key)
            log.info("Termin nur im Dashboard, nicht per WhatsApp: %s", event.get("titel") or key)
            continue
        send_message(format_message(event))
        remember(key)
        log.info("WhatsApp-Termin verarbeitet: %s", event.get("titel") or key)
    state["sent_event_keys"] = trim_sent_keys(known, keys)
    state["last_check"] = datetime.now().isoformat(timespec="seconds")
    save_state(state)
    set_status(
        "verbunden",
        letzte_pruefung=state["last_check"],
        termine_gesamt=len(events),
        gesendete_ids=len(sent),
    )


if __name__ == "__main__":
    set_status("gestartet")
    while True:
        try:
            run_once()
        except Exception as error:  # noqa: BLE001
            log.exception("Terminabruf fehlgeschlagen: %s", error)
            set_status("Fehler", fehler=str(error))
        time.sleep(POLL_SECONDS)
