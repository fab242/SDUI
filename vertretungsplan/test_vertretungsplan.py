import importlib.util
import os
from pathlib import Path
import unittest

os.environ.setdefault("SCHOOL_USER", "test")
os.environ.setdefault("SCHOOL_PASS", "test")

MODULE_PATH = Path(__file__).with_name("vertretungsplan.py")
SPEC = importlib.util.spec_from_file_location("vertretungsplan", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class ClassifyPlanUpdateTest(unittest.TestCase):
    def state(self, entries, plan_datum):
        return {
            "fingerprint": MODULE.fingerprint(entries),
            "entries": entries,
            "plan_datum": plan_datum,
        }

    def evaluate(self, entries, plan_datum, state, **kwargs):
        return MODULE.classify_plan_update(entries, plan_datum, state, **kwargs)

    def test_same_plan_and_same_entries_do_not_notify(self):
        entries = ["1.-2. Stunde · Sport fällt aus"]
        _, changed, first_for_plan, notify = self.evaluate(
            entries, "Montag, 2. November 2026", self.state(entries, "Montag, 2. November 2026")
        )
        self.assertFalse(changed)
        self.assertFalse(first_for_plan)
        self.assertFalse(notify)

    def test_new_plan_date_without_entries_does_not_notify(self):
        previous = self.state(["1.-2. Stunde · Sport fällt aus"], "Montag, 2. November 2026")
        _, changed, first_for_plan, notify = self.evaluate(
            [], "Dienstag, 3. November 2026", previous
        )
        self.assertFalse(changed)
        self.assertTrue(first_for_plan)
        self.assertFalse(notify)

    def test_new_plan_date_with_entries_notifies_once(self):
        entries = ["3. Stunde · Mathematik Vertretung"]
        previous = self.state([], "Montag, 2. November 2026")
        fp, changed, first_for_plan, notify = self.evaluate(
            entries, "Dienstag, 3. November 2026", previous
        )
        self.assertFalse(changed)
        self.assertTrue(first_for_plan)
        self.assertTrue(notify)

        new_state = {"fingerprint": fp, "entries": entries, "plan_datum": "Dienstag, 3. November 2026"}
        _, changed, first_for_plan, notify = self.evaluate(
            entries, "Dienstag, 3. November 2026", new_state
        )
        self.assertFalse(changed)
        self.assertFalse(first_for_plan)
        self.assertFalse(notify)

    def test_change_within_same_plan_date_notifies(self):
        previous = self.state([], "Dienstag, 3. November 2026")
        _, changed, first_for_plan, notify = self.evaluate(
            ["3. Stunde · Mathematik Vertretung"],
            "Dienstag, 3. November 2026",
            previous,
        )
        self.assertTrue(changed)
        self.assertFalse(first_for_plan)
        self.assertTrue(notify)

    def test_removal_within_same_plan_date_respects_notify_on_empty(self):
        previous = self.state(
            ["3. Stunde · Mathematik Vertretung"], "Dienstag, 3. November 2026"
        )
        _, changed, _, notify = self.evaluate(
            [], "Dienstag, 3. November 2026", previous, notify_on_empty=True
        )
        self.assertTrue(changed)
        self.assertTrue(notify)

        _, changed, _, notify = self.evaluate(
            [], "Dienstag, 3. November 2026", previous, notify_on_empty=False
        )
        self.assertTrue(changed)
        self.assertFalse(notify)

    def test_notify_always_still_overrides_change_detection(self):
        entries = []
        state = self.state(entries, "Dienstag, 3. November 2026")
        _, changed, first_for_plan, notify = self.evaluate(
            entries,
            "Dienstag, 3. November 2026",
            state,
            notify_always=True,
        )
        self.assertFalse(changed)
        self.assertFalse(first_for_plan)
        self.assertTrue(notify)


if __name__ == "__main__":
    unittest.main()
