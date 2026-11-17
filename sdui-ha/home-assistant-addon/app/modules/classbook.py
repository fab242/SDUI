"""SDUI-Klassenbuch fuer Home Assistant (Lesemodus)."""
from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import date, datetime, timedelta
from typing import Any

from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.modules.base import Module
from app.modules.timetable import build_index, fetch_timetable, find_lessons

log = logging.getLogger("sdui.classbook")


def _items(payload: Any) -> list[dict[str, Any]]:
    """Findet Eintraege sowohl in Listen als auch in SDUI-Dict-Antworten."""
    root = payload.get("data", payload) if isinstance(payload, dict) else payload
    if isinstance(root, list):
        return [item for item in root if isinstance(item, dict)]
    if not isinstance(root, dict):
        return []
    for key in ("entries", "items", "data"):
        node = root.get(key)
        if isinstance(node, list):
            return [item for item in node if isinstance(item, dict)]
        if isinstance(node, dict):
            values = [item for item in node.values() if isinstance(item, dict)]
            if values:
                return values
    values = [item for item in root.values() if isinstance(item, dict)]
    return values if any("date" in item or "begins_at" in item for item in values) else []


def _short_date(value: Any) -> str:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).strftime("%d.%m.%Y")
    except ValueError:
        return str(value or "")[:10]


def _short_time(value: Any) -> str:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).strftime("%H:%M")
    except ValueError:
        return ""


def _homework_text(raw: dict[str, Any]) -> list[str]:
    """Liest Hausaufgaben aus den in SDUI vorkommenden Feldvarianten."""
    result: list[str] = []
    topic = raw.get("topic") if isinstance(raw.get("topic"), dict) else {}
    for container in (raw, topic):
        for key in ("homeworks", "homework", "tasks", "assignments"):
            values = container.get(key) or []
            if isinstance(values, (str, dict)):
                values = [values]
            if not isinstance(values, list):
                continue
            for item in values:
                text = ""
                if isinstance(item, str):
                    text = item
                elif isinstance(item, dict):
                    text = str(
                        item.get("message")
                        or item.get("content")
                        or item.get("text")
                        or item.get("title")
                        or ""
                    )
                text = text.strip()
                if text and text not in result:
                    result.append(text)
    return result


def _entry(raw: dict[str, Any], course_id: str = "") -> dict[str, Any] | None:
    meta = raw.get("meta") if isinstance(raw.get("meta"), dict) else {}
    course = raw.get("course") if isinstance(raw.get("course"), dict) else {}
    course_meta = course.get("meta") if isinstance(course.get("meta"), dict) else {}
    topic = raw.get("topic") if isinstance(raw.get("topic"), dict) else {}
    lesson_text = str(
        topic.get("message")
        or topic.get("content")
        or raw.get("message")
        or raw.get("content")
        or ""
    ).strip()
    homework = _homework_text(raw)
    canceled = bool(meta.get("is_canceled")) or str(meta.get("lesson_kind") or "").upper() in {
        "CANCLED", "CANCELED", "CANCELLED"
    }
    if not (lesson_text or homework or canceled):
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
    begins_at = str(raw.get("begins_at") or raw.get("date") or "")
    date_text = _short_date(begins_at)
    start = _short_time(raw.get("begins_at"))
    display = " · ".join(part for part in (
        date_text,
        f"{hour}. Stunde" if hour else "",
        label,
        message,
    ) if part)
    return {
        "id": raw.get("id"),
        "course_id": course_id,
        "sortierung": begins_at,
        "datum": date_text,
        "zeit": start,
        "stunde": hour,
        "kurs": label,
        "unterrichtsinhalt": lesson_text,
        "hausaufgaben": homework,
        "inhalt": message,
        "ausgefallen": canceled,
        "aktualisiert": topic.get("updated_at") or raw.get("updated_at") or "",
        "anzeige": display,
    }


def _numeric_ids(value: Any) -> list[str]:
    result: list[str] = []
    if isinstance(value, (str, int)) and str(value).isdigit():
        result.append(str(value))
    elif isinstance(value, dict):
        candidate = value.get("id") or value.get("course_id")
        if isinstance(candidate, (str, int)) and str(candidate).isdigit():
            result.append(str(candidate))
    elif isinstance(value, list):
        for item in value:
            result.extend(_numeric_ids(item))
    return result


