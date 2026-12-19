"""Sunrise and sunset for the shelf's quiet-day weather card (v1.3, CAL-018).

Worked out on the server from the home location already set for the weather
(CAL_WEATHER_LATLON, rounded to 2 decimals); no internet and no outside service.
Each day of the display's schedule carries its own times, so the shelf's saved
copy stays right for the whole saved window when the server can't be reached,
and the Pi works nothing out itself (as with recurrence, D8).

The method is NOAA's solar calculator (the "General Solar Position" equations
behind its spreadsheet): the sun's declination and the equation of time at the
moment of the event, the standard 0.833° below the horizon for refraction and
the sun's disc, refined twice. Its results agree with published tables to
within a minute at this latitude; the 2-decimal location moves them by seconds.

Times are household wall-clock (America/New_York), so daylight saving is
handled by the time zone conversion, never by hand.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

from . import timeutil

ZENITH = 90.833          # degrees: refraction plus the sun's radius
J2000 = 2451545.0


def _rad(x: float) -> float:
    return math.radians(x)


def _deg(x: float) -> float:
    return math.degrees(x)


def _solar(jd: float) -> tuple[float, float]:
    """(declination in degrees, equation of time in minutes) at Julian day `jd`."""
    jc = (jd - J2000) / 36525.0
    lon0 = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360
    anom = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
    ecc = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
    centre = (math.sin(_rad(anom)) * (1.914602 - jc * (0.004817 + 0.000014 * jc))
              + math.sin(_rad(2 * anom)) * (0.019993 - 0.000101 * jc)
              + math.sin(_rad(3 * anom)) * 0.000289)
    omega = 125.04 - 1934.136 * jc
    app_long = lon0 + centre - 0.00569 - 0.00478 * math.sin(_rad(omega))
    obliq = 23 + (26 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60) / 60
    obliq += 0.00256 * math.cos(_rad(omega))
    decl = _deg(math.asin(math.sin(_rad(obliq)) * math.sin(_rad(app_long))))
    y = math.tan(_rad(obliq / 2)) ** 2
    eqt = 4 * _deg(y * math.sin(2 * _rad(lon0))
                   - 2 * ecc * math.sin(_rad(anom))
                   + 4 * ecc * y * math.sin(_rad(anom)) * math.cos(2 * _rad(lon0))
                   - 0.5 * y * y * math.sin(4 * _rad(lon0))
                   - 1.25 * ecc * ecc * math.sin(2 * _rad(anom)))
    return decl, eqt


def _event_utc_minutes(jd0: float, lat: float, lon: float, rising: bool) -> float | None:
    """Minutes after 00:00 UTC on the day starting at Julian day `jd0`, or None (no sunrise or sunset)."""
    minutes = 720 - 4 * lon            # first guess: solar noon
    for _ in range(3):                 # refine at the moment of the event itself
        decl, eqt = _solar(jd0 + minutes / 1440.0)
        cos_ha = (math.cos(_rad(ZENITH)) / (math.cos(_rad(lat)) * math.cos(_rad(decl)))
                  - math.tan(_rad(lat)) * math.tan(_rad(decl)))
        if not -1.0 <= cos_ha <= 1.0:
            return None                # polar day or night; never at a household latitude
        ha = _deg(math.acos(cos_ha))
        noon = 720 - 4 * lon - eqt
        minutes = noon - 4 * ha if rising else noon + 4 * ha
    return minutes


def _event(d: date, lat: float, lon: float, rising: bool) -> datetime | None:
    """The sunrise (or sunset) falling on local date `d`, as naive household time to the minute."""
    for shift in (0, -1, 1):           # the UTC day that holds the local event
        day = d + timedelta(days=shift)
        jd0 = day.toordinal() + 1721424.5          # Julian day at 00:00 UTC
        m = _event_utc_minutes(jd0, lat, lon, rising)
        if m is None:
            return None
        utc = datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(minutes=m)
        local = utc.astimezone(timeutil.TZ).replace(tzinfo=None)
        local = (local + timedelta(seconds=30)).replace(second=0, microsecond=0)   # nearest minute
        if local.date() == d:
            return local
    return None


def times(d: date, lat: float, lon: float) -> dict | None:
    """Sunrise and sunset on local date `d`, for the display's day entry.

    {"sunrise": "YYYY-MM-DDTHH:MM", "sunrise_label": "7:16 AM", "sunset": ..., "sunset_label": ...},
    or None when either can't be worked out.
    """
    rise, set_ = _event(d, lat, lon, True), _event(d, lat, lon, False)
    if rise is None or set_ is None:
        return None
    return {
        "sunrise": rise.strftime(timeutil.DT_FMT),
        "sunrise_label": timeutil.fmt_time(rise),
        "sunset": set_.strftime(timeutil.DT_FMT),
        "sunset_label": timeutil.fmt_time(set_),
    }
