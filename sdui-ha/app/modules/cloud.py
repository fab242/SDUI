"""SDUI Cloud in Home Assistant anzeigen."""
from __future__ import annotations
import hashlib
import json
import os
from datetime import datetime
from urllib.parse import urlparse
from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.modules.base import Module

DEFAULT_IDS = {"kind": "4100714", "erwachsener": "14716745"}
# Die SDUI-API liefert /users/me nicht in jeder Mandantenvariante. Diese
# Benutzer-IDs stammen aus den bereits synchronisierten Kanal-Pivots und
# können bei Bedarf per Umgebungsvariable überschrieben werden.
DEFAULT_USER_IDS = {"kind": "4490565", "erwachsener": "4490566"}

class CloudModule(Module):
    key = "cloud"
    def run(self, account: Account, client: SduiClient, ha: HaClient, settings: Settings) -> None:
        key = "SDUI_CLOUD_" + account.slug.upper() + "_ID"
        fallback_cloud_id = os.getenv(key, DEFAULT_IDS.get(account.role, "")).strip()
        # Die SDUI-Cloud ist pro Gruppenkanal angelegt. Zuerst alle Kanäle
        # lesen; die feste Cloud-ID dient nur noch als kompatibler Fallback.
        def channel_list(payload):
            data = payload.get("data", []) if isinstance(payload, dict) else []
            if isinstance(data, dict):
                data = data.get("data", [])
            return data if isinstance(data, list) else []

        channels = []
        # SDUI liefert die Gruppenkanäle im Benutzerkontext. Der alte
        # allgemeine /channels-Aufruf ist bei manchen Accounts leer.
        user_id = os.getenv("SDUI_USER_" + account.slug.upper() + "_ID", "").strip()
        for endpoint in ("users/me", "profile"):
            if user_id:
                break
            try:
                me = client.get(endpoint, {})
                data = me.get("data", me) if isinstance(me, dict) else {}
                if isinstance(data, dict):
                    user_id = str(data.get("id") or data.get("user_id") or "")
                if user_id:
                    break
            except Exception:
                pass
        if not user_id:
            user_id = DEFAULT_USER_IDS.get(account.role, "")
        candidates = []
        if user_id:
            candidates.append("users/" + user_id + "/channels")
        candidates.extend(("users/me/channels", "channels"))
        for endpoint in candidates:
            try:
                channels = channel_list(client.get(endpoint, {"limit": 100, "page": 1}))
                if channels:
                    break
            except Exception:
                pass
        clouds = []
        for channel in channels:
            if not isinstance(channel, dict):
                continue
            cloud = channel.get("cloud") if isinstance(channel.get("cloud"), dict) else {}
            cloud_id = channel.get("cloud_id") or cloud.get("id")
            if cloud_id:
                meta = channel.get("meta") if isinstance(channel.get("meta"), dict) else {}
                name = channel.get("name") or meta.get("displayname") or "Ohne Namen"
                if name == "channels.conversation.name":
                    name = meta.get("displayname") or "Gruppe"
                clouds.append((str(cloud_id), name, str(channel.get("id") or cloud_id)))
        if not clouds and fallback_cloud_id:
            clouds = [(fallback_cloud_id, "Cloud", fallback_cloud_id)]
        if not clouds:
            return
        files = []
        seen = set()
        def add_items(data, cloud_id, depth=0, parent_path=""):
          if depth > 5:
            return
          for raw in data.get("data", []):
            if not isinstance(raw, dict):
                continue
            item_key = str(cloud_id) + ":" + str(raw.get("uuid"))
            if item_key in seen:
                continue
            seen.add(item_key)
            meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
            folder = raw.get("file_type") == "DIR"
            name = raw.get("name") or "Ohne Namen"
            display_path = "/".join(p for p in (parent_path, name) if p)
            files.append({
                "id": raw.get("uuid"), "name": name,
                "ordner": folder, "typ": "Ordner" if folder else (raw.get("extension") or "Datei"),
                "pfad": display_path or raw.get("path") or meta.get("absolute_path") or "",
                "parent_path": parent_path,
                "aktualisiert": raw.get("updated_at") or raw.get("created_at") or "",
                "groesse": raw.get("size") or 0,
                "open_url": meta.get("uri") or meta.get("download_uri") or "",
                "download_url": meta.get("download_uri") or "",
            })
            if folder and meta.get("content_uri"):
                path = urlparse(meta["content_uri"]).path.split("/v1/", 1)[-1]
                query = urlparse(meta["content_uri"]).query
                try:
                    add_items(client.get(path + ("?" + query if query else "")), cloud_id, depth + 1, display_path)
                except Exception:
                    pass
        for cloud_id, group_name, channel_id in clouds:
            group_path = group_name
            files.append({
                "id": "group-" + channel_id, "name": group_name, "ordner": True,
                "gruppe": True, "typ": "Gruppen-Ordner", "pfad": group_path,
                "parent_path": "", "aktualisiert": "", "groesse": 0,
                "open_url": "", "download_url": "",
            })
            try:
                payload = client.get(
                    "channels/cloud/" + cloud_id + "/files",
                    {"file": "null", "path": "", "order-by": "name", "order-dir": "asc",
                     "file_type": "", "limit": 100, "page": 1, "search": ""},
                )
                add_items(payload, cloud_id, parent_path=group_path)
            except Exception:
                continue
        current_file_ids = {str(f["id"]) for f in files if not f["ordner"]}
        digest = hashlib.sha256(json.dumps(
            [(f["id"], f["name"], f["aktualisiert"]) for f in files],
            ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        state_file = settings.state_dir / ("cloud_" + account.slug + ".json")
        try:
            previous = json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            previous = {}
        known_file_ids = set(previous.get("file_ids", []))
        new_file_ids = current_file_ids - known_file_ids if known_file_ids else set()
        for item in files:
            item["neu"] = (str(item["id"]) in new_file_ids if not item["ordner"]
                            else any(str(f["id"]) in new_file_ids and f["pfad"].startswith(item["pfad"] + "/") for f in files if not f["ordner"]))
        changed = bool(new_file_ids)
        now = datetime.now().isoformat(timespec="seconds")
        state_file.write_text(json.dumps({"fingerprint": digest, "file_ids": sorted(current_file_ids), "last_check": now}), encoding="utf-8")
        group = "kinder" if account.role == "kind" else "eltern"
        ha.push("sensor." + settings.entity_prefix + "_cloud_" + group, len(files), {
            "friendly_name": "SDUI Cloud " + ("Kinder" if group == "kinder" else "Eltern"),
            "icon": "mdi:cloud", "eintraege": files, "neu": changed,
            "letzte_pruefung": now, "account": account.name,
            "neue_dokumente": len(new_file_ids),
        })
