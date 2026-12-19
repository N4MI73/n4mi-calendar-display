"""Weather for the shelf (v1.2; decisions D69, D73-D78).

Two sources, both fetched by this server, never by the Pi:

- Weather Sentinel's /api/conditions on the NAS: the Tempest reading
  (temperature, feels-like, rain now) and the NWS alerts it already tracks for
  the county (D73). Its own `available` flags say when either is stale.
- The NWS API (api.weather.gov), for the forecast and the sky-condition word
  only. The home location and a contact email come from Portainer variables,
  never from the public repository (D77).

Fetching runs in a background thread, started by a display request when data
is due, so a slow or missing source never delays the display. The last good
data is kept, and its age decides what the display may show:

- Readings more than CURRENT_MINUTES old are "not current": the line shows no
  temperature (D75).
- Alerts are "unknown" (never "none") when Weather Sentinel can't be reached,
  when its NWS check is failing, or while it runs a test simulation (D73, D74).
- The forecast is hidden once it is more than FORECAST_MAX_HOURS old (D75).

The display receives plain values plus the times they were measured, so it can
apply the same age rules to its saved copy when it can't reach the server.
Nothing here is household data, and no error message carries an address.
"""

from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Callable

from . import timeutil

# How often each source is asked (seconds), and how long to wait after a failure.
SENTINEL_EVERY = 60
FORECAST_EVERY = 30 * 60
FORECAST_RETRY = 5 * 60
POINTS_EVERY = 24 * 3600      # NWS asks that the grid lookup be refreshed now and then
FETCH_TIMEOUT = 8

# The display rules (D74-D76).
CURRENT_MINUTES = 15          # readings older than this are "not current"
ALERTS_FRESH_SECONDS = 5 * 60 # no good Weather Sentinel answer for this long: alerts unknown
FORECAST_MAX_HOURS = 6        # an older forecast is hidden
FEELS_LIKE_DIFF = 3           # show feels-like only when it differs by this much (°F)
RAIN_HOURS = 6                # "rain in the next 6 hours"

# Weather symbols on the quiet-day card and in the panel (v1.4, CAL-017; Dan, 2026-12-19).
SYMBOL_RAIN_PCT = 70          # Rain: raining now, or this chance or more in the next 6 hours
SYMBOL_COLD_F = 40            # Cold: feels like this or colder now, or the period's high or low this or colder
SYMBOL_HOT_F = 90             # Hot: feels like this or warmer now, or today's high this or more
SYMBOL_WIND_MPH = 20          # Windy: forecast wind this or more ...
SYMBOL_GUST_MPH = 30          # ... or gusts this or more

MAX_TEXT = 400                # NWS and alert texts are trimmed to this length

RED_LEVELS = ("critical", "warning")
AMBER_LEVELS = ("watch", "advisory")
LEVEL_RANK = {"advisory": 1, "watch": 2, "warning": 3, "critical": 4}
LEVEL_WORD = {"critical": "Warning", "warning": "Warning", "watch": "Watch", "advisory": "Advisory"}

RAIN_WORD = {   # Tempest rain_rate_level -> the line's word (D76)
    "very_light": "Raining (light)", "light": "Raining (light)",
    "moderate": "Raining (moderate)",
    "heavy": "Raining (heavy)", "very_heavy": "Raining (heavy)", "extreme": "Raining (heavy)",
}

NWS_BASE = "https://api.weather.gov"


class FetchError(Exception):
    """A source couldn't be read. The message names what went wrong, never an address."""


# ------------------------------------------------------------------ settings

def settings_from_env(env=None) -> dict:
    """The weather settings from Portainer variables.

    CAL_WEATHER_SENTINEL_URL  Weather Sentinel's base address, e.g. http://<nas-ip>:8085
    CAL_WEATHER_LATLON        home latitude,longitude; rounded here to 2 decimals (about 1 km)
    CAL_NWS_CONTACT           contact email the NWS asks every program to send

    Weather is enabled when either source is configured. Without the location
    (or the contact), there is no forecast or sky word; without Weather
    Sentinel, readings are never current and alerts are always unknown.
    """
    env = os.environ if env is None else env
    sentinel = (env.get("CAL_WEATHER_SENTINEL_URL") or "").strip().rstrip("/")
    if sentinel and not sentinel.startswith(("http://", "https://")):
        sentinel = ""
    lat = lon = None
    raw = (env.get("CAL_WEATHER_LATLON") or "").strip()
    m = re.fullmatch(r"\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*", raw)
    if m:
        la, lo = float(m.group(1)), float(m.group(2))
        if -90 <= la <= 90 and -180 <= lo <= 180:
            lat, lon = round(la, 2), round(lo, 2)
    contact = (env.get("CAL_NWS_CONTACT") or "").strip()
    return {
        "sentinel_url": sentinel,
        "lat": lat,
        "lon": lon,
        "contact": contact,
        "enabled": bool(sentinel or lat is not None),
        "forecast_possible": lat is not None and bool(contact),
    }


