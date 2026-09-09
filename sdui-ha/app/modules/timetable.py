"""
modules/timetable.py - Stundenplan + Vertretungen/Ausfälle für Kind-Accounts.

Läuft nur für Accounts mit role == "kind" (siehe applies_to). Holt den
Stundenplan über die Sdui-API, normalisiert die Antwort (Feldnamen
variieren je nach Schule/API-Version, siehe README) und legt Sensoren
pro Kind an: heute, morgen, woche, nächste Stunde, Änderungen.
"""
from __future__ import annotations
import json
import logging
import os
from datetime import date, datetime, timedelta
from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.core.util import TZ, WEEKDAYS, dig, entity_name, to_dt
from app.modules.base import Module
log = logging.getLogger("sdui.timetable")
STATUS_MAP = {
    "REGULAR": ("regulär", "", False),
    "SUBSTITUTION": ("Vertretung", "🔁", True),
    "SUBSTITUTE": ("Vertretung", "🔁", True),
    "ROOM_SUBSTITUTION": ("Raumänderung", "🚪", True),
    "TEACHER_SUBSTITUTION": ("Lehrerwechsel", "🔁", True),
    "MOVED": ("verlegt", "↔️", True),
    "ADDITIONAL": ("Zusatzstunde", "➕", True),
    "EXAM": ("Klausur", "📝", True),
    "EVENT": ("Termin", "📌", True),
    "CANCLED": ("entfällt", "❌", True),
    "CANCELED": ("entfällt", "❌", True),
    "CANCELLED": ("entfällt", "❌", True),
    "FREE": ("frei", "🟢", True),
    "HOLIDAY": ("Ferien/Feiertag", "🏖️", False),
}
def build_index(payload) -> dict:
    """Sammelt Nachschlagetabellen (subjects, rooms, teachers, ...)."""
    index: dict = {}
    root = payload.get("data", payload) if isinstance(payload, dict) else payload
    if not isinstance(root, dict):
        return index
    for key, value in root.items():
        bucket: dict = {}
        if isinstance(value, dict):
            for sub_key, sub in value.items():
                if isinstance(sub, dict):
                    bucket[str(sub.get("id", sub_key))] = sub
        elif isinstance(value, list):
            for sub in value:
                if isinstance(sub, dict) and "id" in sub:
                    bucket[str(sub["id"])] = sub
        if bucket:
            index[key] = bucket
    return index
def find_lessons(payload) -> list[dict]:
    """Findet die Stundenliste, egal ob dict-of-dicts oder Liste."""
    root = payload.get("data", payload) if isinstance(payload, dict) else payload
    for key in ("lessons", "timetable", "entries", "items"):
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
        if values and any("begins_at" in v or "start" in v for v in values):
            return values
    return []
def resolve(index: dict, bucket: str, node, short: bool = False) -> str:
    if node is None:
        return ""
    table = index.get(bucket, {})
    ids: list[str] = []
    if isinstance(node, (str, int)) and str(node).isdigit():
        ids = [str(node)]
    elif isinstance(node, list):
        if all(isinstance(x, (str, int)) for x in node):
            ids = [str(x) for x in node]
        else:
            return entity_name(node, short)
    elif isinstance(node, dict):
        return entity_name(node, short)
    names = [entity_name(table.get(i), short) or "" for i in ids]
    names = [n for n in names if n]
    return ", ".join(names) if names else entity_name(node, short)
