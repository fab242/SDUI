#!/usr/bin/env python3
"""
main.py - Orchestriert das Grundgerüst: für jeden Account einen
SduiClient aufbauen und alle registrierten Module darauf laufen lassen.
Im Dauerbetrieb läuft zusätzlich ein kleiner Webserver (core/web_server.py)
für Klick-Aktionen aus Home Assistant heraus (z.B. Chat-Nachrichten live
abrufen).

Aufruf:
    python -m app.main --once      einmal durchlaufen, dann beenden
    python -m app.main             Dauerbetrieb, Intervall aus SDUI_INTERVAL,
                                    inkl. Webserver
    python -m app.main --account Lina --module status   gezielt testen
"""
from __future__ import annotations
import argparse
import logging
import os
import sys
import threading
import time
from app.config import Account, Settings, load_settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient
from app.core.web_server import start_server
from app.modules.base import Module
from app.modules.messages import MessagesModule
from app.modules.news import NewsModule
from app.modules.classbook import ClassbookModule
from app.modules.grades import GradesModule
from app.modules.status import StatusModule
from app.modules.timetable import TimetableModule
from app.modules.cloud import CloudModule
from app.modules.calendar import CalendarModule
_log_level = os.getenv("SDUI_LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, _log_level, logging.INFO),
    format="%(asctime)s %(levelname)-7s %(message)s",
)
log = logging.getLogger("sdui.main")
MODULES: list[Module] = [
    StatusModule(),
    TimetableModule(),
    MessagesModule(),
    NewsModule(),
    ClassbookModule(),
    GradesModule(),
    CloudModule(),
    CalendarModule(),
    # HomeworkModule(),
    # AbsenceModule(),
]
def build_clients(settings: Settings) -> dict[str, tuple[Account, SduiClient]]:
    """Ein SduiClient pro Account, wiederverwendet über Polling UND Webserver
    hinweg (gemeinsamer Token-Cache im Speicher, kein Mehrfach-Login)."""
    clients: dict[str, tuple[Account, SduiClient]] = {}
    for account in settings.accounts:
        cache_file = settings.state_dir / f"token_{account.slug}.json"
        client = SduiClient(account.username, account.password, settings.slink, cache_file)
        clients[account.slug] = (account, client)
    return clients
def run_cycle(settings: Settings, clients: dict[str, tuple[Account, SduiClient]],
              only_account: str | None = None, only_module: str | None = None) -> None:
    ha = HaClient(settings.ha_url, settings.ha_token)
    log.info("Synchronisierung gestartet (Konten: %d, Module: %d)",
             len(clients), len(MODULES))
    for account, client in clients.values():
        if only_account and account.name != only_account:
            continue
        for module in MODULES:
            if only_module and module.key != only_module:
                continue
            if not module.applies_to(account):
                log.debug("Modul %s übersprungen für %s (Rolle %s)",
                         module.key, account.name, account.role)
                continue
            try:
                log.debug("Starte Modul %s für %s", module.key, account.name)
                module.run(account, client, ha, settings)
                log.debug("Modul %s für %s erfolgreich", module.key, account.name)
            except Exception:
                log.exception("Modul %s für Account %s fehlgeschlagen",
                              module.key, account.name)
    log.info("Synchronisierung abgeschlossen")
def main() -> int:
    parser = argparse.ArgumentParser(description="Sdui -> Home Assistant Bridge")
    parser.add_argument("--once", action="store_true", help="einmal ausführen und beenden")
    parser.add_argument("--account", help="nur diesen Account verarbeiten (Name)")
    parser.add_argument("--module", help="nur dieses Modul ausführen (key)")
    args = parser.parse_args()
    settings = load_settings()
    clients = build_clients(settings)
    log.info("Gestartet mit %d Account(s): %s",
             len(settings.accounts),
             ", ".join(f"{a.name}({a.role})" for a in settings.accounts))
    log.info("Konfiguration: Intervall=%ss, Vorschau=%s Tage, Entity-Präfix=%s, Log-Level=%s",
             settings.interval, settings.days_ahead, settings.entity_prefix, _log_level)
    if args.once or args.account or args.module:
        run_cycle(settings, clients, args.account, args.module)
        return 0
    web_port = int(os.getenv("SDUI_WEB_PORT", "8099"))
    server = start_server(clients, web_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    while True:
        run_cycle(settings, clients)
        time.sleep(settings.interval)
if __name__ == "__main__":
    sys.exit(main() or 0)
