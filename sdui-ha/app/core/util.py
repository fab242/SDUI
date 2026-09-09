"""
core/util.py - Hilfsfunktionen, die von mehreren Modulen gebraucht werden
(Zeit-Parsing, verschachtelte Objekte auslesen, Namen aus Sdui-Objekten
ziehen). Modul-spezifische Logik gehört NICHT hierher, sondern ins
jeweilige Modul.
"""
from __future__ import annotations
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo(os.getenv("TZ", "Europe/Berlin"))
except Exception:
    TZ = timezone(timedelta(hours=1))
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag",
            "Freitag", "Samstag", "Sonntag"]
def dig(obj: Any, *path, default=None):
    cur = obj
    for key in path:
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        elif isinstance(cur, list) and isinstance(key, int) and len(cur) > key:
            cur = cur[key]
        else:
            return default
    return default if cur is None else cur
def entity_name(node: Any, short: bool = False) -> str:
    """Zieht einen lesbaren Namen aus beliebig verschachtelten Sdui-Objekten."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node.strip()
    if isinstance(node, (int, float)):
        return ""
    if isinstance(node, list):
        parts = [entity_name(x, short) for x in node]
        return ", ".join(p for p in parts if p)
    if isinstance(node, dict):
        keys = []
        if short:
            keys += ["shortcut", "short_name", "shortname", "abbreviation", "code"]
        keys += ["displayname", "display_name", "name", "title", "label",
                 "short_name", "shortname"]
        for key in keys:
            val = node.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        for nested in ("meta", "data", "attributes"):
            if isinstance(node.get(nested), dict):
                found = entity_name(node[nested], short)
                if found:
                    return found
    return ""
def to_dt(value: Any, day=None) -> datetime | None:
    """Unix-Timestamp, ISO-String oder HH:MM -> lokale datetime."""
    if value in (None, "", 0, "0") or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        num = float(value)
        if num > 1e11:
            num /= 1000.0
        if num < 1e8:
            return None
        return datetime.fromtimestamp(num, tz=timezone.utc).astimezone(TZ)
    if isinstance(value, str):
        raw = value.strip().replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(raw)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=TZ)
            return parsed.astimezone(TZ)
        except ValueError:
            pass
        match = re.match(r"^(\d{1,2}):(\d{2})", raw)
        if match and day:
            return datetime(day.year, day.month, day.day,
                            int(match.group(1)), int(match.group(2)), tzinfo=TZ)
    return None