def normalize(payload) -> list[dict]:
    index = build_index(payload)
    lessons: list[dict] = []
    for raw in find_lessons(payload):
        begin = to_dt(raw.get("begins_at") or raw.get("start")
                      or raw.get("start_at") or raw.get("from"))
        end = to_dt(raw.get("ends_at") or raw.get("end")
                    or raw.get("end_at") or raw.get("to"))
        day_hint = begin.date() if begin else to_dt(raw.get("date"))
        if isinstance(day_hint, datetime):
            day_hint = day_hint.date()
        if begin is None and day_hint:
            begin = to_dt(raw.get("time_from") or raw.get("begin"), day_hint)
            end = to_dt(raw.get("time_to") or raw.get("finish"), day_hint)
        if begin is None:
            continue
        subject = (entity_name(raw.get("meta"))
                   or resolve(index, "subjects", raw.get("subject_id") or raw.get("subject"))
                   or resolve(index, "courses", raw.get("course_id") or raw.get("course"))
                   or entity_name(raw.get("name")) or entity_name(raw))
        room = (resolve(index, "rooms", raw.get("room_ids") or raw.get("rooms")
                        or raw.get("room_id") or raw.get("room"))
                or entity_name(dig(raw, "meta", "rooms"), short=True)
                or entity_name(raw.get("bookables"), short=True))
        teacher = (resolve(index, "teachers", raw.get("teacher_ids") or raw.get("teachers")
                           or raw.get("teacher_id") or raw.get("teacher"), short=True)
                   or entity_name(dig(raw, "meta", "teachers"), short=True))
        kind = str(raw.get("kind") or raw.get("type") or raw.get("status")
                   or "REGULAR").upper()
        label, icon, is_change = STATUS_MAP.get(kind, (kind.title(), "ℹ️", True))
        comment = ""
        for key in ("comment", "note", "info", "description", "text", "reason"):
            value = raw.get(key)
            if isinstance(value, str) and value.strip():
                comment = value.strip()
                break
        lessons.append({
            "datum": begin.date().isoformat(),
            "beginn": begin.strftime("%H:%M"),
            "ende": end.strftime("%H:%M") if end else "",
            "zeit": f"{begin:%H:%M}" + (f"–{end:%H:%M}" if end else ""),
            "fach": subject or "?",
            "raum": room,
            "lehrer": teacher,
            "status": label,
            "icon": icon,
            "aenderung": is_change,
            "entfaellt": kind.startswith("CANC") or kind == "FREE",
            "kommentar": comment,
            "timestamp": begin.isoformat(),
            "_begin": begin,
        })
    lessons.sort(key=lambda x: x["_begin"])
    return lessons
def markdown_table(lessons: list[dict]) -> str:
    if not lessons:
        return "_Keine Stunden eingetragen._"
    rows = ["| | Zeit | Fach | Raum | Lehrer |", "|:-:|---|---|---|---|"]
    for les in lessons:
        fach = f"~~{les['fach']}~~" if les["entfaellt"] else les["fach"]
        if les["aenderung"] and not les["entfaellt"]:
            fach = f"**{fach}**"
        if les["kommentar"]:
            fach_zelle = f"<details><summary>{fach}</summary><sub>{les['kommentar']}</sub></details>"
        else:
            fach_zelle = fach
        rows.append(
            f"| {les['icon']} | {les['zeit']} | {fach_zelle} "
            f"| {les['raum'] or '–'} | {les['lehrer'] or '–'} |"
        )
    return "\n".join(rows)
def fetch_timetable(client: SduiClient, timetable_id: str, start: date, end: date):
    begins = int(datetime(start.year, start.month, start.day, tzinfo=TZ).timestamp())
    ends = int(datetime(end.year, end.month, end.day, 23, 59, tzinfo=TZ).timestamp())
    path = f"timetables/users/{timetable_id}/timetable"
    attempts = [
        {"begins_at": begins, "ends_at": ends},
        {"start": start.isoformat(), "end": end.isoformat()},
        None,
    ]
    last_error: Exception | None = None
    for params in attempts:
        try:
            return client.get(path, params)
        except Exception as err:
            last_error = err
            log.debug("Timetable-Versuch %s fehlgeschlagen: %s", params, err)
    raise last_error if last_error else RuntimeError("Timetable nicht abrufbar")
def day_attributes(name: str, day: date, lessons: list[dict]) -> dict:
    clean = [{k: v for k, v in les.items() if not k.startswith("_")} for les in lessons]
    aktiv = [les for les in lessons if not les["entfaellt"]]
    return {
        "friendly_name": f"{name} – {WEEKDAYS[day.weekday()]}, {day:%d.%m.}",
        "icon": "mdi:timetable",
        "unit_of_measurement": "Std.",
        "datum": day.isoformat(),
        "wochentag": WEEKDAYS[day.weekday()],
        "schulbeginn": aktiv[0]["beginn"] if aktiv else "",
        "schulende": aktiv[-1]["ende"] if aktiv else "",
        "entfaellt": sum(1 for l in lessons if l["entfaellt"]),
        "aenderungen": sum(1 for l in lessons if l["aenderung"]),
        "lessons": clean,
        "markdown": markdown_table(lessons),
    }
