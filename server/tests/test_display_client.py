"""v1.2.1: other read-only clients of /api/v1/display (the Pocket Console).

A request with ?client=<name> gets the same schedule but must not count as the
shelf, or it would hide a frozen shelf on the Health page ("Schedule updated
N minutes ago"). Fictional setup only; no events needed.
"""

from __future__ import annotations

import os
import tempfile
import unittest

os.environ["CAL_NO_AUTOAPP"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import db, health  # noqa: E402
from app.main import create_app  # noqa: E402


class ClientParamTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "calendar.db")
        self.client = TestClient(create_app(self.path))

    def tearDown(self):
        self.tmp.cleanup()

    def seen(self):
        c = db.connect(self.path)
        try:
            return health.state(c)["display_seen"]
        finally:
            c.close()

    def test_other_client_does_not_count_as_the_shelf(self):
        r = self.client.get("/api/v1/display?client=pocket-console")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["ok"])
        self.assertIsNone(self.seen())

    def test_shelf_still_counts(self):
        self.client.get("/api/v1/display")
        self.assertIsNotNone(self.seen())

    def test_same_answer_with_or_without_client(self):
        a = self.client.get("/api/v1/display?now=2027-03-15T13:45").json()
        b = self.client.get("/api/v1/display?now=2027-03-15T13:45&client=pocket-console").json()
        self.assertEqual(a["days"], b["days"])
        self.assertEqual(a["reminders"], b["reminders"])

    def test_days_endpoint_ignores_client(self):
        r = self.client.get("/api/v1/display/days?from=2027-03-16&days=7&now=2027-03-15T13:45&client=pocket-console")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(self.seen())


if __name__ == "__main__":
    unittest.main()
