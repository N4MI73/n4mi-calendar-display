"""v1.2 weather tests (D73-D78): the server side of the weather line and panel.

Plain Python (unittest). All data is fictional, and nothing touches the
network: Weather Sentinel and the NWS are replaced by a fake fetcher, and the
clock is fixed so no test depends on today's date.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

os.environ["CAL_NO_AUTOAPP"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import weather  # noqa: E402
from app.main import create_app  # noqa: E402

# 2:00 PM Eastern on a fictional winter day (EST, UTC-5).
NOW = datetime(2026, 1, 14, 19, 0, tzinfo=timezone.utc)
SENTINEL = "http://sentinel.test:8085"
SETTINGS = {"CAL_WEATHER_SENTINEL_URL": SENTINEL, "CAL_WEATHER_LATLON": "33.4567,-82.1987",
            "CAL_NWS_CONTACT": "someone@example.com"}
FC_URL = "https://api.weather.gov/gridpoints/XXX/1,1/forecast"
HR_URL = "https://api.weather.gov/gridpoints/XXX/1,1/forecast/hourly"


def iso(dt):
    return dt.isoformat()


def conditions(temp=61.0, feels=57.0, rain="none", available=True, age=40, alerts=None,
               nws_ok=True, simulation=False):
    return {
        "tempest": {"temperature_f": temp, "feels_like_f": feels, "rain_rate_level": rain,
                    "available": available, "observation_age_sec": age},
        "lightning": {"active": False},
        "nws": {"available": nws_ok, "last_polled_at": iso(NOW - timedelta(minutes=1)), "alerts": alerts or []},
        "simulation": simulation,
    }


def alert(level, event, ends_in_hours=2, what="Fictional hazard text.", instruction="Fictional advice."):
    return {"id": event, "level": level, "event": event, "ends": iso(NOW + timedelta(hours=ends_in_hours)),
            "expires": iso(NOW + timedelta(hours=1)), "what": what, "instruction": instruction,
            "headline": event + " issued", "acknowledged": False, "last_transition": "new"}


def forecast(start=NOW - timedelta(hours=2), day=True, name="This Afternoon", temp=64):
    return {"properties": {
        "updateTime": iso(NOW - timedelta(minutes=62)),
        "periods": [
            {"name": name, "startTime": iso(start), "endTime": iso(start + timedelta(hours=6)),
             "isDaytime": day, "temperature": temp, "windSpeed": "10 mph", "windDirection": "SW",
             "shortForecast": "Partly Sunny",
             "detailedForecast": "Partly sunny, with a high near 64. Southwest wind around 10 mph."},
            {"name": "Tonight", "startTime": iso(start + timedelta(hours=6)), "endTime": iso(start + timedelta(hours=18)),
             "isDaytime": False, "temperature": 41, "windSpeed": "5 mph", "windDirection": "W",
             "shortForecast": "Clear", "detailedForecast": "Clear, with a low around 41."},
        ]}}


def hourly(pops=(10, 20, 40, 30, 0, 0, 90), word="Partly Cloudy", day=True):
    periods = []
    for i, pop in enumerate(pops):
        st = NOW.replace(minute=0) + timedelta(hours=i)
        periods.append({"startTime": iso(st), "endTime": iso(st + timedelta(hours=1)), "isDaytime": day,
                        "shortForecast": word, "probabilityOfPrecipitation": {"unitCode": "wmoUnit:percent", "value": pop}})
    return {"properties": {"periods": periods}}


class FakeNet:
    """Answers by URL; a value that is an Exception is raised instead."""

    def __init__(self, **answers):
        self.answers = {
            SENTINEL + "/api/conditions": conditions(),
            "https://api.weather.gov/points/33.46,-82.20": {"properties": {"forecast": FC_URL, "forecastHourly": HR_URL}},
            FC_URL: forecast(),
            HR_URL: hourly(),
        }
        self.answers.update(answers)
        self.calls = []

    def set(self, url, value):
        self.answers[url] = value

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        value = self.answers[url]
        if isinstance(value, Exception):
            raise value
        return value


class Clock:
    def __init__(self, at=NOW):
        self.at = at

    def __call__(self):
        return self.at


def make(env=None, net=None, at=NOW):
    net = net or FakeNet()
    clock = Clock(at)
    w = weather.Weather(weather.settings_from_env(SETTINGS if env is None else env), fetch_json=net, clock=clock)
    return w, net, clock


class SettingsTests(unittest.TestCase):
    def test_parses_and_rounds_location(self):
        cfg = weather.settings_from_env(SETTINGS)
        self.assertEqual((cfg["lat"], cfg["lon"]), (33.46, -82.2))
        self.assertTrue(cfg["enabled"])
        self.assertTrue(cfg["forecast_possible"])

    def test_bad_values_are_ignored(self):
        cfg = weather.settings_from_env({"CAL_WEATHER_SENTINEL_URL": "nas:8085", "CAL_WEATHER_LATLON": "north",
                                         "CAL_NWS_CONTACT": ""})
        self.assertFalse(cfg["enabled"])
        self.assertEqual(weather.Weather(cfg).snapshot(), {"enabled": False})

    def test_forecast_needs_contact(self):
        cfg = weather.settings_from_env({"CAL_WEATHER_LATLON": "33.4,-82.2"})
        self.assertTrue(cfg["enabled"])
        self.assertFalse(cfg["forecast_possible"])


class NormalTests(unittest.TestCase):
    def setUp(self):
        self.w, self.net, self.clock = make()

    def test_not_ready_before_first_attempt(self):
        self.assertFalse(self.w.snapshot()["ready"])

    def test_normal_line_and_panel(self):
        self.w.refresh_due()
        s = self.w.snapshot()
        self.assertTrue(s["ready"])
        now = s["now"]
        self.assertTrue(now["current"])
        self.assertEqual(now["temp_f"], 61)
        self.assertEqual(now["feels_f"], 57)                 # 4° apart: shown
        self.assertEqual(now["word"], "Partly cloudy")       # NWS word, sentence case
        self.assertEqual(now["icon"], "partly")
        self.assertEqual(now["measured_label"], "1:59 PM")
        self.assertEqual(s["alerts"]["status"], "ok")
        self.assertIsNone(s["alerts"]["dot"])
        f = s["forecast"]
        self.assertTrue(f["available"])
        self.assertEqual((f["period"], f["temp_label"], f["temp_f"]), ("This Afternoon", "High", 64))
        self.assertEqual(f["rain"], {"pct": 40, "at": "4 PM"})   # the 90% is beyond 6 hours
        self.assertEqual(f["wind"], "SW 10 mph")
        self.assertEqual(f["updated_label"], "12:58 PM")

    def test_nws_gets_contact_in_user_agent(self):
        self.w.refresh_due()
        nws = [h for u, h in self.net.calls if u.startswith("https://api.weather.gov")]
        self.assertTrue(nws)
        self.assertTrue(all("someone@example.com" in h["User-Agent"] for h in nws))

    def test_feels_like_hidden_within_3_degrees(self):
        self.net.set(SENTINEL + "/api/conditions", conditions(temp=61.0, feels=59.0))
        self.w.refresh_due()
        self.assertIsNone(self.w.snapshot()["now"]["feels_f"])

    def test_measured_rain_overrides_nws_word(self):
        self.net.set(SENTINEL + "/api/conditions", conditions(rain="very_heavy"))
        self.w.refresh_due()
        now = self.w.snapshot()["now"]
        self.assertEqual((now["word"], now["icon"], now["raining"]), ("Raining (heavy)", "rain", True))

    def test_night_icon_and_low(self):
        self.net.set(HR_URL, hourly(word="Clear", day=False))
        self.net.set(FC_URL, forecast(day=False, name="Tonight", temp=41))
        self.w.refresh_due()
        s = self.w.snapshot()
        self.assertEqual(s["now"]["icon"], "moon")
        self.assertEqual((s["forecast"]["period"], s["forecast"]["temp_label"]), ("Tonight", "Low"))

    def test_rain_rounded_to_nearest_10(self):
        self.net.set(HR_URL, hourly(pops=(5, 17, 12, 0, 0, 0)))
        self.w.refresh_due()
        self.assertEqual(self.w.snapshot()["forecast"]["rain"], {"pct": 20, "at": "3 PM"})

    def test_tiny_rain_chance_rounds_to_zero(self):
        self.net.set(HR_URL, hourly(pops=(4, 3, 0, 0, 0, 0)))
        self.w.refresh_due()
        self.assertEqual(self.w.snapshot()["forecast"]["rain"], {"pct": 0, "at": None})

    def test_gusts_from_text(self):
        fc = forecast()
        fc["properties"]["periods"][0]["detailedForecast"] = "Storms. West wind 10 to 15 mph, with gusts as high as 35 mph."
        self.net.set(FC_URL, fc)
        self.w.refresh_due()
        self.assertEqual(self.w.snapshot()["forecast"]["gusts"], "35 mph")


class StaleTests(unittest.TestCase):
    def test_old_reading_is_not_current(self):
        w, net, clock = make()
        net.set(SENTINEL + "/api/conditions", conditions(age=16 * 60))
        w.refresh_due()
        self.assertFalse(w.snapshot()["now"]["current"])

    def test_sentinel_says_unavailable(self):
        w, net, clock = make()
        net.set(SENTINEL + "/api/conditions", conditions(available=False, age=4 * 60))
        w.refresh_due()
        self.assertFalse(w.snapshot()["now"]["current"])

    def test_reading_ages_out_when_sentinel_stops_answering(self):
        w, net, clock = make()
        w.refresh_due()
        net.set(SENTINEL + "/api/conditions", weather.FetchError("timed out"))
        clock.at = NOW + timedelta(minutes=16)
        w.refresh_due()
        s = w.snapshot()
        self.assertTrue(s["now"]["available"])          # last reading kept, with its time, for the panel
        self.assertFalse(s["now"]["current"])
        self.assertEqual(s["now"]["measured_label"], "1:59 PM")
        self.assertEqual(s["alerts"]["status"], "unknown")
        self.assertEqual(s["alerts"]["reason"], "sentinel_unreachable")

    def test_forecast_hidden_after_6_hours(self):
        w, net, clock = make()
        w.refresh_due()
        net.set(FC_URL, weather.FetchError("HTTP 500"))
        clock.at = NOW + timedelta(hours=6, minutes=1)
        net.set(SENTINEL + "/api/conditions", conditions())
        w.refresh_due()
        f = w.snapshot()["forecast"]
        self.assertFalse(f["available"])
        self.assertEqual(f["last_updated"], "2026-01-14T14:00")
        self.assertEqual(w.snapshot()["now"]["word"], "")     # no stale sky word either

    def test_forecast_retries_sooner_after_failure(self):
        w, net, clock = make()
        net.set(FC_URL, weather.FetchError("HTTP 503"))
        w.refresh_due()
        clock.at = NOW + timedelta(minutes=5)
        self.assertTrue(w._due(clock())[1])
        net.set(FC_URL, forecast())
        w.refresh_due()
        clock.at = NOW + timedelta(minutes=10)
        self.assertFalse(w._due(clock())[1])                  # back to every 30 minutes

    def test_grid_looked_up_again_after_404(self):
        w, net, clock = make()
        w.refresh_due()
        net.set(FC_URL, weather.FetchError("HTTP 404"))
        clock.at = NOW + timedelta(minutes=31)
        w.refresh_due()
        self.assertIsNone(w.points)


class AlertTests(unittest.TestCase):
    def snap(self, **kw):
        w, net, clock = make()
        net.set(SENTINEL + "/api/conditions", conditions(**kw))
        w.refresh_due()
        return w.snapshot()["alerts"]

    def test_warning_is_red_with_word(self):
        a = self.snap(alerts=[alert("advisory", "Wind Advisory"), alert("warning", "Severe Thunderstorm Warning", 0.75),
                              alert("informational", "Special Weather Statement")])
        self.assertEqual((a["status"], a["dot"], a["word"]), ("ok", "red", "Warning"))
        self.assertEqual([i["event"] for i in a["items"]], ["Severe Thunderstorm Warning", "Wind Advisory"])
        self.assertEqual(a["items"][0]["until_label"], "2:45 PM")

    def test_critical_counts_as_warning(self):
        a = self.snap(alerts=[alert("critical", "Tornado Warning")])
        self.assertEqual((a["dot"], a["word"]), ("red", "Warning"))

    def test_watch_and_advisory_are_amber(self):
        self.assertEqual(self.snap(alerts=[alert("watch", "Flood Watch")])["word"], "Watch")
        a = self.snap(alerts=[alert("advisory", "Frost Advisory", 20)])
        self.assertEqual((a["dot"], a["word"]), ("amber", "Advisory"))
        self.assertEqual(a["items"][0]["until_label"], "Tomorrow 10 AM")

    def test_informational_only_has_no_dot(self):
        a = self.snap(alerts=[alert("informational", "Special Weather Statement")])
        self.assertEqual((a["status"], a["dot"], a["items"]), ("ok", None, []))

    def test_simulation_is_never_shown(self):
        a = self.snap(simulation=True, alerts=[alert("warning", "Tornado Warning")])
        self.assertEqual((a["status"], a["reason"], a["items"], a["dot"]), ("unknown", "simulation", [], None))

    def test_failing_nws_check_is_unknown_not_none(self):
        a = self.snap(nws_ok=False)
        self.assertEqual((a["status"], a["reason"]), ("unknown", "nws_check_failing"))

    def test_without_sentinel_alerts_are_unknown(self):
        w, net, clock = make({"CAL_WEATHER_LATLON": "33.4567,-82.1987", "CAL_NWS_CONTACT": "someone@example.com"})
        w.refresh_due()
        s = w.snapshot()
        self.assertEqual((s["alerts"]["status"], s["alerts"]["reason"]), ("unknown", "not_configured"))
        self.assertFalse(s["now"]["available"])
        self.assertTrue(s["forecast"]["available"])


class PrivacyTests(unittest.TestCase):
    def test_diagnostics_never_show_values(self):
        w, net, clock = make()
        net.set(SENTINEL + "/api/conditions", weather.FetchError("timed out"))
        w.refresh_due()
        text = repr(w.diagnostics()) + repr(w.snapshot())
        for secret in ("sentinel.test", "33.4", "-82.1", "someone@example.com"):
            self.assertNotIn(secret, text)
        self.assertEqual(w.diagnostics()["sentinel_error"], "timed out")

    def test_unexpected_error_hides_detail(self):
        w, net, clock = make()
        net.set(SENTINEL + "/api/conditions", ValueError("http://sentinel.test:8085 broke"))
        w.refresh_due()
        self.assertEqual(w.diagnostics()["sentinel_error"], "failed (ValueError)")


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(os.path.join(self.tmp.name, "calendar.db"))
        self.client = TestClient(self.app)

    def tearDown(self):
        self.tmp.cleanup()

    def test_display_carries_weather_off_by_default(self):
        r = self.client.get("/api/v1/display")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["weather"], {"enabled": False})

    def test_display_carries_weather_when_configured(self):
        w, net, clock = make()
        w.refresh_due()
        self.app.state.weather = w
        body = self.client.get("/api/v1/display").json()
        self.assertEqual(body["weather"]["now"]["temp_f"], 61)
        self.assertIn("days", body)                           # the rest of the payload is unchanged

    def test_weather_endpoint(self):
        w, net, clock = make()
        w.refresh_due()
        self.app.state.weather = w
        body = self.client.get("/api/v1/weather").json()
        self.assertTrue(body["ok"])
        self.assertTrue(body["diagnostics"]["sentinel_configured"])
        self.assertEqual(self.client.get("/api/v2/weather").status_code, 404)


class DisplayPageTests(unittest.TestCase):
    """The shelf page's weather pieces (v1.2.0). The look was checked in a browser against the mockup."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(os.path.join(self.tmp.name, "calendar.db")))

    def tearDown(self):
        self.tmp.cleanup()

    def test_line_is_in_the_today_panel(self):
        html = self.client.get("/display").text
        self.assertIn('id="wx-line"', html)
        self.assertLess(html.index('id="today"'), html.index('id="wx-line"'))
        self.assertLess(html.index('id="wx-line"'), html.index('class="panel coming"'))

    def test_page_applies_the_age_rules(self):
        js = self.client.get("/static/display.js").text
        for piece in ("function drawWeather(", "function drawWeatherPanel(", "WX_ALERTS_FRESH_MS = 5 * 60 * 1000",
                      '"current_minutes", 15', '"forecast_max_hours", 6', "Can't check alerts",
                      "Couldn't check for weather alerts", "The bedside weather alarm and your phone still give warnings.",
                      "No weather alerts right now", "Weather not current", 'mode: "weather"'):
            self.assertIn(piece, js)
        # Weather is drawn before Today, so Today measures the space that is left.
        self.assertLess(js.index("drawWeather(n);"), js.index("drawToday(n, today, list, current, b);"))

    def test_alert_colours_come_with_words(self):
        css = self.client.get("/static/display.css").text
        self.assertIn(".wx-pill.red", css)
        self.assertIn(".wx-pill.amber", css)
        js = self.client.get("/static/display.js").text
        self.assertIn("wxAlertPill(w.alerts.dot, w.alerts.word)", js)


if __name__ == "__main__":
    unittest.main()
