#!/usr/bin/env python3
"""
Vertretungsplan-Watcher fuer die Evangelische Gemeinschaftsschule Erfurt.

- loggt sich per Formular-Login auf der Schulseite ein
- holt den Vertretungsplan (HTML-Tabellen und/oder verlinkte PDFs)
- filtert alle Eintraege fuer eine Klasse (Default: 7b)
- erkennt Aenderungen ueber einen Hash der normalisierten Eintraege
- publiziert den Stand per MQTT (mit Home-Assistant-Discovery)
- schickt bei Aenderung eine WhatsApp-Nachricht

Lauft als Dauerprozess mit internem Scheduler (Default 07:30 und 18:00)
oder einmalig mit RUN_ONCE=1 bzw. `--once`.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sys
import threading
import time
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - Python 3.9+ bringt zoneinfo mit
    ZoneInfo = None  # type: ignore[misc,assignment]

# ----------------------------------------------------------------------------
# Konfiguration (alles per ENV, siehe .env / docker-compose.yml)
# ----------------------------------------------------------------------------

def env(key: str, default: str | None = None) -> str:
    val = os.environ.get(key, default)
    if val is None:
        raise SystemExit(f"FEHLER: Umgebungsvariable {key} ist nicht gesetzt.")
    return val


def _strip_inline_comment(val: str) -> str:
    """Docker --env-file entfernt '# ...'-Kommentare hinter einem Wert NICHT
    automatisch. Falls trotzdem welche vorkommen, hier sicherheitshalber abschneiden."""
    return val.split("#", 1)[0].strip()


def env_bool(key: str, default: bool = False) -> bool:
    raw = os.environ.get(key, str(default))
    # Falls trotz Warnung ein Inline-Kommentar im Wert haengen blieb
    # (Docker --env-file entfernt "# ..." NICHT automatisch), hier robust abschneiden.
    raw = raw.split("#", 1)[0]
    return raw.strip().lower() in ("1", "true", "yes", "on", "ja")


PLAN_URL = os.environ.get(
    "PLAN_URL",
    "https://www.evangelische-gemeinschaftsschule-erfurt.de/service/vertretungsplan/",
)
SCHOOL_USER = env("SCHOOL_USER")
SCHOOL_PASS = env("SCHOOL_PASS")
KLASSE = _strip_inline_comment(os.environ.get("KLASSE", "7b"))
# Morgens zeigt die Kachel den heutigen Plan, beim abendlichen Abruf den Plan
# für morgen. Zwischen den beiden Prüffenstern findet kein Abruf statt; die
# Umschaltzeit kann trotzdem per ENV angepasst werden.
PLAN_NEXT_DAY_FROM = _strip_inline_comment(os.environ.get("PLAN_NEXT_DAY_FROM", "12:00"))
LOCAL_TIMEZONE = _strip_inline_comment(os.environ.get("TZ", "Europe/Berlin"))

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
STATE_FILE = DATA_DIR / "state.json"
DEBUG_DIR = DATA_DIR / "debug"

# Prüffenster: jeweils ab Startzeit alle fünf Minuten für 30 Minuten
# (z.B. 06:55, 07:00, ..., 07:25). Die Werte können bei Bedarf per ENV
# angepasst werden, ohne den Code zu ändern.
CHECK_WINDOW_STARTS = [t.strip() for t in os.environ.get("CHECK_WINDOW_STARTS", "06:55,15:55").split(",") if t.strip()]
CHECK_WINDOW_MINUTES = max(0, int(_strip_inline_comment(os.environ.get("CHECK_WINDOW_MINUTES", "30"))))
CHECK_INTERVAL_MINUTES = max(1, int(_strip_inline_comment(os.environ.get("CHECK_INTERVAL_MINUTES", "5"))))
NOTIFY_ALWAYS = env_bool("NOTIFY_ALWAYS", False)          # auch ohne Aenderung senden
NOTIFY_ON_EMPTY = env_bool("NOTIFY_ON_EMPTY", True)       # "keine Vertretung" ist auch eine Aenderung
DUMP_RAW = env_bool("DUMP_RAW", False)                    # Rohdaten nach /data/debug schreiben

# HTTP-Statusendpunkt (fuer Home Assistant REST-Sensor, statt MQTT)
HTTP_ENABLED = env_bool("HTTP_ENABLED", True)
HTTP_PORT = int(_strip_inline_comment(os.environ.get("HTTP_PORT", "8199")))

# WhatsApp
WA_PROVIDER = _strip_inline_comment(os.environ.get("WA_PROVIDER", "callmebot")).lower()
CALLMEBOT_PHONE = os.environ.get("CALLMEBOT_PHONE", "")
CALLMEBOT_APIKEY = os.environ.get("CALLMEBOT_APIKEY", "")
WAHA_URL = os.environ.get("WAHA_URL", "http://waha:3000")
WAHA_SESSION = os.environ.get("WAHA_SESSION", "default")
WAHA_CHAT_ID = os.environ.get("WAHA_CHAT_ID", "")                 # z.B. 4915112345678@c.us
WAHA_TEST_CHAT_ID = _strip_inline_comment(os.environ.get("WAHA_TEST_CHAT_ID", ""))
WAHA_PRODUCTION_ENABLED = env_bool("WAHA_PRODUCTION_ENABLED", False)
WAHA_APIKEY = os.environ.get("WAHA_APIKEY", "")
HA_ALLOWED_IP = _strip_inline_comment(os.environ.get("HA_ALLOWED_IP", "192.168.0.127"))

USER_AGENT = os.environ.get(
    "USER_AGENT",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
)

logging.basicConfig(
    level=logging.DEBUG if env_bool("VERBOSE", False) else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("vplan")

# Klasse 7b, 7 b, 7B, aber nicht 17b oder 7bc
KLASSE_RE = re.compile(
    r"(?<![0-9A-Za-zÄÖÜäöü])" + re.escape(KLASSE[:-1]) + r"\s*" + re.escape(KLASSE[-1]) + r"(?![0-9A-Za-zÄÖÜäöü])",
    re.IGNORECASE,
)
KLASSENBEREICH_RE = re.compile(
    r"(?<![0-9A-Za-zÄÖÜäöü])" + re.escape(KLASSE[:-1]) +
    r"\s*([a-z])\s*(?:-|–|bis)\s*(?:" + re.escape(KLASSE[:-1]) + r"\s*)?([a-z])"
    r"(?![0-9A-Za-zÄÖÜäöü])",
    re.IGNORECASE,
)

# Allgemeine Plan-Zusammenfassungen enthalten oft alle Klassen. Sie sind keine
# konkrete Vertretung fuer die beobachtete Klasse und duerfen daher nicht in
# der 7b-Kachel oder in einer WhatsApp-Nachricht auftauchen.
PLAN_SUMMARY_RE = re.compile(
    r"\b(?:klassen?|lehrer)\s+mit\s+(?:änderung|aenderung)|"
    r"\babwesende\s+lehrer|\bgeänderte\s+aufsichten|\bvertretungsplan\s+für\b",
    re.IGNORECASE,
)
PLAN_DATUM_RE = re.compile(
    r"vertretungsplan\s+für\s*:?\s*"
    r"([A-Za-zÄÖÜäöüß]+,\s*\d{1,2}\.\s*[A-Za-zÄÖÜäöüß]+\s+\d{4})",
    re.IGNORECASE,
)
GERMAN_DATE_RE = re.compile(
    r"(?:[A-Za-zÄÖÜäöüß]+,\s*)?(\d{1,2})\.\s*"
    r"(Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s+"
    r"(\d{4})",
    re.IGNORECASE,
)
GERMAN_MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8, "september": 9,
    "oktober": 10, "november": 11, "dezember": 12,
}
GERMAN_WEEKDAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
GERMAN_MONTH_NAMES = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")


# ----------------------------------------------------------------------------
# Login
# ----------------------------------------------------------------------------

def login(session: requests.Session) -> BeautifulSoup:
    """Formular-Login. Das Login-Formular wird automatisch analysiert,
    damit versteckte Felder / CSRF-Token korrekt mitgeschickt werden."""
    r = session.get(PLAN_URL, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    form = None
    for f in soup.find_all("form"):
        if f.find("input", {"type": "password"}):
            form = f
            break
    if form is None:
        log.info("Kein Login-Formular gefunden - vermutlich schon eingeloggt.")
        return soup

    action = urljoin(r.url, form.get("action") or r.url)
    method = (form.get("method") or "post").lower()

    payload: dict[str, str] = {}
    user_field = pass_field = None

    for inp in form.find_all(["input", "select", "textarea", "button"]):
        name = inp.get("name")
        if not name:
            continue
        default_type = "submit" if inp.name == "button" else "text"
        itype = (inp.get("type") or default_type).lower()
        if itype == "password":
            pass_field = name
            payload[name] = SCHOOL_PASS
        elif itype in ("submit", "button", "image"):
            payload[name] = inp.get("value", "")
        elif itype in ("checkbox", "radio"):
            if inp.has_attr("checked"):
                payload[name] = inp.get("value", "on")
        else:
            payload[name] = inp.get("value", "")
            # erstes Text-/E-Mail-Feld = Benutzername
            if user_field is None and itype in ("text", "email"):
                user_field = name

    if user_field is None:
        # Fallback ueber uebliche Feldnamen
        for cand in ("email", "username", "user", "login", "benutzer"):
            if cand in payload:
                user_field = cand
                break
    if user_field:
        payload[user_field] = SCHOOL_USER

    log.debug("Login-Form: action=%s method=%s user=%s pass=%s felder=%s",
              action, method, user_field, pass_field, list(payload))

    if method == "get":
        r2 = session.get(action, params=payload, timeout=30)
    else:
        r2 = session.post(action, data=payload, timeout=30,
                          headers={"Referer": r.url})
    r2.raise_for_status()

    # Nach dem Login sicherheitshalber die Planseite frisch laden
    r3 = session.get(PLAN_URL, timeout=30)
    r3.raise_for_status()
    soup3 = BeautifulSoup(r3.text, "html.parser")

    if soup3.find("input", {"type": "password"}):
        hint = ""
        for sel in ("[class*=error]", "[class*=alert]", "[class*=danger]", "[class*=fehler]"):
            el = soup3.select_one(sel)
            if el:
                t = clean(el.get_text())
                if t:
                    hint = f" Meldung der Seite: '{t}'"
                    break
        if DUMP_RAW:
            DEBUG_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            (DEBUG_DIR / f"login-failed-{stamp}.html").write_text(str(soup3), encoding="utf-8")
            log.info("Seite nach fehlgeschlagenem Login gespeichert: %s",
                      DEBUG_DIR / f"login-failed-{stamp}.html")
        raise RuntimeError(
            "Login fehlgeschlagen - Passwortfeld ist weiterhin sichtbar. "
            "Zugangsdaten pruefen." + hint
        )
    log.info("Login erfolgreich.")
    return soup3


# ----------------------------------------------------------------------------
# Inhalte einsammeln
# ----------------------------------------------------------------------------

def clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def now_local() -> datetime:
    """Zeitstempel immer in deutscher Ortszeit erzeugen, auch im UTC-Container."""
    if ZoneInfo is not None:
        try:
            return datetime.now(ZoneInfo(LOCAL_TIMEZONE))
        except Exception:  # noqa: BLE001
            log.warning("Ungültige Zeitzone %s - nutze Systemzeit.", LOCAL_TIMEZONE)
    return datetime.now()


def target_plan_date() -> date:
    now = now_local()
    try:
        hour, minute = (int(part) for part in PLAN_NEXT_DAY_FROM.split(":", 1))
        switch_minute = hour * 60 + minute
    except ValueError:
        log.warning("Ungültige PLAN_NEXT_DAY_FROM-Zeit %s - nutze 12:00.", PLAN_NEXT_DAY_FROM)
        switch_minute = 12 * 60
    current_minute = now.hour * 60 + now.minute
    return now.date() + timedelta(days=1 if current_minute >= switch_minute else 0)


def format_plan_date(value: date) -> str:
    return f"{GERMAN_WEEKDAYS[value.weekday()]}, {value.day}. {GERMAN_MONTH_NAMES[value.month - 1]} {value.year}"


def dates_in_text(text: str) -> set[date]:
    values: set[date] = set()
    for match in GERMAN_DATE_RE.finditer(text):
        month = GERMAN_MONTHS.get(match.group(2).lower())
        if not month:
            continue
        try:
            values.add(date(int(match.group(3)), month, int(match.group(1))))
        except ValueError:
            continue
    return values


def rows_from_html(soup: BeautifulSoup, target_date: date) -> list[str]:
    """Alle Tabellenzeilen als ' | '-getrennte Strings, inkl. Kontext (Datum/Ueberschrift)."""
    page_dates = dates_in_text(clean(soup.get_text(" ")))
    if target_date not in page_dates:
        log.info("Für %s ist auf der Schulseite noch kein Vertretungsplan vorhanden.",
                 format_plan_date(target_date))
        return []

    out: list[str] = []
    for table in soup.find_all("table"):
        # Ueberschrift ueber der Tabelle als Kontext (meist das Datum)
        context = ""
        prev = table.find_previous(["h1", "h2", "h3", "h4", "h5", "caption", "strong", "p"])
        if prev:
            context = clean(prev.get_text())[:80]
        # Auf Seiten mit mehreren Plänen nur die Tabelle des Zieltags verwenden.
        table_dates = dates_in_text(f"{context} {clean(table.get_text(' '))}")
        if table_dates and target_date not in table_dates:
            continue
        for tr in table.find_all("tr"):
            cells = [clean(td.get_text(" ")) for td in tr.find_all(["td", "th"])]
            cells = [c for c in cells if c]
            if not cells:
                continue
            line = " | ".join(cells)
            if context:
                line = f"[{context}] {line}"
            out.append(line)
    return out


def text_lines_from_html(soup: BeautifulSoup) -> list[str]:
    """Fallback, falls der Plan nicht als Tabelle ausgeliefert wird."""
    main = soup.find("main") or soup.find(id="content") or soup.body or soup
    lines = [clean(l) for l in main.get_text("\n").split("\n")]
    return [l for l in lines if l]


def pdf_links(soup: BeautifulSoup, base_url: str) -> list[str]:
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if ".pdf" in href.lower() or "download" in href.lower():
            if ".pdf" in href.lower():
                links.append(urljoin(base_url, href))
    return list(dict.fromkeys(links))


def lines_from_pdf(session: requests.Session, url: str) -> list[str]:
    try:
        import pdfplumber
    except ImportError:
        log.warning("pdfplumber nicht installiert - PDF %s wird uebersprungen.", url)
        return []
    try:
        r = session.get(url, timeout=60)
        r.raise_for_status()
        tmp = DATA_DIR / "tmp.pdf"
        tmp.write_bytes(r.content)
        lines: list[str] = []
        with pdfplumber.open(tmp) as pdf:
            for page in pdf.pages:
                for table in page.extract_tables() or []:
                    for row in table:
                        cells = [clean(c) for c in row if clean(c or "")]
                        if cells:
                            lines.append(" | ".join(cells))
                txt = page.extract_text() or ""
                lines.extend(clean(l) for l in txt.split("\n") if clean(l))
        tmp.unlink(missing_ok=True)
        return lines
    except Exception as e:  # noqa: BLE001
        log.warning("PDF %s konnte nicht gelesen werden: %s", url, e)
        return []


def collect_entries(session: requests.Session, soup: BeautifulSoup, target_date: date) -> list[str]:
    # Die Seite liefert denselben Plan als HTML-Tabelle *und* PDF. Das PDF
    # enthält ihn zusätzlich nochmals als Tabellen- und Fliesstext; beides
    # würde dieselben Stunden mehrfach erzeugen. HTML ist daher die bevorzugte
    # Quelle, sobald dort konkrete Einträge für die Zielklasse stehen.
    html_raw = rows_from_html(soup, target_date)
    html_entries = entries_for_class(html_raw)
    if html_entries:
        raw = html_raw
        entries = html_entries
    else:
        # Liegt für den Zieltag kein HTML-Plan vor, darf keinesfalls der
        # heutige PDF-Plan als morgiger Plan angezeigt werden.
        raw = html_raw
        entries = []

    if DUMP_RAW:
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        stamp = now_local().strftime("%Y%m%d-%H%M%S")
        (DEBUG_DIR / f"raw-{stamp}.txt").write_text("\n".join(raw), encoding="utf-8")
        (DEBUG_DIR / f"page-{stamp}.html").write_text(str(soup), encoding="utf-8")
        log.info("Rohdaten nach %s geschrieben.", DEBUG_DIR)

    return entries


def entries_for_class(raw: list[str]) -> list[str]:
    hits = []
    for line in raw:
        entry = entry_for_class(line)
        if entry:
            hits.append(entry)
    # Duplikate raus, Reihenfolge erhalten
    seen, entries = set(), []
    for h in hits:
        if h not in seen:
            seen.add(h)
            entries.append(h)
    return entries


def entry_for_class(line: str) -> str | None:
    """Gibt nur eine konkrete Unterrichtszeile fuer KLASSE zurueck.

    Die Schulseite liefert neben Unterrichtszeilen eine Sammelzeile wie
    "Klassen mit Aenderung: 5c, ... 7b, ...". 7b kommt darin zwar vor, die
    Zeile beschreibt aber keine Aenderung *fuer* 7b. Bei Tabellen muss die
    Klasse deshalb in der ersten Spalte stehen; bei PDF-Texten am Zeilenanfang.
    """
    text = clean(line)
    if not text or PLAN_SUMMARY_RE.search(text):
        return None

    context_match = re.match(r"^(\[[^\]]+\]\s*)", text)
    context = context_match.group(1) if context_match else ""
    body = text[len(context):]

    if "|" in body:
        cells = [cell.strip() for cell in body.split("|")]
        if not cells or not class_field_contains_target(cells[0]):
            return None
        # Die Tabelle liefert Klasse, Stunde, Fach und mehrere Leer-/---Spalten.
        # Fuer Dashboard und Nachricht nur die lesbare Information ausgeben.
        stunde = cells[1] if len(cells) > 1 else ""
        details = [cell for cell in cells[2:] if cell and cell != "---"]
        text = " · ".join(details)
        if stunde and text:
            return f"{stunde}. Stunde · {text}"
        return text or stunde or None

    match = class_prefix_match(body)
    if not match:
        return None
    remainder = body[match.end():].lstrip()
    if not remainder or remainder.startswith((",", ";")):
        return None
    # PDF-Zeilen ohne Tabellenstriche: nur Stunden-/Ausfallzeilen behalten.
    if not re.search(r"\b\d+(?:\s*-\s*\d+)?\b|fäll?t\s+aus|faell?t\s+aus|"
                     r"entfäll?t|entfaell?t|vertret", remainder, re.IGNORECASE):
        return None
    return remainder


def class_field_contains_target(value: str) -> bool:
    """Erkennt 7b sowohl einzeln als auch innerhalb eines Bereichs wie 7a-7c."""
    if KLASSE_RE.search(value):
        return True
    target_letter = KLASSE[-1].lower()
    for match in KLASSENBEREICH_RE.finditer(value):
        start, end = match.group(1).lower(), match.group(2).lower()
        if min(start, end) <= target_letter <= max(start, end):
            return True
    return False


def class_prefix_match(value: str) -> re.Match | None:
    """Wie class_field_contains_target, aber nur wenn die Zeile mit der Klasse beginnt."""
    exact = KLASSE_RE.match(value)
    if exact:
        return exact
    range_match = KLASSENBEREICH_RE.match(value)
    if not range_match:
        return None
    target_letter = KLASSE[-1].lower()
    start, end = range_match.group(1).lower(), range_match.group(2).lower()
    return range_match if min(start, end) <= target_letter <= max(start, end) else None


# ----------------------------------------------------------------------------
# Zustand / Hash
# ----------------------------------------------------------------------------

def fingerprint(entries: list[str]) -> str:
    norm = "\n".join(sorted(e.lower() for e in entries))
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()



def classify_plan_update(
    entries: list[str],
    plan_datum: str,
    state: dict,
    notify_always: bool = False,
    notify_on_empty: bool = True,
) -> tuple[str, bool, bool, bool]:
    """Bewertet Änderungen immer innerhalb desselben Plandatums.

    Ein neu beobachteter Tag ist ein eigener Ausgangsstand. Ein leerer Plan für
    diesen Tag löst keine Nachricht aus; vorhandene Einträge werden einmalig
    gemeldet. Danach führen nur echte Änderungen desselben Tages zur Meldung.
    """
    fp = fingerprint(entries)
    prev_fp = state.get("fingerprint")
    prev_plan_datum = str(state.get("plan_datum") or "")
    first_for_plan = prev_fp is None or prev_plan_datum != plan_datum
    changed = not first_for_plan and fp != prev_fp

    if notify_always:
        should_notify = True
    elif first_for_plan:
        should_notify = bool(entries)
    else:
        should_notify = changed and (bool(entries) or notify_on_empty)

    return fp, changed, first_for_plan, should_notify


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {}


def save_state(state: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


# ----------------------------------------------------------------------------
# Ausgabe / Benachrichtigung
# ----------------------------------------------------------------------------

def format_message(entries: list[str], changed: bool, plan_datum: str = "") -> str:
    head = f"Vertretungsplan für: *{plan_datum or KLASSE}*"
    if changed:
        head += " – Änderung!"
    stamp = now_local().strftime("%d.%m.%Y %H:%M")
    if not entries:
        return f"{head}\n{stamp}\n\nKeine Einträge für {KLASSE}."
    body = "\n".join(f"• {e}" for e in entries)
    return f"{head}\n{stamp}\n\n{body}"


def send_whatsapp(text: str) -> None:
    if WA_PROVIDER == "none":
        log.info("WhatsApp deaktiviert (WA_PROVIDER=none).")
        return
    try:
        if WA_PROVIDER == "callmebot":
            if not (CALLMEBOT_PHONE and CALLMEBOT_APIKEY):
                log.warning("CallMeBot nicht konfiguriert - keine WhatsApp-Nachricht.")
                return
            r = requests.get(
                "https://api.callmebot.com/whatsapp.php",
                params={"phone": CALLMEBOT_PHONE, "text": text, "apikey": CALLMEBOT_APIKEY},
                timeout=30,
            )
            r.raise_for_status()
            log.info("WhatsApp via CallMeBot gesendet.")
        elif WA_PROVIDER == "waha":
            headers = {"Content-Type": "application/json"}
            if WAHA_APIKEY:
                headers["X-Api-Key"] = WAHA_APIKEY
            targets: list[tuple[str, str]] = []
            if WAHA_TEST_CHAT_ID:
                targets.append(("Test-Chat", WAHA_TEST_CHAT_ID))
            if WAHA_PRODUCTION_ENABLED and WAHA_CHAT_ID:
                targets.append(("Produktiv-Chat", WAHA_CHAT_ID))
            if not targets:
                log.warning("Kein WAHA-Ziel aktiv: WAHA_TEST_CHAT_ID setzen oder Produktiv-Chat freigeben.")
                return
            for label, chat_id in targets:
                r = requests.post(
                    f"{WAHA_URL.rstrip('/')}/api/sendText",
                    json={"session": WAHA_SESSION, "chatId": chat_id, "text": text},
                    headers=headers,
                    timeout=30,
                )
                r.raise_for_status()
                log.info("WhatsApp via WAHA an %s gesendet.", label)
        else:
            log.warning("Unbekannter WA_PROVIDER: %s", WA_PROVIDER)
    except Exception as e:  # noqa: BLE001
        log.error("WhatsApp-Versand fehlgeschlagen: %s", e)


def _waha_headers() -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if WAHA_APIKEY:
        headers["X-Api-Key"] = WAHA_APIKEY
    return headers


def waha_session_status() -> tuple[str, str]:
    """Liest den WAHA-Sessionstatus fuer Home Assistant, ohne Geheimnisse auszugeben."""
    if WA_PROVIDER != "waha":
        return "NICHT_KONFIGURIERT", "WA_PROVIDER ist nicht auf waha gesetzt."
    try:
        response = requests.get(
            f"{WAHA_URL.rstrip('/')}/api/sessions/{WAHA_SESSION}",
            headers=_waha_headers(),
            timeout=10,
        )
        if not response.ok:
            return "FEHLER", f"WAHA antwortet mit HTTP {response.status_code}."
        payload = response.json()
        status = str(payload.get("status") or "UNBEKANNT")
        return status, ""
    except Exception:  # Die genaue URL bzw. Netzwerkdetails nicht an HA weitergeben.
        return "FEHLER", "WAHA ist nicht erreichbar."


def restart_waha_session() -> tuple[bool, str, str]:
    """Startet die WAHA-Session ueber die bereits vorhandene, geschuetzte API-Verbindung."""
    if WA_PROVIDER != "waha":
        return False, "", "WA_PROVIDER ist nicht auf waha gesetzt."
    try:
        response = requests.post(
            f"{WAHA_URL.rstrip('/')}/api/sessions/{WAHA_SESSION}/restart",
            headers=_waha_headers(),
            timeout=20,
        )
        if not response.ok:
            return False, "", f"WAHA antwortet mit HTTP {response.status_code}."
        payload = response.json()
        return True, str(payload.get("status") or "STARTING"), ""
    except Exception:
        return False, "", "WAHA ist nicht erreichbar."


# ----------------------------------------------------------------------------
# HTTP-Statusendpunkt (Home Assistant fragt das per REST-Sensor ab)
# ----------------------------------------------------------------------------

_status_lock = threading.Lock()
_latest_status: dict = {
    "klasse": KLASSE,
    "status": "Noch keine Prüfung",
    "anzahl": 0,
    "eintraege": [],
    "text": "Noch keine Prüfung durchgeführt.",
    "geaendert": False,
    "letzte_pruefung": None,
    "fehler": "",
    "whatsapp_status": "UNBEKANNT",
    "whatsapp_fehler": "",
    "plan_datum": "",
}


def restore_cached_status() -> None:
    """Macht den zuletzt erfolgreichen Lauf nach einem Neustart sofort für HA sichtbar.

    Der Scheduler darf beim Start bewusst nicht erneut abrufen (und damit auch keine
    WhatsApp-Nachricht auslösen). Der in /data gespeicherte Plan ist aber weiterhin
    gültig und wird deshalb nur als Anzeigezustand wiederhergestellt.
    """
    state = load_state()
    entries = state.get("entries")
    if not isinstance(entries, list):
        return
    entries = [str(entry) for entry in entries]
    last_check = state.get("last_check")
    with _status_lock:
        _latest_status.update({
            "klasse": KLASSE,
            "status": f"{len(entries)} Einträge" if entries else "Keine Vertretung",
            "anzahl": len(entries),
            "eintraege": entries,
            "text": "\n".join(f"- {entry}" for entry in entries) if entries else f"Keine Einträge für {KLASSE}.",
            "geaendert": False,
            "letzte_pruefung": last_check,
            "fehler": "",
            "plan_datum": str(state.get("plan_datum") or ""),
        })
    log.info("Letzten gespeicherten Status wiederhergestellt: %s", _latest_status["status"])


def update_status(entries: list[str], changed: bool, error: str | None = None, plan_datum: str = "") -> None:
    status = "Fehler" if error else (f"{len(entries)} Einträge" if entries else "Keine Vertretung")
    with _status_lock:
        _latest_status.update({
            "klasse": KLASSE,
            "status": status,
            "anzahl": len(entries),
            "eintraege": entries,
            "text": "\n".join(f"- {e}" for e in entries) if entries else f"Keine Einträge für {KLASSE}.",
            "geaendert": changed,
            "letzte_pruefung": now_local().isoformat(timespec="seconds"),
            "fehler": error or "",
            "plan_datum": plan_datum,
        })
    log.info("Status aktualisiert: %s", status)


class _StatusHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # ruhiger geloggt als der Default
        log.debug("HTTP %s - %s", self.address_string(), fmt % args)

    def do_GET(self):
        if self.path.rstrip("/") in ("", "/status"):
            whatsapp_status, whatsapp_fehler = waha_session_status()
            with _status_lock:
                status = dict(_latest_status)
            status.update({
                "whatsapp_status": whatsapp_status,
                "whatsapp_fehler": whatsapp_fehler,
            })
            body = json.dumps(status, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path.rstrip("/") == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"ok")
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path.rstrip("/") != "/waha/reconnect":
            self.send_response(404)
            self.end_headers()
            return
        if self.client_address[0] != HA_ALLOWED_IP:
            self.send_response(403)
            self.end_headers()
            return

        ok, status, error = restart_waha_session()
        body = json.dumps({
            "ok": ok,
            "whatsapp_status": status,
            "fehler": error,
        }, ensure_ascii=False).encode("utf-8")
        self.send_response(200 if ok else 502)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_http_server() -> None:
    if not HTTP_ENABLED:
        return
    server = ThreadingHTTPServer(("0.0.0.0", HTTP_PORT), _StatusHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    log.info("HTTP-Statusendpunkt läuft auf Port %d (/status, /health).", HTTP_PORT)


# ----------------------------------------------------------------------------
# Ein Durchlauf
# ----------------------------------------------------------------------------

def run_once() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    test_raw = os.environ.get("TEST_ENTRIES", "").strip()
    if test_raw:
        log.warning("TESTMODUS aktiv - es wird NICHT die Schulseite abgerufen, "
                    "sondern ein erfundener Eintrag verwendet.")
        entries = [line.strip() for line in test_raw.split("||") if line.strip()]
        plan_datum = ""
    else:
        target_date = target_plan_date()
        plan_datum = format_plan_date(target_date)
        log.info("Prüfe Vertretungsplan für Klasse %s am %s ...", KLASSE, plan_datum)
        try:
            with requests.Session() as s:
                s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "de-DE,de;q=0.9"})
                soup = login(s)
                entries = collect_entries(s, soup, target_date)
        except Exception as e:  # noqa: BLE001
            log.exception("Abruf fehlgeschlagen: %s", e)
            update_status([], False, error=str(e))
            return

    state = load_state()
    fp, changed, first_for_plan, should_notify = classify_plan_update(
        entries,
        plan_datum,
        state,
        notify_always=NOTIFY_ALWAYS,
        notify_on_empty=NOTIFY_ON_EMPTY,
    )

    log.info(
        "%d Einträge gefunden, geändert=%s (erster Lauf für Datum=%s)",
        len(entries),
        changed,
        first_for_plan,
    )

    update_status(entries, changed, plan_datum=plan_datum)

    if should_notify:
        send_whatsapp(format_message(entries, changed, plan_datum))
    else:
        log.info("Keine Änderung - keine Nachricht.")

    state.update({
        "fingerprint": fp,
        "entries": entries,
        "plan_datum": plan_datum,
        "last_check": now_local().isoformat(timespec="seconds"),
        "last_change": now_local().isoformat(timespec="seconds") if changed else state.get("last_change"),
    })
    save_state(state)


# ----------------------------------------------------------------------------
# Scheduler
# ----------------------------------------------------------------------------

def main() -> None:
    once = "--once" in sys.argv or env_bool("RUN_ONCE", False)
    if once:
        run_once()
        return

    restore_cached_status()
    start_http_server()
    log.info("Scheduler gestartet. Prüffenster: %s, alle %d Min. für %d Min. (TZ=%s)",
             ", ".join(CHECK_WINDOW_STARTS), CHECK_INTERVAL_MINUTES,
             CHECK_WINDOW_MINUTES, os.environ.get("TZ", "system"))
    if env_bool("RUN_AT_START", False):
        run_once()

    last_fired: str | None = None
    while True:
        now = now_local()
        key = now.strftime("%Y-%m-%d %H:%M")
        if is_check_time(now) and key != last_fired:
            last_fired = key
            run_once()
        time.sleep(20)


def is_check_time(now: datetime) -> bool:
    """True in einem geplanten Zeitfenster, aber nur im Fünf-Minuten-Takt."""
    current_minute = now.hour * 60 + now.minute
    for start in CHECK_WINDOW_STARTS:
        try:
            hour, minute = (int(part) for part in start.split(":", 1))
            start_minute = hour * 60 + minute
        except ValueError:
            log.warning("Ungültige CHECK_WINDOW_STARTS-Zeit ignoriert: %s", start)
            continue
        elapsed = current_minute - start_minute
        if 0 <= elapsed <= CHECK_WINDOW_MINUTES and elapsed % CHECK_INTERVAL_MINUTES == 0:
            return True
    return False


if __name__ == "__main__":
    main()
