"""Tests fuer Test-Empfaenger, TEST-Kennzeichnung und Test-Button.

Ausfuehren: python -m unittest discover -s termine-chat/tests
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

APP_DIR = Path(__file__).resolve().parents[1]
GRUPPE = "produktiv@g.us"
TESTGRUPPE = "test@g.us"
FABIAN = "fabian@c.us"


def load_app(data_dir: str, **extra: str):
    env = {
        "HA_URL": "http://ha.invalid", "HA_TOKEN": "x", "WAHA_URL": "http://waha.invalid",
        "WAHA_TERMINE_CHAT_ID": GRUPPE, "DRY_RUN": "false", "DATA_DIR": data_dir,
        "WAHA_FABIAN_CHAT_ID": FABIAN, "WAHA_TEST_CHAT_ID": TESTGRUPPE,
        "DRY_RUN_SEND_TO_FABIAN": "false", "TEST_BUTTON_ENTITY": "input_button.test",
    }
    env.update(extra)
    os.environ.update(env)
    sys.path.insert(0, str(APP_DIR))
    try:
        sys.modules.pop("app", None)
        return importlib.import_module("app")
    finally:
        sys.path.remove(str(APP_DIR))


def event(eid: int, titel: str, tage: int) -> dict:
    beginn = (datetime.now(timezone.utc) + timedelta(days=tage)).isoformat()
    return {"id": eid, "titel": titel, "beginn": beginn, "beschreibung": "Seite 1"}


class Basis(unittest.TestCase):
    extra: dict = {}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = load_app(self.tmp.name, **self.extra)
        self.versand: list[tuple[str, str]] = []
        self.patches = [
            mock.patch.object(self.app, "_send_to_chat", side_effect=lambda c, t: self.versand.append((c, t))),
            mock.patch.object(self.app, "set_status"),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def empfaenger(self) -> set[str]:
        return {chat for chat, _ in self.versand}


class VersandZielTest(Basis):
    def test_dry_run_testversand_nur_an_testgruppe_mit_kennzeichnung(self):
        self.app.DRY_RUN, self.app.DRY_RUN_SEND_TO_FABIAN = True, True
        self.app.send_message("Termin A")
        self.assertEqual(self.versand, [(TESTGRUPPE, "🧪 TEST\nTermin A")])

    def test_dry_run_ohne_testversand_sendet_nichts(self):
        self.app.DRY_RUN, self.app.DRY_RUN_SEND_TO_FABIAN = True, False
        self.app.send_message("Termin A")
        self.assertEqual(self.versand, [])

    def test_produktiv_an_gruppe_ohne_kennzeichnung(self):
        self.app.send_message("Termin A")
        self.assertEqual(self.versand, [(GRUPPE, "Termin A")])


class RueckfallTest(Basis):
    extra = {"WAHA_TEST_CHAT_ID": ""}

    def test_ohne_test_chat_id_gilt_fabian(self):
        self.assertEqual(self.app.TEST_CHAT_ID, FABIAN)
        self.app.DRY_RUN, self.app.DRY_RUN_SEND_TO_FABIAN = True, True
        self.app.send_message("Termin A")
        self.assertEqual(self.empfaenger(), {FABIAN})


class TestnachrichtTest(Basis):
    def test_naechster_relevanter_termin_nur_an_testgruppe_historie_unveraendert(self):
        self.app.save_state({"sent_event_keys": ["1"]})
        termine = [event(1, "Test Mathe", 9), event(2, "Test Deutsch", 2),
                   event(3, "Ausflug", 1), event(4, "Test alt", -3)]
        with mock.patch.object(self.app, "get_events", return_value=termine):
            self.app.send_test_message()
        self.assertEqual(self.empfaenger(), {TESTGRUPPE})
        self.assertEqual(len(self.versand), 1)
        self.assertIn("Test Deutsch", self.versand[0][1])
        self.assertTrue(self.versand[0][1].startswith("🧪 TEST"))
        self.assertEqual(self.app.load_state(), {"sent_event_keys": ["1"]})

    def test_beispieltermin_wenn_nichts_ansteht(self):
        with mock.patch.object(self.app, "get_events", return_value=[event(1, "Ausflug", 2)]):
            self.app.send_test_message()
        self.assertIn("Beispieltermin", self.versand[0][1])
        self.assertEqual(self.empfaenger(), {TESTGRUPPE})


class ButtonTest(Basis):
    def druecke(self, *zustaende):
        with mock.patch.object(self.app, "read_button_state", side_effect=list(zustaende)), \
             mock.patch.object(self.app, "get_events", return_value=[]):
            for _ in zustaende:
                self.app.check_test_button()

    def test_erster_zustand_loest_nichts_aus_danach_genau_eine_nachricht(self):
        self.druecke("2026-11-09T10:00:00", "2026-11-09T10:00:00")
        self.assertEqual(self.versand, [])
        self.druecke("2026-11-09T11:00:00", "2026-11-09T11:00:00")
        self.assertEqual(len(self.versand), 1)
        self.assertEqual(self.empfaenger(), {TESTGRUPPE})

    def test_fehlender_helfer_wird_ignoriert(self):
        self.druecke(None, None)
        self.assertEqual(self.versand, [])

    def test_button_nie_an_produktivgruppe(self):
        self.druecke("a", "b", "c")
        self.assertNotIn(GRUPPE, self.empfaenger())
        self.assertEqual(len(self.versand), 2)


class ErsterLaufTest(Basis):
    def test_nur_buttonzustand_gespeichert_kein_massenversand(self):
        self.app.save_state({"test_button_last": "x"})
        termine = [event(i, f"Test {i}", 3) for i in range(10)]
        with mock.patch.object(self.app, "get_events", return_value=termine):
            self.app.run_once()
        self.assertEqual(self.versand, [])
        self.assertEqual(len(json.loads(self.app.STATE_FILE.read_text())["sent_event_keys"]), 10)


if __name__ == "__main__":
    unittest.main()
