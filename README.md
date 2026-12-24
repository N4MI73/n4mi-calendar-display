# N4MI Calendar Display

A self-hosted household calendar: a small server on the home network, a
browser editor that also works on a phone, and a shelf-mounted touch display
(Raspberry Pi 5 running Chromium in kiosk mode).

It is independent of Google, Apple and other cloud calendars. Google Calendar
is used only as a read-only import source, and only when the owner starts an
import.

![The shelf display on a busy morning](docs/images/shelf-home.png)

| A quiet day | The weather panel |
| --- | --- |
| ![A quiet day: weather card with symbols, sunrise and sunset](docs/images/shelf-quiet-day.png) | ![The weather panel](docs/images/shelf-weather.png) |

*Names, events and places in the pictures are made up.*

## Documentation

- **[User guide](docs/user-guide.md):** using the shelf display and the editor
  day to day. There's a printable one-page
  [shelf quick guide](docs/shelf-quick-guide.pdf) too.
- **[Building your own](docs/building-your-own.md):** parts, running the
  server, first run and the display. It's shared as is, with no support
  promised; you're encouraged to tailor it with your favourite AI agent.
- **[Raspberry Pi setup](docs/pi-setup.md):** the kiosk, the helper, night
  mode, the read-only file system and the update routine.
- **[Server README](server/README.md):** deployment, environment variables,
  the display API, data and backups, and the tests.

## What it does

**On the shelf**
- Today and Coming up (two weeks, with a See all panel reaching a year ahead).
  People and categories are shown as coloured pills, always with a name.
- Reminder banners, including days ahead for birthdays, and household
  "I did it" reminders with Undo.
- Add, move and delete on the touch screen, with one-tap titles and a
  large-key keyboard.
- An "Out of town" tag on events away from home.
- Optional weather: a weather line with National Weather Service alerts and a
  forecast panel. On a day with nothing scheduled, a larger card adds sunrise
  and sunset and simple Rain, Cold, Hot and Windy symbols.
- An offline copy with a clear "Not updated since" bar, night mode with the
  screen fully off, and a health button with Restart and Shut down.

**In the editor** (computer or phone)
- Events with one or more people, a category, and an optional place, notes and
  "Out of town".
- Repeating events: weekly, monthly by weekday or date, and yearly. Single
  dates can be skipped or changed, or a series changed from a date on.
- Reminders in minutes, hours or days; household reminders; people,
  categories and settings; a Tips page; Recently deleted; a backup download.

**Google import** (optional)
- Read-only, started by hand, and reviewed before anything changes; nothing is
  merged or deleted on its own.
- A "Not in Google" list with a pre-filled Add to Google link.
- US holidays calculated on the server; a new place asks "Local or out of
  town?" once and remembers the answer.

**Raspberry Pi**
- Kiosk and helper as systemd user services, a read-only file system, tested
  through repeated power cuts and an unattended week.

## What's here

| Folder | Contents |
| --- | --- |
| `server/` | The calendar server (Python, FastAPI, SQLite), the editor pages, the display page, tests, Dockerfile and compose file. See [`server/README.md`](server/README.md). |
| `.github/workflows/` | Tests the server, then builds its Docker image and publishes it to GitHub Container Registry. |
| `docs/` | The [user guide](docs/user-guide.md), [building your own](docs/building-your-own.md), the [Raspberry Pi setup](docs/pi-setup.md), and screenshots. |
| `display/` | The Raspberry Pi side: kiosk and helper services, installer, and their tests. See [`display/README.md`](display/README.md). |

## Status and versions

In daily use by one household since late October 2026. Current version:
**1.5** (December 2026).

| Version | Date | What it added |
| --- | --- | --- |
| 1.5 | Dec 2026 | Household reminders counted from when they were last done |
| 1.4 | Dec 2026 | Weather symbols (Rain, Cold, Hot, Windy) on the quiet-day card and in the weather panel |
| 1.3 | Dec 2026 | Quiet-day weather card with sunrise and sunset; the next sunrise or sunset in the weather panel |
| 1.2 | Dec 2026 | Weather line and forecast panel with National Weather Service alerts; a `client=` option for other read-only displays (1.2.1) |
| 1.1 | Nov 2026 | "Out of town" tag, an earlier reminder for events away from home, and "Local or out of town?" at import |
| 1.0 | Nov 2026 | First release: editor, shelf display, Google import, holidays, health button, Raspberry Pi kiosk |

Release notes are on the [Releases](https://github.com/N4MI73/n4mi-calendar-display/releases) page.

## Privacy

This repository holds code only. Real calendar data, database files, exports,
backups and import URLs are never committed. Tests and screenshots use
fictional data.

## Licence

MIT. See [LICENSE](LICENSE).
