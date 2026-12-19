"""v1.3 quiet-day weather tests (CAL-018): sunrise and sunset, and where they appear.

Plain Python (unittest). All data is fictional and nothing touches the network.
The place used is Atlanta (a public city, never the household's location), and
the reference times come from published tables, checked 2026-12-19:
solarwatch.app for 2026-12-11 and alpenglowapp.com for 2026-11-01.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

os.environ["CAL_NO_AUTOAPP"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import db, display, store, sun, timeutil, weather  # noqa: E402
from app.main import create_app  # noqa: E402

APP_DIR = Path(__file__).resolve().parent.parent / "app"
ATLANTA = (33.75, -84.39)


def at(text: str) -> datetime:
    return datetime.strptime(text, timeutil.DT_FMT)


class SunTimesTests(unittest.TestCase):
    def assertNear(self, got: str, want: str, minutes: int = 1):
        diff = abs((at(got) - at(want)).total_seconds()) / 60
        self.assertLessEqual(diff, minutes, f"{got} vs {want}")

    def test_matches_published_tables(self):
        t = sun.times(date(2026, 12, 11), *ATLANTA)
        self.assertNear(t["sunrise"], "2026-12-11T07:32")
        self.assertNear(t["sunset"], "2026-12-11T17:29")
        t = sun.times(date(2026, 11, 1), *ATLANTA)      # the day the clocks go back
        self.assertNear(t["sunrise"], "2026-11-01T06:57")
        self.assertNear(t["sunset"], "2026-11-01T17:45")

    def test_labels_and_shape(self):
        t = sun.times(date(2026, 12, 11), *ATLANTA)
        self.assertEqual(set(t), {"sunrise", "sunrise_label", "sunset", "sunset_label"})
        self.assertEqual(t["sunrise_label"], timeutil.fmt_time(at(t["sunrise"])))
        self.assertEqual(t["sunset_label"], timeutil.fmt_time(at(t["sunset"])))
        self.assertTrue(t["sunrise"].startswith("2026-12-11T") and t["sunset"].startswith("2026-12-11T"))

    def test_clocks_going_back_moves_times_an_hour_earlier(self):
        before, after = sun.times(date(2026, 10, 31), *ATLANTA), sun.times(date(2026, 11, 1), *ATLANTA)
        jump = (at(before["sunrise"]).time().hour * 60 + at(before["sunrise"]).time().minute) - \
               (at(after["sunrise"]).time().hour * 60 + at(after["sunrise"]).time().minute)
        self.assertTrue(58 <= jump <= 60, jump)        # an hour, less the day's own change

    def test_clocks_going_forward_moves_times_an_hour_later(self):
        before, after = sun.times(date(2027, 3, 13), *ATLANTA), sun.times(date(2027, 3, 14), *ATLANTA)
        b, a = at(before["sunset"]), at(after["sunset"])
        jump = (a.hour * 60 + a.minute) - (b.hour * 60 + b.minute)
        self.assertTrue(60 <= jump <= 62, jump)

    def test_solstices(self):
        def length(d):
            t = sun.times(d, *ATLANTA)
            return (at(t["sunset"]) - at(t["sunrise"])).total_seconds() / 3600
        winter, summer = length(date(2026, 12, 21)), length(date(2027, 6, 21))
        self.assertTrue(9.8 < winter < 10.1, winter)
        self.assertTrue(14.3 < summer < 14.6, summer)
        # The solstice is the shortest day for a week either side.
        for k in (-7, -3, 3, 7):
            self.assertGreaterEqual(length(date(2026, 12, 21) + timedelta(days=k)), winter - 1 / 60)

    def test_every_day_for_two_years(self):
        d = date(2026, 1, 1)
        while d < date(2028, 1, 1):
            t = sun.times(d, *ATLANTA)
            self.assertIsNotNone(t, d)
            self.assertLess(at(t["sunrise"]), at(t["sunset"]))
            self.assertTrue(t["sunrise"].startswith(d.isoformat()) and t["sunset"].startswith(d.isoformat()))
            d += timedelta(days=1)

    def test_no_sunset_gives_none(self):
        self.assertIsNone(sun.times(date(2027, 6, 21), 80.0, 15.0))   # midnight sun: never at a household


class PayloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = os.path.join(self.tmp.name, "calendar.db")
        db.migrate(path)
        self.conn = db.connect(path)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_each_day_carries_its_times(self):
        data = display.build(self.conn, at("2026-12-11T09:00"), location=ATLANTA)
        self.assertTrue(len(data["days"]) > 14)
        for day in data["days"]:
            self.assertEqual(day["sun"], sun.times(date.fromisoformat(day["date"]), *ATLANTA))

    def test_no_location_no_times(self):
        data = display.build(self.conn, at("2026-12-11T09:00"))
        self.assertTrue(all(day["sun"] is None for day in data["days"]))

    def test_coming_up_panel_days_carry_times(self):
        data = display.days_range(self.conn, at("2026-12-11T09:00"), date(2026, 12, 12), 30, location=ATLANTA)
        self.assertEqual(data["days"][0]["sun"], sun.times(date(2026, 12, 12), *ATLANTA))
        self.assertIsNone(display.days_range(self.conn, at("2026-12-11T09:00"), date(2026, 12, 12), 3)["days"][0]["sun"])

    def test_quiet_day_payload_still_has_times(self):
        data = display.build(self.conn, at("2026-12-11T09:00"), location=ATLANTA)
        self.assertEqual(data["days"][0]["events"], [])
        self.assertIsNotNone(data["days"][0]["sun"])


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(os.path.join(self.tmp.name, "calendar.db"))
        self.client = TestClient(self.app)

    def tearDown(self):
        self.tmp.cleanup()

    def test_without_the_location_days_have_no_times(self):
        days = self.client.get("/api/v1/display?now=2026-12-11T09:00").json()["days"]
        self.assertTrue(all(d["sun"] is None for d in days))

    def test_home_location_from_the_weather_settings(self):
        cfg = weather.settings_from_env({"CAL_WEATHER_LATLON": "33.7512,-84.3888"})
        self.app.state.weather = weather.Weather(cfg, fetch_json=lambda url, headers: {})
        body = self.client.get("/api/v1/display?now=2026-12-11T09:00").json()
        self.assertEqual(body["days"][0]["sun"], sun.times(date(2026, 12, 11), 33.75, -84.39))
        days = self.client.get("/api/v1/display/days?from=2026-12-12&days=5&now=2026-12-11T09:00").json()["days"]
        self.assertEqual(len(days), 5)
        self.assertTrue(all(d["sun"] for d in days))

    def test_version_has_sun_times(self):
        version = tuple(int(x) for x in self.client.get("/api/status").json()["version"].split("."))
        self.assertGreaterEqual(version, (1, 3, 0))


class PageTests(unittest.TestCase):
    """The shelf page's pieces (v1.3.0). The look was checked in a browser against the mockup."""

    def setUp(self):
        self.js = (APP_DIR / "static" / "display.js").read_text(encoding="utf-8")
        self.css = (APP_DIR / "static" / "display.css").read_text(encoding="utf-8")

    def test_card_replaces_the_line_on_a_quiet_day(self):
        self.assertIn("drawWeather(n, !today.events.length);", self.js)
        self.assertIn("if (!w || quiet) { line.hidden = true; return; }", self.js)
        self.assertIn("var card = wxCard(n);", self.js)

    def test_card_follows_the_age_and_alert_rules(self):
        body = self.js[self.js.index("function wxCard("):self.js.index("// \"This Afternoon\"")]
        for piece in ("wxAlertsKnown(w, n)", "wxReadingCurrent(w, n)", "wxForecastShown(w, n)", "wxUnknown()",
                      "Weather not current", "a.event + (a.until_label ? \" until \" + a.until_label : \"\")",
                      "Low tonight", 'mode: "weather"'):
            self.assertIn(piece, body)

    def test_sun_wording(self):
        for piece in ('label: "Sunrise"', 'label: "Sunset"', 'label: "Sunrise tomorrow"', "function wxpSun("):
            self.assertIn(piece, self.js)
        self.assertEqual(self.js.count(".innerHTML"), 1)   # still only the fixed message text

    def test_styles(self):
        for sel in (".wxc ", ".wxc-now", ".wxc-tiles", ".wxc-sun", ".wxp-sun", ".sun svg"):
            self.assertIn(sel, self.css)


if __name__ == "__main__":
    unittest.main()
