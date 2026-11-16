"""modules/grades.py - Notenabruf aus cevex Home.InfoPoint."""
from __future__ import annotations

import logging
import os
import re
import html
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import requests

from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.modules.base import Module

log = logging.getLogger("sdui.grades")
GRADE_RE = re.compile(r"^(?:[1-6](?:[+-])?|[1-6],[0-9])$")


class TableParser(HTMLParser):
    """Schlanker Tabellenleser ohne zusätzliche Container-Abhängigkeiten."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._table: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "table" and self._table is None:
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None and self._table is not None:
            if self._row:
                self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            if self._table:
                self.tables.append(self._table)
            self._table = None


def fetch_page(settings: Settings) -> str:
    """Meldet sich am InfoPoint an und lädt die geschützte Datenansicht."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "de-DE,de;q=0.9",
    })
    # Die Landingpage setzt die PHP-Sitzung, die der Login benötigt.
    landing_url = urljoin(settings.infopoint_url, "default.php")
    landing = session.get(landing_url, timeout=30)
    landing.raise_for_status()
    login_url = urljoin(landing.url, "login.php")
    response = session.post(
        login_url,
        data={"username": settings.infopoint_username,
              "password": settings.infopoint_password,
              "login": "Anmelden"},
        headers={"Referer": landing.url, "Origin": "https://homeinfopoint.de"},
        timeout=30,
    )
    response.raise_for_status()
    data_response = session.get(urljoin(settings.infopoint_url, "getdata.php"), timeout=30)
    data_response.raise_for_status()
    if os.getenv("INFOPOINT_DEBUG_DUMP"):
        dump_dir = Path(settings.state_dir) / "dump"
        dump_dir.mkdir(parents=True, exist_ok=True)
        (dump_dir / "infopoint_login.html").write_text(response.text, encoding="utf-8")
        (dump_dir / "infopoint.html").write_text(data_response.text, encoding="utf-8")
    if "name=\"password\"" in data_response.text.lower():
        raise RuntimeError("InfoPoint-Login fehlgeschlagen.")
    return data_response.text


def parse_grades(page: str) -> tuple[list[dict], str]:
    """Liest die fachspezifischen Bewertungstabellen des InfoPoints."""
    subjects: list[dict] = []
    pattern = re.compile(r"<h3[^>]*>.*?</a>\s*-\s*(.*?)</h3>\s*<table[^>]*>(.*?)</table>",
                         re.IGNORECASE | re.DOTALL)
    for title_html, table_html in pattern.findall(page):
        parser = TableParser()
        parser.feed(f"<table>{table_html}</table>")
        if not parser.tables:
            continue
        rows = parser.tables[0]
        if not rows or "Zensur / Leistung" not in rows[0]:
            continue
        headers = rows[0]
        entries = [dict(zip(headers, row)) for row in rows[1:]]
        subjects.append({
            "fach": html.unescape(re.sub(r"<[^>]+>", "", title_html)).strip(),
            "noten": entries,
        })
    update = re.search(r"Letzte Aktualisierung:\s*([^<]+)", page, re.IGNORECASE)
    return subjects, html.unescape(update.group(1)).strip() if update else ""


def parse_absences(page: str) -> dict[str, str]:
    """Liest die Zusammenfassung der Fehlzeiten aus der InfoPoint-Seite."""
    parser = TableParser()
    parser.feed(page)
    labels = {
        "Fehltage": "fehltage",
        "Unentschuldigte Fehltage": "unentschuldigte_fehltage",
        "Fehlstunden": "fehlstunden",
        "Unentschuldigte Fehlstunden": "unentschuldigte_fehlstunden",
    }
    values = {key: "0" for key in labels.values()}
    for table in parser.tables:
        for row in table:
            if len(row) < 2:
                continue
            key = labels.get(row[0].strip())
            if key:
                values[key] = row[1].strip()
    return values


class GradesModule(Module):
    key = "grades"

    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        if not settings.infopoint_url or not settings.infopoint_username or not settings.infopoint_password:
            return
        target_slug = settings.infopoint_account_slug or next(
            (item.slug for item in settings.accounts if item.role == "kind"), account.slug
        )
        if account.slug != target_slug:
            return
        try:
            page = fetch_page(settings)
            if os.getenv("INFOPOINT_DEBUG_DUMP"):
                dump_file = Path(settings.state_dir) / "dump" / "infopoint.html"
                dump_file.parent.mkdir(parents=True, exist_ok=True)
                dump_file.write_text(page, encoding="utf-8")
                log.info("InfoPoint-Rohdaten geschrieben: %s", dump_file)
            subjects, updated_at = parse_grades(page)
            absences = parse_absences(page)
            grade_count = sum(len(subject["noten"]) for subject in subjects)
            ha.push(f"sensor.{settings.entity_prefix}_noten", grade_count, {
                "friendly_name": "Noten",
                "icon": "mdi:school-outline",
                "anzahl_noten": grade_count,
                "faecher": subjects,
                "zuletzt_aktualisiert": updated_at,
            })
            ha.push(f"sensor.{settings.entity_prefix}_fehlzeiten", absences["fehltage"], {
                "friendly_name": "Fehlzeiten",
                "icon": "mdi:calendar-remove-outline",
                **absences,
                "zuletzt_aktualisiert": updated_at,
            })
            ha.push(f"sensor.{settings.entity_prefix}_infopoint_status", "verbunden", {
                "friendly_name": "InfoPoint Status",
                "icon": "mdi:check-network-outline",
                "letzte_pruefung": updated_at,
                "fehler": "",
            })
            log.info("InfoPoint: %d Fächer, %d Noten erkannt", len(subjects), grade_count)
        except Exception as err:
            ha.push(f"sensor.{settings.entity_prefix}_infopoint_status", "fehler", {
                "friendly_name": "InfoPoint Status",
                "icon": "mdi:network-off-outline",
                "fehler": str(err),
            })
            ha.push(f"sensor.{settings.entity_prefix}_noten", "unverfuegbar", {
                "friendly_name": "Noten",
                "icon": "mdi:school-outline",
                "fehler": str(err),
            })
            raise
