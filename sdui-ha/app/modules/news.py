"""SDUI-News fuer Home Assistant."""
from __future__ import annotations

import json
import logging
import os
from typing import Any

from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.modules.base import Module
from app.core.util import dig

log = logging.getLogger("sdui.news")


def _items(payload: Any) -> list[dict[str, Any]]:
    """Die News-API liefert aktuell {data: [...]}; toleriert Varianten."""
    root = payload.get("data", payload) if isinstance(payload, dict) else payload
    if isinstance(root, list):
        return [item for item in root if isinstance(item, dict)]
    if isinstance(root, dict):
        for key in ("items", "news", "data"):
            value = root.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def _one(raw: dict[str, Any]) -> dict[str, Any]:
    author = dig(raw, "user", "meta", "displayname") or ""
    content = raw.get("content") or raw.get("preview") or ""
    if not isinstance(content, str):
        content = ""
    content = " ".join(content.split())
    return {
        "id": raw.get("id"),
        "titel": str(raw.get("title") or "Ohne Titel"),
        "text": content,
        "datum": raw.get("published_at") or raw.get("publish_at") or raw.get("created_at") or "",
        "autor": str(author),
        "angeheftet": bool(raw.get("is_pinned")),
        "url": f"https://sdui.app/news/{raw.get('id')}",
    }


class NewsModule(Module):
    key = "news"

    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        if not settings.news_account_slug or not settings.news_user_id:
            log.debug("News nicht konfiguriert (SDUI_NEWS_ACCOUNT_SLUG / SDUI_NEWS_USER_ID).")
            return
        if account.slug != settings.news_account_slug:
            return

        payload = client.get(
            f"users/{settings.news_user_id}/feed/news",
            {"page": 1, "search": ""},
        )
        if os.getenv("SDUI_DEBUG_DUMP"):
            dump_dir = settings.state_dir / "dump"
            dump_dir.mkdir(parents=True, exist_ok=True)
            dump_file = dump_dir / f"news_{account.slug}.json"
            dump_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
            log.info("News-Rohdaten geschrieben: %s", dump_file)

        articles = [_one(item) for item in _items(payload)]
        latest = articles[0]["datum"] if articles else ""
        entity_id = f"sensor.{settings.entity_prefix}_news"
        ha.push(entity_id, len(articles), {
            "friendly_name": "SDUI News",
            "icon": "mdi:newspaper-variant-outline",
            "artikel": articles,
            "letzter_beitrag": latest,
            "account": account.name,
        })
        log.info("%s: %d News-Beitraege gefunden", account.name, len(articles))
