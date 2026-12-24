"""v1.5 tests (CAL-013): a household reminder counted from when it was done.

Plain Python (unittest). All data is fictional; the store tests use fixed
moments, and the page tests are relative to the real clock.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

os.environ["CAL_NO_AUTOAPP"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import db, store, timeutil  # noqa: E402
from app.main import create_app  # noqa: E402

TEXT = "Change the water filter"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "calendar.db")

    def tearDown(self):
        self.tmp.cleanup()


class StoreTests(Base):
    def setUp(self):
        super().setUp()
        db.migrate(self.db_path)
        self.conn = db.connect(self.db_path)

    def tearDown(self):
        self.conn.close()
        super().tearDown()

    def data(self, **kw):
        base = dict(text=TEXT, start_date="2026-11-18", repeat="after_done", after_days="80")
        base.update(kw)
        return store.ReminderInput(**base)

    def add(self, **kw):
        return store.save_reminder(self.conn, self.data(**kw))

    def status(self, when):
        return store.list_reminders(self.conn, datetime.fromisoformat(when))[0]

    def showing(self, when):
        return self.status(when)["showing"]

    def done(self, rid, when):
        return store.mark_reminder_done(self.conn, rid, datetime.fromisoformat(when))

    def test_first_date_then_counts_from_done(self):
        rid = self.add()
        self.assertFalse(self.showing("2026-11-18T05:59"))
        self.assertTrue(self.showing("2026-11-18T06:00"))
        self.assertTrue(self.done(rid, "2026-11-18T09:00"))
        self.assertFalse(self.showing("2027-02-05T23:59"))
        self.assertFalse(self.showing("2027-02-06T05:59"))
        self.assertTrue(self.showing("2027-02-06T06:00"))

    def test_done_late_moves_the_next_one(self):
        rid = self.add()
        self.done(rid, "2026-11-18T09:00")
        s = self.status("2027-02-20T12:00")
        self.assertEqual((s["showing"], s["due_occ"]), (True, "2027-02-06"), "still waiting, from its own day")
        self.done(rid, "2027-02-20T12:00")
        s = self.status("2027-02-20T12:01")
        self.assertFalse(s["showing"])
        self.assertEqual(s["next_at"], datetime(2027, 5, 11, 6, 0))

    def test_never_expires_and_never_stacks(self):
        self.add(after_days="10")
        shown = store.reminders_showing(self.conn, datetime(2027, 11, 18, 12, 0))
        self.assertEqual([r["due_occ"] for r in shown], ["2026-11-18"])

    def test_always_stays_until_done(self):
        rid = self.add(carry_over=False)
        self.assertEqual(store.get_reminder(self.conn, rid)["carry_over"], 1)

    def test_undo_brings_it_back_with_the_earlier_date(self):
        rid = self.add()
        self.done(rid, "2026-11-18T09:00")
        self.done(rid, "2027-02-08T08:10")
        self.assertTrue(store.undo_reminder_done(self.conn, rid))
        s = self.status("2027-02-08T08:11")
        self.assertEqual((s["showing"], s["due_occ"]), (True, "2027-02-06"))
        self.assertEqual(s["last_done_at"], "2026-11-18T09:00")

    def test_not_due_cannot_be_ticked(self):
        rid = self.add()
        self.done(rid, "2026-11-18T09:00")
        self.assertFalse(self.done(rid, "2026-12-01T09:00"))

    def test_clock_change_keeps_the_hour(self):
        rid = self.add(start_date="2027-03-01", appear_time="07:30", after_days="14")
        self.done(rid, "2027-03-01T08:00")
        self.assertEqual(self.status("2027-03-02T08:00")["next_at"], datetime(2027, 3, 15, 7, 30))

    def test_later_first_date_sets_the_next_one(self):
        rid = self.add()
        self.done(rid, "2026-11-18T09:00")
        store.save_reminder(self.conn, self.data(start_date="2027-03-01"), rid)
        self.assertFalse(self.showing("2027-02-28T12:00"))
        self.assertTrue(self.showing("2027-03-01T06:00"))

    def test_paused_is_hidden(self):
        self.add(active=False)
        self.assertFalse(self.showing("2026-12-01T12:00"))

    def test_day_count_checked(self):
        for bad in ("", "0", "-3", "731", "ten", "1.5"):
            with self.assertRaises(store.ValidationError) as cm:
                self.add(after_days=bad)
            self.assertIn("repeat", cm.exception.errors, bad)

    def test_form_round_trip_and_back_to_a_calendar_pattern(self):
        rid = self.add()
        form = store.reminder_to_input(store.get_reminder(self.conn, rid))
        self.assertEqual((form.repeat, form.after_days), ("after_done", "80"))
        store.save_reminder(self.conn, self.data(repeat="monthly_date", carry_over=True), rid)
        self.assertIsNone(store.get_reminder(self.conn, rid)["after_done_days"])
        self.assertTrue(self.status("2026-11-18T06:00")["description"].startswith("Every month"))


class MigrationTests(Base):
    def test_existing_reminders_keep_their_pattern(self):
        folder = Path(db.__file__).parent / "migrations"
        conn = sqlite3.connect(self.db_path)
        conn.execute("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied TEXT NOT NULL)")
        for f in sorted(folder.glob("*.sql")):
            v = int(f.name[:4])
            if v < 9:
                conn.executescript(f.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations VALUES (?, 'x')", (v,))
        conn.execute("INSERT INTO household_reminders (text, rrule, start_date, carry_over, created, updated)"
                     " VALUES ('Garbage cans', 'FREQ=WEEKLY;BYDAY=MO', '2026-11-02', 0, 'x', 'x')")
        conn.commit()
        conn.close()
        db.migrate(self.db_path)
        conn = db.connect(self.db_path)
        try:
            r = store.list_reminders(conn, datetime(2026, 11, 9, 9, 0))[0]
        finally:
            conn.close()
        self.assertIsNone(r["after_done_days"])
        self.assertEqual((r["showing"], r["description"]), (True, "Every week on Monday"))
        self.assertTrue(list(Path(self.tmp.name).glob("*.bak")), "backed up first")


class PageTests(Base):
    def test_editor_and_shelf(self):
        c = TestClient(create_app(self.db_path))
        now = timeutil.now_local()
        today = now.date()
        self.assertIn('value="after_done"', c.get("/reminders/new").text)
        self.assertNotIn('value="after_done"', c.get("/events/new").text, "household reminders only")
        form = {"text": TEXT, "start_date": today.isoformat(), "appear_time": "00:00",
                "repeat": "after_done", "after_days": "80"}
        self.assertEqual(c.post("/reminders/new", data=dict(form, after_days="0")).status_code, 400)
        r = c.post("/reminders/new", data=form, follow_redirects=True)
        self.assertIn("80 days after it&#39;s done", r.text)
        self.assertIn("stays until done", r.text)
        page = c.get("/reminders/1/edit").text
        self.assertIn('value="after_done" selected', page)
        self.assertIn('value="80"', page)
        shelf = c.get("/api/v1/display").json()["reminders"]
        self.assertEqual([(x["text"], x["carry_over"]) for x in shelf], [(TEXT, True)])
        self.assertTrue(c.post("/api/v1/reminders/1/done").json()["ok"])
        self.assertEqual(c.get("/api/v1/display").json()["reminders"], [])
        later = (today + timedelta(days=81)).isoformat() + "T12:00"
        self.assertEqual(len(c.get("/api/v1/display", params={"now": later}).json()["reminders"]), 1)
        self.assertTrue(c.post("/api/v1/reminders/1/undo").json()["ok"])
        self.assertEqual(len(c.get("/api/v1/display").json()["reminders"]), 1)


if __name__ == "__main__":
    unittest.main()
