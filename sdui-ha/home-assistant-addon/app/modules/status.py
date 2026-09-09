"""
modules/status.py - Erstes lauffähiges Modul: prüft pro Account, ob der
Login funktioniert, und legt einen Status-Sensor an. Dient als Nachweis,
dass Grundgerüst (Config -> Auth -> Push -> Dashboard) durchgängig
funktioniert, bevor weitere Module (Stundenplan, Nachrichten, ...) dazu-
kommen.
"""

from __future__ import annotations

import logging
from datetime import datetime

from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiAuthError, SduiClient
from app.modules.base import Module

log = logging.getLogger("sdui.status")


class StatusModule(Module):
    key = "status"

    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        entity = f"sensor.{settings.entity_prefix}_{account.slug}_status"
        now = datetime.now().astimezone().isoformat(timespec="seconds")

        try:
            client.ensure_login()
            ha.push(entity, "verbunden", {
                "friendly_name": f"{account.name} – Sdui Status",
                "icon": "mdi:check-network-outline",
                "rolle": account.role,
                "letzte_pruefung": now,
            })
            log.info("%s (%s): verbunden", account.name, account.role)
        except SduiAuthError as err:
            ha.push(entity, "login_fehlgeschlagen", {
                "friendly_name": f"{account.name} – Sdui Status",
                "icon": "mdi:alert-circle-outline",
                "rolle": account.role,
                "letzte_pruefung": now,
                "fehler": str(err),
            })
            log.error("%s (%s): Login fehlgeschlagen: %s", account.name, account.role, err)