class TimetableModule(Module):
    key = "timetable"
    def applies_to(self, account: Account) -> bool:
        return account.role == "kind" and bool(account.timetable_id)
    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        test_today = os.getenv("SDUI_TEST_TODAY")
        if test_today:
            today = date.fromisoformat(test_today)
            now = datetime(today.year, today.month, today.day, 7, 0, tzinfo=TZ)
            log.info("SDUI_TEST_TODAY gesetzt - simuliere 'heute' = %s, 'jetzt' = 07:00", today)
        else:
            today = datetime.now(TZ).date()
            now = datetime.now(TZ)
        horizon = today + timedelta(days=settings.days_ahead)
        prefix = f"sensor.{settings.entity_prefix}_{account.slug}"
        payload = fetch_timetable(client, account.timetable_id, today, horizon)
        if os.getenv("SDUI_DEBUG_DUMP"):
            dump_dir = settings.state_dir / "dump"
            dump_dir.mkdir(parents=True, exist_ok=True)
            dump_file = dump_dir / f"timetable_{account.slug}.json"
            dump_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
            log.info("Rohdaten geschrieben: %s", dump_file)
            root = payload.get("data", payload) if isinstance(payload, dict) else payload
            if isinstance(root, dict):
                log.info("Top-Level-Keys der Antwort: %s", list(root.keys()))
                for k, v in root.items():
                    if isinstance(v, dict):
                        log.info("  %s: dict mit %d Einträgen", k, len(v))
                    elif isinstance(v, list):
                        log.info("  %s: list mit %d Einträgen", k, len(v))
        lessons = normalize(payload)
        von, bis = today.isoformat(), horizon.isoformat()
        vor_filter = len(lessons)
        lessons = [l for l in lessons if von <= l["datum"] <= bis]
        log.info("%s: %d Stunden geparst, %d davon im Zeitraum %s bis %s",
                 account.name, vor_filter, len(lessons), today, horizon)
        by_day: dict[str, list[dict]] = {}
        for les in lessons:
            by_day.setdefault(les["datum"], []).append(les)
        heute = by_day.get(today.isoformat(), [])
        morgen_tag = today + timedelta(days=1)
        morgen = by_day.get(morgen_tag.isoformat(), [])
        ha.push(f"{prefix}_heute", len(heute), day_attributes(account.name, today, heute))
        ha.push(f"{prefix}_morgen", len(morgen), day_attributes(account.name, morgen_tag, morgen))
        woche_tage = []
        woche_markdown_teile = []
        for offset in range(settings.days_ahead + 1):
            tag = today + timedelta(days=offset)
            tag_lessons = by_day.get(tag.isoformat(), [])
            if not tag_lessons:
                continue
            attrs = day_attributes(account.name, tag, tag_lessons)
            woche_tage.append({
                "datum": tag.isoformat(),
                "wochentag": WEEKDAYS[tag.weekday()],
                "schulbeginn": attrs["schulbeginn"],
                "schulende": attrs["schulende"],
                "entfaellt": attrs["entfaellt"],
                "aenderungen": attrs["aenderungen"],
                "lessons": attrs["lessons"],
                "markdown": attrs["markdown"],
            })
            woche_markdown_teile.append(
                f"### {WEEKDAYS[tag.weekday()]}, {tag:%d.%m.}\n{attrs['markdown']}"
            )
        ha.push(f"{prefix}_woche", len(lessons), {
            "friendly_name": f"{account.name} – Stundenplan Woche",
            "icon": "mdi:calendar-week",
            "unit_of_measurement": "Std.",
            "von": today.isoformat(),
            "bis": horizon.isoformat(),
            "tage": woche_tage,
            "markdown": "\n\n".join(woche_markdown_teile) if woche_markdown_teile else "_Keine Stunden im Zeitraum._",
        })
        upcoming = [l for l in lessons if l["_begin"] > now and not l["entfaellt"]]
        nxt = upcoming[0] if upcoming else None
        ha.push(f"{prefix}_naechste_stunde", nxt["fach"] if nxt else "–", {
            "friendly_name": f"{account.name} – nächste Stunde",
            "icon": "mdi:clock-start",
            "beginn": nxt["beginn"] if nxt else "",
            "datum": nxt["datum"] if nxt else "",
            "raum": nxt["raum"] if nxt else "",
            "lehrer": nxt["lehrer"] if nxt else "",
            "status": nxt["status"] if nxt else "",
            "in_minuten": int((nxt["_begin"] - now).total_seconds() // 60) if nxt else None,
            "timestamp": nxt["timestamp"] if nxt else "",
        })
        changes = [l for l in lessons if l["aenderung"]]
        clean = [{k: v for k, v in c.items() if not k.startswith("_")} for c in changes]
        lines = [
            f"- **{WEEKDAYS[datetime.fromisoformat(c['timestamp']).weekday()]} "
            f"{datetime.fromisoformat(c['timestamp']):%d.%m.}**, {c['zeit']} – "
            f"{c['fach']} · {c['icon']} {c['status']}"
            + (f" ({c['kommentar']})" if c["kommentar"] else "")
            for c in changes
        ]
        ha.push(f"{prefix}_aenderungen", len(changes), {
            "friendly_name": f"{account.name} – Änderungen",
            "icon": "mdi:alert-decagram",
            "unit_of_measurement": "Einträge",
            "zeitraum_tage": settings.days_ahead,
            "eintraege": clean,
            "markdown": "\n".join(lines) if lines else "_Keine Änderungen._",
        })
