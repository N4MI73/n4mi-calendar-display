"""v1.4 weather symbol tests (CAL-017): Rain, Cold, Hot and Windy.

Plain Python (unittest). All data is fictional and nothing touches the network;
the helpers come from the v1.2 weather tests. The thresholds are Dan's
(2026-12-19): Rain at 70% in the next 6 hours or raining now; Cold at feels
like 40° or colder, or a high or low of 40° or colder; Hot at feels like 90° or
warmer, or a daytime high of 90° or more; Windy at 20 mph, or gusts of 30.
"""

from __future__ import annotations

import os
import unittest
from datetime import timedelta
from pathlib import Path

os.environ["CAL_NO_AUTOAPP"] = "1"

from app import weather  # noqa: E402
from tests.test_weather import FC_URL, HR_URL, NOW, SENTINEL, conditions, forecast, hourly, make  # noqa: E402

APP_DIR = Path(__file__).resolve().parent.parent / "app"


def snap(cond=None, fc=None, hr=None):
    w, net, clock = make()
    if cond is not None:
        net.set(SENTINEL + "/api/conditions", cond)
    if fc is not None:
        net.set(FC_URL, fc)
    if hr is not None:
        net.set(HR_URL, hr)
    w.refresh_due()
    return w.snapshot()


def with_wind(fc, speed, gust=None):
    p = fc["properties"]["periods"][0]
    p["windSpeed"] = speed
    if gust is not None:
        p["windGust"] = gust
    return fc


class ReadingSymbols(unittest.TestCase):
    def test_mild_day_has_none(self):
        s = snap()
        self.assertEqual(s["now"]["symbols"], {"rain": False, "cold": False, "hot": False})

    def test_cold_at_feels_like_40(self):
        self.assertTrue(snap(conditions(temp=44, feels=40))["now"]["symbols"]["cold"])
        self.assertFalse(snap(conditions(temp=44, feels=41))["now"]["symbols"]["cold"])

    def test_cold_uses_feels_like_even_when_within_3_degrees(self):
        s = snap(conditions(temp=41, feels=39))          # feels_f is hidden (D76), the symbol still counts it
        self.assertIsNone(s["now"]["feels_f"])
        self.assertTrue(s["now"]["symbols"]["cold"])

    def test_hot_at_feels_like_90(self):
        self.assertTrue(snap(conditions(temp=86, feels=90))["now"]["symbols"]["hot"])
        self.assertFalse(snap(conditions(temp=86, feels=89))["now"]["symbols"]["hot"])

    def test_no_feels_like_uses_temperature(self):
        self.assertTrue(snap(conditions(temp=92, feels=None))["now"]["symbols"]["hot"])

    def test_rain_when_raining_now(self):
        self.assertTrue(snap(conditions(rain="light"))["now"]["symbols"]["rain"])
        self.assertFalse(snap(conditions(rain="none"))["now"]["symbols"]["rain"])


