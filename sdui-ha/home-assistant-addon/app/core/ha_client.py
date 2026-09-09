"""
core/ha_client.py - Schreibt Sensor-States per HA-REST-API.
"""

from __future__ import annotations

import logging
from typing import Any

import requests

log = logging.getLogger("sdui.ha")


class HaClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def push(self, entity_id: str, state: Any, attributes: dict) -> bool:
        body = {"state": str(state)[:255], "attributes": attributes}
        try:
            resp = requests.post(
                f"{self.base_url}/api/states/{entity_id}",
                headers=self.headers, json=body, timeout=20,
            )
        except requests.RequestException as err:
            log.error("HA nicht erreichbar (%s): %s", entity_id, err)
            return False
        if resp.status_code not in (200, 201):
            log.error("HA-Push %s fehlgeschlagen: %s %s",
                      entity_id, resp.status_code, resp.text[:200])
            return False
        log.debug("HA-Push ok: %s = %s", entity_id, body["state"])
        return True

    def ping(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/api/", headers=self.headers, timeout=10)
            return resp.status_code == 200
        except requests.RequestException:
            return False
