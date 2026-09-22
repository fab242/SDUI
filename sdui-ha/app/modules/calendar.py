"""SDUI-Termine, Klassenbucheintraege und Hausaufgaben fuer Home Assistant."""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.modules.base import Module


def _classbook_events(settings: Settings) -> list[dict]:
    try:
        values = json.loads(
            (settings.state_dir / "classbook_calendar_events.json").read_text(encoding="utf-8")
        )
    except Exception:
        return []
    return [event for event in values if isinstance(event, dict)] if isinstance(values, list) else []


class CalendarModule(Module):
    key = "calendar"

    def run(self, account: Account, client: SduiClient, ha: HaClient, settings: Settings) -> None:
        if account.role != "kind":
            return
        now = datetime.now()
        payload = client.get("channels/calendars/events/dateRange", {
            "from": (now - timedelta(days=14)).strftime("%Y-%m-%d 00:00:00"),
            "to": (now + timedelta(days=90)).strftime("%Y-%m-%d 23:59:59"),
            "fields": "",
        })
        events: list[dict] = []
        for raw in payload.get("data", []):
            if not isinstance(raw, dict):
                continue
            events.append({
                "id": raw.get("id"),
                "titel": raw.get("name") or "Termin",
                "beschreibung": raw.get("description") or "",
                "beginn": raw.get("begins_at") or "",
                "ende": raw.get("ends_at") or "",
                "typ": "termin",
                "quelle": "kalender",
            })

        events.extend(_classbook_events(settings))
        unique: dict[str, dict] = {}
        for event in events:
            key = str(event.get("id") or "") or "|".join(
                str(event.get(name) or "") for name in ("titel", "beginn", "beschreibung")
            )
            unique[key] = event
        events = sorted(
            unique.values(), key=lambda event: str(event.get("beginn") or ""), reverse=True
        )
        ha.push("sensor." + settings.entity_prefix + "_termine", len(events), {
            "friendly_name": "SDUI Termine",
            "icon": "mdi:calendar-check",
            "termine": events,
            "hausaufgaben": [
                event for event in events if event.get("typ") == "hausaufgabe"
            ],
            "letzte_pruefung": now.isoformat(timespec="seconds"),
        })
