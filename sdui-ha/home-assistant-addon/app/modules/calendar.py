"""SDUI-Termine für Home Assistant."""
from __future__ import annotations
from datetime import datetime, timedelta
from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.modules.base import Module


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
        events = []
        for raw in payload.get("data", []):
            if not isinstance(raw, dict):
                continue
            events.append({
                "id": raw.get("id"), "titel": raw.get("name") or "Termin",
                "beschreibung": raw.get("description") or "",
                "beginn": raw.get("begins_at") or "",
                "ende": raw.get("ends_at") or "",
            })
        events.sort(key=lambda event: event["beginn"])
        ha.push("sensor." + settings.entity_prefix + "_termine", len(events), {
            "friendly_name": "SDUI Termine", "icon": "mdi:calendar-check",
            "termine": events, "letzte_pruefung": now.isoformat(timespec="seconds"),
        })
