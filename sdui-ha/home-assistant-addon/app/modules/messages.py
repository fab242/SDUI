"""
modules/messages.py - Sdui-Nachrichten/Chats.

Endpunkt aus Browser-Netzwerkmitschnitt ermittelt (nicht offiziell
dokumentiert): GET /users/<eigene-account-id>/channels/chats. Die
eigene Account-ID kommt aus dem JWT ('sub'-Claim), nicht aus der
Stundenplan-ID.
"""
from __future__ import annotations
import json
import logging
import os
from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.core.util import dig, entity_name
from app.modules.base import Module
log = logging.getLogger("sdui.messages")
def fetch_chats(client: SduiClient, limit: int = 50):
    client.ensure_login()
    user_id = client.account_id
    if not user_id:
        raise RuntimeError("Konnte eigene Account-ID nicht aus dem Token lesen.")
    return client.get(
        f"users/{user_id}/channels/chats",
        {"page": 1, "search": "", "limit": limit},
    )
def find_chats(payload) -> list[dict]:
    root = payload.get("data", payload) if isinstance(payload, dict) else payload
    for key in ("chats", "channels", "items", "data"):
        node = dig(root, key)
        if isinstance(node, dict):
            values = [v for v in node.values() if isinstance(v, dict)]
            if values:
                return values
        if isinstance(node, list) and node and isinstance(node[0], dict):
            return node
    if isinstance(root, list):
        return [x for x in root if isinstance(x, dict)]
    if isinstance(root, dict):
        values = [v for v in root.values() if isinstance(v, dict)]
        if values:
            return values
    return []
def normalize(payload) -> list[dict]:
    chats = []
    for raw in find_chats(payload):
        meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
        name = (meta.get("displayname") or entity_name(raw) or "Unbekannt")
        last_message = ""
        for key in ("subtitle", "description"):
            value = meta.get(key)
            if isinstance(value, str) and value.strip():
                last_message = value.strip()
                break
        if not last_message:
            for key in ("last_message", "latest_message", "preview", "message"):
                value = raw.get(key)
                if isinstance(value, str) and value.strip():
                    last_message = value.strip()
                    break
                if isinstance(value, dict):
                    text = value.get("text") or value.get("body")
                    if isinstance(text, str) and text.strip():
                        last_message = text.strip()
                        break
        unread = meta.get("last_unread_count")
        if unread is None:
            unread = raw.get("unread_count") or raw.get("unread") or 0
        try:
            unread = int(unread)
        except (TypeError, ValueError):
            unread = 0
        activity = (raw.get("activity_at") or raw.get("updated_at")
                    or dig(raw, "pivot", "last_activity_at"))
        # Die Listen-API liefert sowohl die Kanal-ID als auch die eigentliche
        # Chat-ID. Der Nachrichten-Endpunkt erwartet die Chat-ID.
        chat_id = raw.get("chat_id") or dig(raw, "chat", "id") or raw.get("id")
        chats.append({
            "id": chat_id,
            "channel_id": raw.get("id"),
            "name": name,
            "letzte_nachricht": last_message,
            "ungelesen": unread,
            "ist_ungelesen": bool(meta.get("is_unread")),
            "angepinnt": bool(meta.get("is_pinned")),
            "stummgeschaltet": bool(meta.get("is_muted")),
            "aktivitaet": activity or "",
            "typ": raw.get("type") or "",
            "ist_zweiweg": bool(raw.get("is_twoway")),
        })
    return chats
class MessagesModule(Module):
    key = "messages"
    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        payload = fetch_chats(client)
        if os.getenv("SDUI_DEBUG_DUMP"):
            dump_dir = settings.state_dir / "dump"
            dump_dir.mkdir(parents=True, exist_ok=True)
            dump_file = dump_dir / f"chats_{account.slug}.json"
            dump_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
            log.info("Rohdaten geschrieben: %s", dump_file)
        chats = normalize(payload)
        gesamt_ungelesen = sum(c["ungelesen"] for c in chats)
        log.info("%s: %d Chats gefunden, %d ungelesen gesamt",
                 account.name, len(chats), gesamt_ungelesen)
        prefix = f"sensor.{settings.entity_prefix}_{account.slug}"
        ha.push(f"{prefix}_nachrichten_ungelesen", gesamt_ungelesen, {
            "friendly_name": f"{account.name} – Ungelesene Nachrichten",
            "icon": "mdi:message-badge",
            "anzahl_chats": len(chats),
            "chats": chats,
        })