# ------------------------------------------------------------------ fetching

def _http_json(url: str, headers: dict, timeout: int = FETCH_TIMEOUT) -> dict:
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(2 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        raise FetchError(f"HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        raise FetchError(f"couldn't connect ({type(exc.reason).__name__})") from None
    except TimeoutError:
        raise FetchError("timed out") from None
    except Exception as exc:
        raise FetchError(f"couldn't read ({type(exc).__name__})") from None
    if len(data) > 2 * 1024 * 1024:
        raise FetchError("answer unexpectedly large")
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        raise FetchError("answer wasn't JSON") from None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(text) -> datetime | None:
    """An ISO time from NWS or Weather Sentinel as an aware datetime, or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        dt = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _local(dt: datetime) -> datetime:
    """Aware -> naive household wall-clock time."""
    return dt.astimezone(timeutil.TZ).replace(tzinfo=None, second=0, microsecond=0)


def _local_text(dt: datetime | None) -> str | None:
    return None if dt is None else _local(dt).strftime(timeutil.DT_FMT)


def _hour_label(dt: datetime) -> str:
    """'3 PM' for 15:00 local, '3:30 PM' when not on the hour."""
    loc = _local(dt)
    return timeutil.fmt_time(loc).replace(":00 ", " ")


def _until_label(dt: datetime | None, now_utc: datetime) -> str | None:
    """'9:45 PM' today, 'Tomorrow 6 AM', or 'Thu 6 AM' further out."""
    if dt is None:
        return None
    loc, today = _local(dt), _local(now_utc).date()
    t = _hour_label(dt)
    days = (loc.date() - today).days
    if days <= 0:
        return t
    if days == 1:
        return "Tomorrow " + t
    return loc.strftime("%a ") + t


def _trim(text, limit: int = MAX_TEXT) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _sentence_case(word: str) -> str:
    word = _trim(word, 60)
    return word[:1].upper() + word[1:].lower() if word else ""


def icon_for(word: str, is_day: bool | None) -> str:
    """A small icon name the display draws: sun, moon, partly, cloud, rain, storm, snow, fog."""
    w = (word or "").lower()
    if "thunder" in w or "storm" in w:
        return "storm"
    if "snow" in w or "sleet" in w or "flurr" in w or "ice" in w:
        return "snow"
    if "rain" in w or "shower" in w or "drizzle" in w:
        return "rain"
    if "fog" in w or "haze" in w or "smoke" in w:
        return "fog"
    if "partly" in w or "mostly sunny" in w or "mostly clear" in w:
        return "partly"
    if "cloud" in w or "overcast" in w:
        return "cloud"
    if "sunny" in w or "clear" in w or "fair" in w:
        return "sun" if is_day is not False else "moon"
    return "cloud" if w else ""


def _gusts(period: dict) -> str | None:
    g = period.get("windGust")
    if isinstance(g, dict) and isinstance(g.get("value"), (int, float)):
        val = g["value"]
        if "km_h" in str(g.get("unitCode", "")):
            val = val / 1.609344
        return f"{round(val)} mph"
    if isinstance(g, str) and g.strip():
        return _trim(g, 20)
    m = re.search(r"gusts? (?:as high as|up to|to) (\d+) mph", str(period.get("detailedForecast") or ""), re.I)
    return f"{m.group(1)} mph" if m else None


def _mph(text) -> int | None:
    """The highest number in an NWS wind text: "15 to 25 mph" -> 25; None if there is none."""
    nums = [int(n) for n in re.findall(r"\d+", str(text or ""))]
    return max(nums) if nums else None


def _pop(period: dict) -> int | None:
    p = period.get("probabilityOfPrecipitation")
    if isinstance(p, dict) and isinstance(p.get("value"), (int, float)):
        return int(round(p["value"]))
    return None


# ------------------------------------------------------------------ the source

class Weather:
    """Holds the last good data from both sources and turns it into the display's field.

    `fetch_json(url, headers)` and `clock()` can be replaced in tests, so nothing
    there touches the network.
    """

    def __init__(self, settings: dict, fetch_json: Callable[[str, dict], dict] | None = None,
                 clock: Callable[[], datetime] | None = None):
        self.cfg = settings
        self.fetch_json = fetch_json or _http_json
        self.clock = clock or _utc_now
        self._lock = threading.Lock()
        self._running = False
        # Weather Sentinel
        self.sentinel: dict | None = None
        self.sentinel_ok_at: datetime | None = None
        self.sentinel_tried_at: datetime | None = None
        self.sentinel_error = ""
        # NWS
        self.points: dict | None = None          # {"forecast": url, "hourly": url}
        self.points_at: datetime | None = None
        self.forecast: dict | None = None        # properties of the 12-hour forecast
        self.hourly: dict | None = None          # properties of the hourly forecast
        self.forecast_ok_at: datetime | None = None
        self.forecast_tried_at: datetime | None = None
        self.forecast_error = ""

    # ---------------------------------------------------------- refreshing

    def _nws_headers(self) -> dict:
        return {"User-Agent": f"(N4MI Calendar Display, {self.cfg['contact']})",
                "Accept": "application/geo+json"}

    def refresh_sentinel(self) -> None:
        if not self.cfg.get("sentinel_url"):
            return
        now = self.clock()
        try:
            data = self.fetch_json(self.cfg["sentinel_url"] + "/api/conditions",
                                   {"User-Agent": "N4MI-Calendar-Display"})
            if not isinstance(data, dict) or not isinstance(data.get("tempest"), dict):
                raise FetchError("unexpected answer")
            with self._lock:
                self.sentinel, self.sentinel_ok_at, self.sentinel_error = data, now, ""
        except FetchError as exc:
            with self._lock:
                self.sentinel_error = str(exc)
        except Exception as exc:  # never let a message carry an address
            with self._lock:
                self.sentinel_error = f"failed ({type(exc).__name__})"
        finally:
            with self._lock:
                self.sentinel_tried_at = now

    def refresh_forecast(self) -> None:
        if not self.cfg.get("forecast_possible"):
            return
        now = self.clock()
        try:
            if self.points is None or self.points_at is None or (now - self.points_at).total_seconds() >= POINTS_EVERY:
                p = self.fetch_json(f"{NWS_BASE}/points/{self.cfg['lat']:.2f},{self.cfg['lon']:.2f}",
                                    self._nws_headers())
                props = (p or {}).get("properties") or {}
                fc, hr = props.get("forecast"), props.get("forecastHourly")
                if not (isinstance(fc, str) and fc.startswith(NWS_BASE) and isinstance(hr, str) and hr.startswith(NWS_BASE)):
                    raise FetchError("NWS location lookup gave no forecast")
                with self._lock:
                    self.points, self.points_at = {"forecast": fc, "hourly": hr}, now
            fc = (self.fetch_json(self.points["forecast"], self._nws_headers()) or {}).get("properties") or {}
            hr = (self.fetch_json(self.points["hourly"], self._nws_headers()) or {}).get("properties") or {}
            if not isinstance(fc.get("periods"), list) or not isinstance(hr.get("periods"), list):
                raise FetchError("NWS forecast had no periods")
            with self._lock:
                self.forecast, self.hourly, self.forecast_ok_at, self.forecast_error = fc, hr, now, ""
        except FetchError as exc:
            with self._lock:
                self.forecast_error = str(exc)
                if "HTTP 404" in str(exc):     # the grid may have moved: look it up again next time
                    self.points = None
        except Exception as exc:
            with self._lock:
                self.forecast_error = f"failed ({type(exc).__name__})"
        finally:
            with self._lock:
                self.forecast_tried_at = now

    def _due(self, now: datetime) -> tuple[bool, bool]:
        s_due = bool(self.cfg.get("sentinel_url")) and (
            self.sentinel_tried_at is None or (now - self.sentinel_tried_at).total_seconds() >= SENTINEL_EVERY)
        f_due = False
        if self.cfg.get("forecast_possible"):
            if self.forecast_tried_at is None:
                f_due = True
            else:
                wait = FORECAST_EVERY if self.forecast_error == "" else FORECAST_RETRY
                f_due = (now - self.forecast_tried_at).total_seconds() >= wait
        return s_due, f_due

    def refresh_due(self) -> None:
        """Fetch whatever is due, now, in this thread (tests and the background thread use it)."""
        s_due, f_due = self._due(self.clock())
        if s_due:
            self.refresh_sentinel()
        if f_due:
            self.refresh_forecast()

    def maybe_refresh(self) -> None:
        """Start a background fetch if anything is due and none is running."""
        if not self.cfg.get("enabled"):
            return
        with self._lock:
            if self._running or not any(self._due(self.clock())):
                return
            self._running = True

        def run():
            try:
                self.refresh_due()
            finally:
                with self._lock:
                    self._running = False

        threading.Thread(target=run, name="weather-refresh", daemon=True).start()

    # ---------------------------------------------------------- the display's field

    def snapshot(self) -> dict:
        """What GET /api/v1/display carries as `weather` (fields are only ever added)."""
        if not self.cfg.get("enabled"):
            return {"enabled": False}
        now = self.clock()
        with self._lock:
            sentinel, s_ok = self.sentinel, self.sentinel_ok_at
            s_tried = self.sentinel_tried_at
            forecast, hourly, f_ok = self.forecast, self.hourly, self.forecast_ok_at
            f_tried = self.forecast_tried_at

        ready = (s_tried is not None) or (not self.cfg.get("sentinel_url") and f_tried is not None)
        out = {
            "enabled": True,
            "ready": ready,                       # False until the first attempt: the display shows nothing yet
            "generated": _local_text(now),
            "rules": {"current_minutes": CURRENT_MINUTES, "forecast_max_hours": FORECAST_MAX_HOURS},
        }

        # Sky word and day/night from the hourly forecast period covering now.
        sky, is_day = "", None
        f_fresh = f_ok is not None and (now - f_ok) <= timedelta(hours=FORECAST_MAX_HOURS)
        if f_fresh and hourly:
            for p in hourly.get("periods") or []:
                st, en = _parse_iso(p.get("startTime")), _parse_iso(p.get("endTime"))
                if st and en and st <= now < en:
                    sky, is_day = _sentence_case(p.get("shortForecast") or ""), p.get("isDaytime")
                    break

        out["now"] = self._now_block(sentinel, s_ok, now, sky, is_day)
        out["alerts"] = self._alerts_block(sentinel, s_ok, now)
        out["forecast"] = self._forecast_block(forecast, hourly, f_ok, now) if f_fresh else {"available": False}
        if f_ok is not None and not f_fresh:
            out["forecast"]["last_updated"] = _local_text(f_ok)
        return out

    def _now_block(self, sentinel, s_ok, now, sky, is_day) -> dict:
        t = (sentinel or {}).get("tempest") or {}
        temp = t.get("temperature_f")
        if sentinel is None or s_ok is None or not isinstance(temp, (int, float)):
            return {"available": False, "current": False, "word": sky, "icon": icon_for(sky, is_day)}
        age = t.get("observation_age_sec")
        measured = s_ok - timedelta(seconds=age) if isinstance(age, (int, float)) else s_ok
        current = bool(t.get("available")) and (now - measured) <= timedelta(minutes=CURRENT_MINUTES)
        temp_i = int(round(temp))
        feels = t.get("feels_like_f")
        feels_i = int(round(feels)) if isinstance(feels, (int, float)) else None
        felt = feels_i if feels_i is not None else temp_i     # for the symbols, before the 3° rule
        if feels_i is not None and abs(feels_i - temp_i) < FEELS_LIKE_DIFF:
            feels_i = None
        rain = RAIN_WORD.get(str(t.get("rain_rate_level") or ""))
        word = rain or sky
        return {
            "available": True,
            "current": current,
            "temp_f": temp_i,
            "feels_f": feels_i,              # None when within 3° of the temperature (D76)
            "word": word,                    # measured rain overrides the NWS word
            "raining": bool(rain),
            "icon": "rain" if rain else icon_for(sky, is_day),
            "measured": _local_text(measured),
            "measured_label": timeutil.fmt_time(_local(measured)),
            # v1.4: symbols this reading calls for; the display shows them only while it is current.
            "symbols": {"rain": bool(rain), "cold": felt <= SYMBOL_COLD_F, "hot": felt >= SYMBOL_HOT_F},
        }

    def _alerts_block(self, sentinel, s_ok, now) -> dict:
        reason = None
        if not self.cfg.get("sentinel_url"):
            reason = "not_configured"
        elif sentinel is None or s_ok is None or (now - s_ok).total_seconds() > ALERTS_FRESH_SECONDS:
            reason = "sentinel_unreachable"
        elif sentinel.get("simulation"):
            reason = "simulation"                 # test data is never shown (D73)
        elif not (sentinel.get("nws") or {}).get("available"):
            reason = "nws_check_failing"
        if reason:
            return {"status": "unknown", "reason": reason, "dot": None, "word": None, "items": []}

        items = []
        for a in (sentinel.get("nws") or {}).get("alerts") or []:
            level = str(a.get("level") or "")
            if level not in LEVEL_RANK:           # informational statements get no dot (D74)
                continue
            until = _parse_iso(a.get("ends")) or _parse_iso(a.get("expires"))
            items.append({
                "level": level,
                "color": "red" if level in RED_LEVELS else "amber",
                "word": LEVEL_WORD[level],
                "event": _trim(a.get("event"), 80),
                "until": _local_text(until),
                "until_label": _until_label(until, now),
                "what": _trim(a.get("what") or a.get("headline")),
                "instruction": _trim(a.get("instruction")),
            })
        items.sort(key=lambda i: -LEVEL_RANK[i["level"]])   # stable: Weather Sentinel's order within a level
        top = items[0] if items else None
        return {
            "status": "ok",
            "dot": top["color"] if top else None,
            "word": top["word"] if top else None,
            "items": items,
            "checked": _local_text(_parse_iso((sentinel.get("nws") or {}).get("last_polled_at")) or s_ok),
        }

    def _forecast_block(self, forecast, hourly, f_ok, now) -> dict:
        period = None
        for p in (forecast or {}).get("periods") or []:
            en = _parse_iso(p.get("endTime"))
            if en and en > now:
                period = p
                break
        if period is None:
            return {"available": False, "last_updated": _local_text(f_ok)}

        best, best_at = None, None
        horizon = now + timedelta(hours=RAIN_HOURS)
        for p in (hourly or {}).get("periods") or []:
            st, en = _parse_iso(p.get("startTime")), _parse_iso(p.get("endTime"))
            if not st or not en or en <= now or st >= horizon:
                continue
            pop = _pop(p)
            if pop is not None and (best is None or pop > best):
                best, best_at = pop, max(st, now)
        rain = None
        if best is not None:
            pct = int(best / 10 + 0.5) * 10       # nearest 10%, as NWS words it (Dan, 2026-12-09)
            rain = {"pct": pct, "at": _hour_label(best_at) if pct > 0 else None}

        temp = period.get("temperature")
        day = bool(period.get("isDaytime"))
        wind = " ".join(x for x in (str(period.get("windDirection") or "").strip(),
                                    str(period.get("windSpeed") or "").strip()) if x)
        updated = _parse_iso((forecast or {}).get("updateTime")) or _parse_iso((forecast or {}).get("generatedAt")) or f_ok
        temp_i = int(temp) if isinstance(temp, (int, float)) else None
        wind_mph, gust_mph = _mph(period.get("windSpeed")), _mph(_gusts(period))
        return {
            "available": True,
            "period": _trim(period.get("name"), 40),          # NWS's own name: "This Afternoon", "Tonight"
            "is_day": day,
            "text": _trim(period.get("detailedForecast")),
            "temp_label": "High" if day else "Low",
            "temp_f": int(temp) if isinstance(temp, (int, float)) else None,
            "rain": rain,                                      # highest chance in the next 6 hours (nearest 10%), and when
            "wind": _trim(wind, 40) or None,
            "gusts": _gusts(period),
            "updated": _local_text(updated),
            "updated_label": timeutil.fmt_time(_local(updated)),
            # v1.4: symbols this forecast calls for; the display shows them only while it is shown.
            "symbols": {
                "rain": bool(rain) and rain["pct"] >= SYMBOL_RAIN_PCT,
                "cold": temp_i is not None and temp_i <= SYMBOL_COLD_F,
                "hot": temp_i is not None and day and temp_i >= SYMBOL_HOT_F,
                "windy": (wind_mph is not None and wind_mph >= SYMBOL_WIND_MPH)
                         or (gust_mph is not None and gust_mph >= SYMBOL_GUST_MPH),
            },
        }

    def diagnostics(self) -> dict:
        """For Dan: what is configured (never the values) and how the last fetches went."""
        with self._lock:
            return {
                "enabled": bool(self.cfg.get("enabled")),
                "sentinel_configured": bool(self.cfg.get("sentinel_url")),
                "location_configured": self.cfg.get("lat") is not None,
                "contact_configured": bool(self.cfg.get("contact")),
                "sentinel_last_ok": _local_text(self.sentinel_ok_at),
                "sentinel_error": self.sentinel_error,
                "forecast_last_ok": _local_text(self.forecast_ok_at),
                "forecast_error": self.forecast_error,
            }
