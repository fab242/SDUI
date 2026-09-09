"""SDUI-Klassenbuch fuer Home Assistant (Lesemodus)."""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from typing import Any

from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.modules.base import Module


def _items(payload: Any) -> list[dict[str, Any]]:
    data = payload.get("data", []) if isinstance(payload, dict) else []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def _short_date(value: Any) -> str:
    try:
        return datetime.fromisoformat(str(value)).strftime("%d.%m.%Y")
    except ValueError:
        return str(value or "")[:10]


def _short_time(value: Any) -> str:
    try:
        return datetime.fromisoformat(str(value)).strftime("%H:%M")
    except ValueError:
        return ""


def _homework_text(raw: dict[str, Any]) -> list[str]:
    values = raw.get("homeworks") or raw.get("homework") or []
    if isinstance(values, dict):
        values = [values]
    if not isinstance(values, list):
        return []
    result: list[str] = []
    for item in values:
        if isinstance(item, str) and item.strip():
            result.append(item.strip())
        elif isinstance(item, dict):
            text = item.get("message") or item.get("content") or item.get("text") or item.get("title")
            if text:
                result.append(str(text).strip())
    return result


def _entry(raw: dict[str, Any]) -> dict[str, Any] | None:
    meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
    course = raw.get("course") if isinstance(raw.get("course"), dict) else {}
    course_meta = course.get("meta") if isinstance(course.get("meta"), dict) else {}
    topic = raw.get("topic") if isinstance(raw.get("topic"), dict) else {}
    lesson_text = str(topic.get("message") or "").strip()
    homework = _homework_text(raw)
    canceled = bool(meta.get("is_canceled")) or str(meta.get("lesson_kind") or "").upper() == "CANCLED"
    if not (lesson_text or homework or canceled):
        # Leere Stunden sind fuer das Dashboard nicht hilfreich.
        return None

    label = str(meta.get("label") or course_meta.get("displayname") or course.get("name") or "Kurs")
    hour = str(meta.get("hour") or "")
    message_parts: list[str] = []
    if canceled:
        message_parts.append("Ausgefallen!")
    if lesson_text and lesson_text.lower() != "ausgefallen!":
        message_parts.append(lesson_text)
    message_parts.extend(f"Hausaufgabe: {text}" for text in homework)
    message = " · ".join(message_parts)
    date = _short_date(raw.get("date") or raw.get("begins_at"))
    start = _short_time(raw.get("begins_at"))
    display = " · ".join(part for part in (
        date,
        f"{hour}. Stunde" if hour else "",
        label,
        message,
    ) if part)
    return {
        "id": raw.get("id"),
        "sortierung": str(raw.get("begins_at") or raw.get("date") or ""),
        "datum": date,
        "zeit": start,
        "stunde": hour,
        "kurs": label,
        "inhalt": message,
        "ausgefallen": canceled,
        "aktualisiert": topic.get("updated_at") or raw.get("updated_at") or "",
        "anzeige": display,
    }


class ClassbookModule(Module):
    """Liest einen einzelnen, fuer 7b relevanten SDUI-Kurs aus."""

    key = "classbook"

    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        account_slug = os.getenv("SDUI_CLASSBOOK_ACCOUNT_SLUG", "").strip()
        if not account_slug or account.slug != account_slug:
            return

        classbook_id = os.getenv("SDUI_CLASSBOOK_ID", "18711").strip()
        course_id = os.getenv("SDUI_CLASSBOOK_COURSE_ID", "3588724").strip()
        limit = max(1, min(50, int(os.getenv("SDUI_CLASSBOOK_LIMIT", "20"))))
        payload = client.get(
            f"classbooks/{classbook_id}/entries/courses/{course_id}",
            {"limit": limit, "ALL": "ALL", "page": 1},
        )
        entries = [entry for raw in _items(payload) if (entry := _entry(raw))]
        entries.sort(key=lambda item: item["sortierung"], reverse=True)

        compact = [
            {key: item[key] for key in ("id", "inhalt", "aktualisiert", "ausgefallen")}
            for item in entries
        ]
        fingerprint = hashlib.sha256(
            json.dumps(compact, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        state_file = settings.state_dir / f"classbook_{classbook_id}_{course_id}.json"
        try:
            previous = json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            previous = {}
        changed = bool(previous) and previous.get("fingerprint") != fingerprint
        now = datetime.now().isoformat(timespec="seconds")
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps({
            "fingerprint": fingerprint,
            "last_check": now,
            "last_change": now if changed else previous.get("last_change"),
        }, ensure_ascii=False), encoding="utf-8")

        entity_id = f"sensor.{settings.entity_prefix}_klassenbuch_7b"
        ha.push(entity_id, len(entries), {
            "friendly_name": "SDUI Klassenbuch 7b",
            "icon": "mdi:book-open-variant",
            "eintraege": entries,
            "geaendert": changed,
            "letzte_pruefung": now,
            "letzte_aenderung": now if changed else previous.get("last_change"),
            "kurs": entries[0]["kurs"] if entries else "",
            "account": account.name,
        })