def _course_ids(account: Account, client: SduiClient) -> list[str]:
    configured = (
        os.getenv("SDUI_CLASSBOOK_COURSE_IDS", "")
        or os.getenv("SDUI_CLASSBOOK_COURSE_ID", "")
    )
    ids = [value.strip() for value in configured.replace(";", ",").split(",") if value.strip()]
    if ids:
        return list(dict.fromkeys(ids))
    if not account.timetable_id:
        return []

    discovered: list[str] = []
    try:
        today = date.today()
        payload = fetch_timetable(
            client, account.timetable_id, today - timedelta(days=14), today + timedelta(days=90)
        )
        discovered.extend(build_index(payload).get("courses", {}).keys())
        for lesson in find_lessons(payload):
            for key in ("course_id", "course_ids", "course"):
                discovered.extend(_numeric_ids(lesson.get(key)))
            meta = lesson.get("meta") if isinstance(lesson.get("meta"), dict) else {}
            for key in ("course_id", "course_ids", "course"):
                discovered.extend(_numeric_ids(meta.get(key)))
        discovered = list(dict.fromkeys(value for value in discovered if value.isdigit()))
        if discovered:
            log.info(
                "%s: %d Klassenbuch-Kurse automatisch erkannt: %s",
                account.name, len(discovered), ", ".join(discovered),
            )
    except Exception:
        log.exception("%s: Kurs-IDs konnten nicht automatisch ermittelt werden", account.name)

    if not discovered:
        legacy = os.getenv("SDUI_CLASSBOOK_FALLBACK_COURSE_ID", "").strip()
        if legacy:
            log.warning(
                "%s: keine Kurs-IDs im Stundenplan; verwende bekannten Kurs %s als Rueckfall",
                account.name, legacy,
            )
            discovered = [legacy]
    return discovered


def _calendar_events(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for entry in entries:
        if not entry.get("inhalt"):
            continue
        raw_key = str(entry.get("id") or "")
        if not raw_key:
            raw_key = hashlib.sha256(
                "|".join(str(entry.get(key) or "") for key in ("course_id", "sortierung", "inhalt"))
                .encode("utf-8")
            ).hexdigest()
        has_homework = bool(entry.get("hausaufgaben"))
        events.append({
            "id": f"classbook:{raw_key}",
            "titel": f"{'Hausaufgabe' if has_homework else 'Klassenbuch'} · {entry.get('kurs') or 'Kurs'}",
            "beschreibung": entry.get("inhalt") or "",
            "beginn": entry.get("sortierung") or "",
            "ende": entry.get("sortierung") or "",
            "typ": "hausaufgabe" if has_homework else "klassenbuch",
            "quelle": "digitales_klassenbuch",
        })
    return events


class ClassbookModule(Module):
    """Liest alle fuer den Kind-Account relevanten Klassenbuch-Kurse."""

    key = "classbook"

    def applies_to(self, account: Account) -> bool:
        return account.role == "kind"

    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        account_slug = os.getenv("SDUI_CLASSBOOK_ACCOUNT_SLUG", "").strip()
        if account_slug and account.slug != account_slug:
            return

        classbook_id = os.getenv("SDUI_CLASSBOOK_ID", "").strip()
        if not classbook_id:
            log.warning("%s: keine Klassenbuch-ID konfiguriert; Modul übersprungen", account.name)
            return
        limit = max(1, min(100, int(os.getenv("SDUI_CLASSBOOK_LIMIT", "50"))))
        course_ids = _course_ids(account, client)
        if not course_ids:
            log.warning("%s: keine Klassenbuch-Kurse gefunden", account.name)

        entries_by_key: dict[str, dict[str, Any]] = {}
        for course_id in course_ids:
            try:
                payload = client.get(
                    f"classbooks/{classbook_id}/entries/courses/{course_id}",
                    {"limit": limit, "ALL": "ALL", "page": 1},
                )
            except Exception as error:
                log.warning("Klassenbuch-Kurs %s nicht abrufbar: %s", course_id, error)
                continue
            for raw in _items(payload):
                entry = _entry(raw, course_id)
                if not entry:
                    continue
                key = str(entry.get("id") or "") or "|".join(
                    str(entry.get(name) or "") for name in ("course_id", "sortierung", "inhalt")
                )
                entries_by_key[key] = entry

        entries = sorted(
            entries_by_key.values(), key=lambda item: item["sortierung"], reverse=True
        )
        compact = [
            {key: item[key] for key in (
                "id", "course_id", "inhalt", "aktualisiert", "ausgefallen"
            )}
            for item in entries
        ]
        fingerprint = hashlib.sha256(
            json.dumps(compact, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        state_file = settings.state_dir / f"classbook_{classbook_id}.json"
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
        (settings.state_dir / "classbook_calendar_events.json").write_text(
            json.dumps(_calendar_events(entries), ensure_ascii=False),
            encoding="utf-8",
        )

        entity_id = f"sensor.{settings.entity_prefix}_klassenbuch_7b"
        ha.push(entity_id, len(entries), {
            "friendly_name": "SDUI Klassenbuch 7b",
            "icon": "mdi:book-open-variant",
            "eintraege": entries,
            "hausaufgaben": [
                item for item in entries if item.get("hausaufgaben")
            ],
            "geaendert": changed,
            "letzte_pruefung": now,
            "letzte_aenderung": now if changed else previous.get("last_change"),
            "kurse": len(course_ids),
            "account": account.name,
        })
