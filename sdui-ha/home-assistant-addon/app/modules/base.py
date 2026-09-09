"""
modules/base.py - Vertrag für alle Feature-Module (Status, Stundenplan,
Nachrichten, Hausaufgaben, Krankmeldung, ...).

Jedes Modul bekommt beim Aufruf einen fertig eingeloggten SduiClient für
GENAU EINEN Account und pusht seine Ergebnisse selbst über den HaClient.
So bleibt main.py schlank: es iteriert nur über Accounts x Module.

Ein Modul entscheidet selbst, ob es für eine Rolle (kind/erwachsener)
überhaupt zuständig ist - siehe applies_to().
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.config import Account, Settings
from app.core.ha_client import HaClient
from app.core.sdui_client import SduiClient


class Module(ABC):
    #: kurzer Name, taucht in Logs und Entity-IDs auf, z.B. "timetable"
    key: str = "module"

    def applies_to(self, account: Account) -> bool:
        """Standard: Modul läuft für jeden Account. In Unterklassen überschreiben,
        z.B. `return account.role == "kind"` für den Stundenplan."""
        return True

    @abstractmethod
    def run(self, account: Account, client: SduiClient,
            ha: HaClient, settings: Settings) -> None:
        """Daten holen, verarbeiten, per ha.push() ablegen.
        Exceptions werden vom Aufrufer (main.py) abgefangen und geloggt -
        ein Modulfehler darf die anderen Module/Accounts nicht stoppen."""
        raise NotImplementedError