class ForecastSymbols(unittest.TestCase):
    def test_rain_at_70_percent(self):
        self.assertTrue(snap(hr=hourly(pops=(10, 70, 20)))["forecast"]["symbols"]["rain"])
        self.assertFalse(snap(hr=hourly(pops=(10, 60, 20)))["forecast"]["symbols"]["rain"])
        self.assertTrue(snap(hr=hourly(pops=(10, 66, 20)))["forecast"]["symbols"]["rain"])   # rounds to 70%, as shown

    def test_rain_beyond_6_hours_does_not_count(self):
        self.assertFalse(snap(hr=hourly(pops=(0, 0, 0, 0, 0, 0, 90)))["forecast"]["symbols"]["rain"])

    def test_cold_from_tonights_low(self):
        night = forecast(day=False, name="Tonight", temp=40)
        self.assertTrue(snap(fc=night)["forecast"]["symbols"]["cold"])
        self.assertFalse(snap(fc=forecast(day=False, name="Tonight", temp=41))["forecast"]["symbols"]["cold"])

    def test_cold_from_a_cold_high(self):
        self.assertTrue(snap(fc=forecast(temp=38))["forecast"]["symbols"]["cold"])

    def test_hot_from_todays_high(self):
        self.assertTrue(snap(fc=forecast(temp=90))["forecast"]["symbols"]["hot"])
        self.assertFalse(snap(fc=forecast(temp=89))["forecast"]["symbols"]["hot"])

    def test_a_warm_night_is_not_hot(self):
        self.assertFalse(snap(fc=forecast(day=False, name="Tonight", temp=91))["forecast"]["symbols"]["hot"])

    def test_windy_at_20_mph(self):
        self.assertTrue(snap(fc=with_wind(forecast(), "20 mph"))["forecast"]["symbols"]["windy"])
        self.assertTrue(snap(fc=with_wind(forecast(), "10 to 20 mph"))["forecast"]["symbols"]["windy"])
        self.assertFalse(snap(fc=with_wind(forecast(), "5 to 15 mph"))["forecast"]["symbols"]["windy"])

    def test_windy_from_gusts_of_30(self):
        self.assertTrue(snap(fc=with_wind(forecast(), "10 mph", "30 mph"))["forecast"]["symbols"]["windy"])
        self.assertFalse(snap(fc=with_wind(forecast(), "10 mph", "25 mph"))["forecast"]["symbols"]["windy"])

    def test_gusts_in_the_forecast_text_count(self):
        fc = forecast()
        fc["properties"]["periods"][0]["detailedForecast"] = "Breezy, with gusts as high as 35 mph."
        self.assertTrue(snap(fc=fc)["forecast"]["symbols"]["windy"])

    def test_no_wind_figure(self):
        self.assertFalse(snap(fc=with_wind(forecast(), "Calm"))["forecast"]["symbols"]["windy"])
        self.assertIsNone(weather._mph(None))
        self.assertEqual(weather._mph("15 to 25 mph"), 25)

    def test_old_forecast_has_no_symbols(self):
        w, net, clock = make()
        net.set(FC_URL, forecast(temp=95))
        w.refresh_due()
        clock.at = NOW + timedelta(hours=weather.FORECAST_MAX_HOURS, minutes=1)
        net.set(FC_URL, RuntimeError("down"))
        net.set(HR_URL, RuntimeError("down"))
        self.assertEqual(w.snapshot()["forecast"].get("symbols"), None)


class PageTests(unittest.TestCase):
    def setUp(self):
        self.js = (APP_DIR / "static" / "display.js").read_text(encoding="utf-8")
        self.css = (APP_DIR / "static" / "display.css").read_text(encoding="utf-8")

    def test_symbols_follow_the_age_rules(self):
        body = self.js[self.js.index("function wxSymbols("):self.js.index("function wxSymbolRow(")]
        self.assertIn("wxReadingCurrent(w, n) && w.now && w.now.symbols", body)
        self.assertIn("wxForecastShown(w, n) && w.forecast && w.forecast.symbols", body)

    def test_every_symbol_has_a_word_and_an_icon(self):
        self.assertIn('[["rain", "Rain"], ["cold", "Cold"], ["hot", "Hot"], ["windy", "Windy"]]', self.js)
        for key in ("sym-rain", "sym-cold", "sym-hot", "sym-windy"):
            self.assertIn('"' + key + '"', self.js)
        self.assertIn('c.appendChild(document.createTextNode(s[1]));', self.js)

    def test_on_the_card_and_in_the_panel_only(self):
        self.assertEqual(self.js.count("= wxSymbolRow(w, n"), 2)      # the card and the panel, not the line
        line = self.js[self.js.index("function drawWeather("):self.js.index("// ------------------------------------------------ quiet-day")]
        self.assertNotIn("wxSymbol", line)

    def test_chips_are_grey_not_coloured(self):
        self.assertIn(".wxs-chip", self.css)
        self.assertIn("background: var(--button-2)", self.css[self.css.index(".wxs-chip"):])


if __name__ == "__main__":
    unittest.main()
