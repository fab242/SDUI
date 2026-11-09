"""Regressionstest: keine Doppelversendung bei mehr als 200 Terminen.

Ausfuehren: python -m unittest discover -s termine-chat/tests
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

APP_DIR = Path(__file__).resolve().parents[1]


def load_app(data_dir: str):
    os.environ.update({
        "HA_URL": "http://ha.invalid", "HA_TOKEN": "x", "WAHA_URL": "http://waha.invalid",
        "WAHA_TERMINE_CHAT_ID": "chat@test", "DRY_RUN": "false", "DATA_DIR": data_dir,
    })
    sys.path.insert(0, str(APP_DIR))
    try:
        sys.modules.pop("app", None)
        return importlib.import_module("app")
    finally:
        sys.path.remove(str(APP_DIR))


def make_events(count: int, start: int = 100000) -> list[dict]:
    # Kleine IDs sortieren zuerst - genau diese fielen frueher aus der Historie.
    return [{"id": start + i, "typ": "hausaufgabe", "titel": f"Aufgabe {i}", "beginn": "2026-11-10T08:00:00Z"} for i in range(count)]


class VersandhistorieTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = load_app(self.tmp.name)
        self.sent: list[str] = []
        self.send_patch = mock.patch.object(self.app, "send_message", side_effect=self.sent.append)
        self.send_patch.start()
        # Kein HTTP-Aufruf an Home Assistant fuer den Statussensor.
        self.status_patch = mock.patch.object(self.app, "set_status")
        self.status_patch.start()

    def tearDown(self):
        self.send_patch.stop()
        self.status_patch.stop()
        self.tmp.cleanup()

    def run_with(self, events):
        with mock.patch.object(self.app, "get_events", return_value=events):
            self.app.run_once()

    def test_mehr_als_200_termine_werden_nur_einmal_gesendet(self):
        events = make_events(205)
        self.app.save_state({"sent_event_keys": []})
        self.run_with(events)
        self.assertEqual(len(self.sent), 205)
        for _ in range(5):
            self.run_with(events)
        self.assertEqual(len(self.sent), 205, "Termine wurden erneut gesendet")

    def test_alter_zustand_mit_200er_kuerzung_endet_nach_einem_lauf(self):
        # Zustand wie im Fehlerfall: die 5 kleinsten IDs fehlen in der Historie.
        events = make_events(205)
        keys = sorted(str(e["id"]) for e in events)
        self.app.save_state({"sent_event_keys": keys[-200:]})
        self.run_with(events)
        self.assertEqual(len(self.sent), 5)
        for _ in range(3):
            self.run_with(events)
        self.assertEqual(len(self.sent), 5, "Schleife besteht weiter")

    def test_leerer_sensor_veraendert_historie_nicht(self):
        events = make_events(10)
        self.app.save_state({"sent_event_keys": [str(e["id"]) for e in events]})
        self.run_with([])
        self.run_with(events)
        self.assertEqual(self.sent, [])

    def test_obergrenze_verwirft_nur_nicht_mehr_vorhandene_termine(self):
        self.app.MAX_SENT_KEYS = 1000
        alte = [f"alt-{i}" for i in range(1200)]
        events = make_events(300)
        self.app.save_state({"sent_event_keys": alte + [str(e["id"]) for e in events]})
        self.run_with(events)
        state = json.loads(self.app.STATE_FILE.read_text(encoding="utf-8"))
        gespeichert = state["sent_event_keys"]
        self.assertEqual(len(gespeichert), 1000)
        self.assertTrue({str(e["id"]) for e in events} <= set(gespeichert))
        self.assertEqual(self.sent, [])

    def test_abbruch_wiederholt_bereits_gesendete_termine_nicht(self):
        events = make_events(5)
        self.app.save_state({"sent_event_keys": []})
        calls = []

        def flaky(text):
            if len(calls) == 3:
                raise RuntimeError("WAHA weg")
            calls.append(text)

        with mock.patch.object(self.app, "send_message", side_effect=flaky):
            with self.assertRaises(RuntimeError):
                self.run_with(events)
        self.run_with(events)
        self.assertEqual(len(calls) + len(self.sent), 5)

    def test_einmaliger_neuversand_bleibt_einmalig(self):
        events = make_events(250)
        self.app.save_state({"sent_event_keys": [str(e["id"]) for e in events]})
        self.app.RESEND_ALL_NOW = True
        self.run_with(events)
        self.assertEqual(len(self.sent), 250)
        self.run_with(events)
        self.assertEqual(len(self.sent), 250, "Neuversand darf nur einmal greifen")


if __name__ == "__main__":
    unittest.main()
