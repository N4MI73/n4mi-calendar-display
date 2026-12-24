# N4MI Calendar Display — server

FastAPI + SQLite. Serves the editor (works on a computer or a phone), the
shelf display page (`/display`) and the display's JSON API (`/api/v1/...`).

The editor manages events (one-off and repeating), household "I did it"
reminders, people, categories, display settings, the shelf's quick titles and
recently deleted events, and reviews imports from Google Calendar (read only).
The shelf display can add, move and delete events.

## Running it

| | |
| --- | --- |
| Host | `n4misrv` (192.168.6.30), Docker, deployed as a Portainer stack |
| Port | **8087** — open `http://192.168.6.30:8087/` |
| Image | `ghcr.io/n4mi73/n4mi-calendar-display` (tags `latest` and the short commit SHA) |
| Data | `/srv/docker/n4mi-calendar-display/data/calendar.db` on the host (bind mount to `/data`) |
| Runs as | uid 1000 (not root) |
| Access | Home network only. No login in version 1. |

### Environment variables

| Name | Default | Purpose |
| --- | --- | --- |
| `TZ` | `America/New_York` | Household time zone. All times are stored as local wall-clock times in this zone. |
| `CAL_DB_PATH` | `/data/calendar.db` | Where the database lives inside the container. |
| `CAL_SOURCE_1_URL` | (none) | The Google calendar's **private iCal address**. A credential: set it in Portainer only, never in this repository. `CAL_SOURCE_2_URL` … `_5_` add more calendars (add a matching line to the compose file). |
| `CAL_WEATHER_SENTINEL_URL` | (none) | Weather (v1.2): the address of a Weather Sentinel server, e.g. `http://<nas-ip>:8085`. Source of the current reading and of the NWS alerts. |
| `CAL_WEATHER_LATLON` | (none) | Weather (v1.2): home latitude and longitude, `39.74,-97.09` style, for the NWS forecast. Rounded to 2 decimals by the app. Set it in Portainer, not here. |
| `CAL_NWS_CONTACT` | (none) | Weather (v1.2): a contact email the National Weather Service asks every program to send. Without it there is no forecast. |

### How an update reaches the server

1. Commit and push to `main` (GitHub Desktop).
2. GitHub Actions runs the tests, then builds and publishes the image
   (`.github/workflows/build-image.yml`). If a test fails, nothing is published.
3. In Portainer (`n4misrv` environment): **Stacks → n4mi-calendar-display →
   Pull and redeploy**.

Portainer cannot build images on `n4misrv`, which is why the compose file only
pulls a finished image (`pull_policy: always`).

### First deployment

1. After the first workflow run, set the GitHub package
   `n4mi-calendar-display` to **Public** (GitHub → Packages → package settings
   → Change visibility). Once only.
2. On `n4misrv`, create the data folder and give it to uid 1000:

   ```bash
   sudo mkdir -p /srv/docker/n4mi-calendar-display/data
   sudo chown 1000:1000 /srv/docker/n4mi-calendar-display/data
   ```

3. Portainer → `n4misrv` environment → **Stacks → Add stack → Repository**:
   - Name: `n4mi-calendar-display`
   - Repository URL: `https://github.com/N4MI73/n4mi-calendar-display`
   - Reference: `refs/heads/main`
   - Compose path: `server/docker-compose.yml`
4. Deploy, then open `http://192.168.6.30:8087/`.

### Health checks

- `GET /healthz` → `{"ok": true}` when the web server is up (also used by the
  container's own health check).
- `GET /api/status` → `{"ok": true, "version": …, "schema": …}` when the
  database can be read; HTTP 503 with `"ok": false` when it can't. For Uptime
  Kuma, use an HTTP keyword monitor on this URL looking for `"ok":true`.

## Database and backups

- SQLite, one file. Schema changes are numbered migrations in
  `app/migrations/` and run automatically at start-up. Before applying a new
  migration to an existing database, the server writes a copy beside it named
  `calendar.db.pre-v<N>-<timestamp>.bak`.
- The host's nightly backup copies the database. Test one restore after the
  first nightly backup has run.
- **Download a backup (v0.6.3):** Settings → Backup → **Download a backup**
  (`GET /settings/backup`) gives a consistent copy of the whole database as
  `calendar-backup-YYYY-MM-DD-HHMM.db`, made with SQLite's backup method. Keep
  it private: it holds the household's events.
- **Putting a backup back** (on the host, deliberately; there's no restore button):
  1. In Portainer, **stop** the stack.
  2. On the host, keep the current file aside:
     `mv /srv/docker/n4mi-calendar-display/data/calendar.db /srv/docker/n4mi-calendar-display/data/calendar.db.before-restore`
  3. Copy the backup in as `calendar.db` in that folder, owned by uid 1000
     (`sudo chown 1000:1000 calendar.db`).
  4. **Start** the stack. If the backup is from an older version, the app
     upgrades it at start-up (and writes its usual `.pre-v<N>` copy first).
  5. Check `/api/status` (`"ok":true`, the expected event count) and the shelf.
     Remove `calendar.db.before-restore` once you're satisfied.
- Never commit a database, export or backup to this repository.

## Repeating events and reminders

- Repeat patterns are stored as standard iCalendar RRULE text (the form
  Google uses), with the series' first date and optional last date in their
  own columns. The editor offers weekly (every week or every other week, on
  chosen days), monthly on the 1st–5th or last weekday, monthly on a date,
  and yearly. Expansion uses `python-dateutil`, so any valid RRULE (for
  example one imported later) still works; the editor shows it as "set
  elsewhere".
- One date of a series can be skipped or changed (time, place, title, notes)
  without touching the others. These are kept in `event_exceptions`, keyed by
  the date the occurrence originally fell on.
- Household reminders show from their appear time (default: the end of night
  mode) until someone taps "I did it". With carry-over off they disappear at
  the end of their day; with it on they stay until done, as a single item.
  "Undo" restores the previous state. A reminder can also be one-off ("Doesn't
  repeat", stored as a one-date rule): it shows on its date and is finished
  for good once someone taps "I did it".
- A household reminder can instead be counted **from when it was done** (v1.5):
  `after_done_days` holds the number of days (1 to 730). It shows from its
  first date until someone taps "I did it", then again that many days after the
  day of the tap. It always carries over, since without a tick there is no day
  to count from. Changing the first date to one after the last tick sets the
  next date by hand. Not offered for events.

- A repeating event can be changed or deleted for **just one date**, **from a
  date on** (the series ends the day before and a new series starts on that
  date with the same people; adjusted dates that no longer fit the new pattern
  are listed for confirmation first), or **for every date**.

## Reminders on the display

- Lead times are entered as a number and a unit (minutes, hours or days) and
  stored as minutes. Each category has a default for timed events and a
  separate default, in days, for all-day events such as birthdays (blank =
  none). An event can use the default, set its own, or have no reminder.
- The banner reads "Dentist at 2:30 PM today", then "Dentist in 45 minutes"
  (bright) from the lead time, at most 2 hours before. Earlier days read
  "Dentist tomorrow at 2:30 PM" or "Mom's birthday is Thursday". Banners never
  start during night mode; one that would is moved to the end of dark hours.
  When several calm banners apply they take turns every 10 seconds; a bright
  one always wins.

## The display page and API

- `GET /display` — the shelf screen, designed for 1280×800 (it scales with the
  screen). Everything it needs, including the Atkinson Hyperlegible font
  (`app/static/fonts/`, SIL Open Font License), is served from here; nothing
  is loaded from the internet.
  - `?now=2026-11-02T08:05` runs the page as if it were that time (a test
    clock; it keeps ticking from there).
  - `?kiosk=1` hides the mouse pointer.
- The page fetches the API every minute and keeps the last good copy in the
  browser. If the server can't be reached it keeps showing that copy, with an
  amber "Not updated since …" bar once it is older than the stale threshold.
  With no copy at all it says "Can't reach the calendar right now" — never
  "nothing scheduled". When the server has been updated, the page reloads
  itself.
- Night mode: during dark hours the page is black; a tap wakes it for the wake
  time and never presses anything underneath. (Switching the monitor's
  picture off comes with the Pi helper in Phase 6b.)
- `GET /api/v1/display[?now=…]` — today plus the Upcoming range plus 7 days:
  each day's events with labels already written ("2:30 PM", "day 2 of 4"),
  people and category, and `remind_at` (when the banner starts); the
  reminders showing now; the display settings. Repeating events are already
  expanded. Fields are only ever added. An unsupported version
  (`/api/v2/...`) answers 404 with `"error": "unsupported_api_version"`.
  **Other read-only clients** (v1.2.1; the N4MI Pocket Console) add
  `?client=<name>`: same answer, but the request doesn't count as the shelf
  for the Health page's "Schedule updated N minutes ago", so another reader
  can't hide a frozen shelf. Only the shelf itself calls without it.
- `POST /api/v1/reminders/{id}/done` and `/undo` — "I did it" and Undo from
  the display. 409 when there is nothing to tick or undo.
- Phase 4 additions (fields only added): each event carries `notes`,
  `repeat_text` and `changed`; the payload carries `people`, `categories` and
  up to 10 `quick_titles` for the Add form.

## Actions on the shelf (Phase 4)

- Tapping an entry in Today or Coming up opens its details (time, place,
  people, category, repeat, notes) with **Move**, **Delete** and **Close**. A
  panel left untouched for a minute closes by itself; night closes it too.
- **Move** keeps the event's length; an all-day event stays all-day and a
  multi-day one moves as a whole. **Delete** asks first. On a repeating event,
  both affect that date only; whole-series changes stay in the editor.
- **Add** is two steps: the title (a quick title, or the page's own keyboard),
  then day, time or all day, people and category. The reminder is the
  category's default. Events added this way are tagged "Added on the shelf" in
  the editor.
- Coming up scrolls, and goes back to the top after 30 seconds untouched.
- Changes need the server. When the schedule isn't current, Add, Move and
  Delete are dimmed with a plain message; nothing is queued for later.
- API (JSON bodies; errors `400 invalid` with `fields`, `404 not_found`):
  - `POST /api/v1/events` — `{title, date, time, all_day, people: [ids], category_id}`; one hour long.
  - `POST /api/v1/events/{id}/move` — `{occ, date, time}`; `occ` is the
    original date for one date of a repeating event, `null` otherwise.
  - `POST /api/v1/events/{id}/delete` — `{occ}`.

## Google import (Phase 5a)

- **Setting up:** in Google Calendar on a computer, Settings → the calendar
  under "Settings for my calendars" → Integrate calendar → copy **Secret
  address in iCal format**. Put it in Portainer as `CAL_SOURCE_1_URL` and
  update the stack. If it's ever exposed, use Reset beside it in Google and
  put the new one in Portainer. The address is never stored in the database,
  shown on a page or written to a log; errors name only what went wrong.
- **Import** (top menu): name the source and set the people and category used
  for "Add ticked with defaults", then **Fetch from Google**. Fetching runs
  only when pressed; nothing is polled.
- A fetch reads events from today to 12 months ahead (a repeating series comes
  in whole) and lists, for review: **New** (add ticked with defaults, review
  and add, or skip; skips are remembered), **Already here?** (a hand-entered
  event that looks the same: Link keeps your version and remembers the Google
  event), **Changed in Google** (Apply all, for events not edited here),
  **Changed in both places** (keep mine or use Google's), **No longer in
  Google** (delete here or keep), and the same event in two calendars. Nothing
  changes until you choose. People, category and reminder are never changed
  by an import.
- Each imported or linked event keeps a snapshot of Google's version as last
  accepted (`events.google_snapshot`), which is how a later fetch tells
  "changed in Google" from "edited here".
- Deleting an imported event (editor or shelf) marks it skipped, so the next
  fetch doesn't offer it again; restoring it from Recently deleted undoes that.
  **Import → Skipped Google events** can offer any skipped event again.
- Repeating events come in as a series, with Google's skipped and changed
  dates. Times are converted to local wall-clock time in `TZ`.
- Parsing uses the `icalendar` library.

## Not in Google, title rules and holidays (Phase 5b)

- **Not in Google** (Import → Not in Google): local events from today to 12
  months ahead that aren't tied to a Google event, as of the last fetch. **Add
  to Google** opens Google Calendar's new-event page already filled in (title,
  times with `ctz`, place, notes, and the repeat rule); you press Save in
  Google, then **Link** it at your next fetch. Skipped or changed dates of a
  series aren't carried over. **Not needed in Google** takes an event off the
  list (it can be put back). The calendar itself never writes to Google. The
  same link is on each local event's edit page.
- **Title rules** (Import → Change): a word in a new Google event's title (any
  capitals) sets its category and/or people, before the source's defaults,
  for "Add ticked with defaults" and "Review and add". Example: "birthday" →
  Birthday, for everyone. Events already imported aren't changed.
- **Holidays** (Settings → Holidays): US holidays calculated by the server
  (`app/holidays.py`; no internet needed): the federal holidays (ticked to
  begin with) plus Easter, Mother's and Father's Day, Halloween, the clock
  changes and others. Shown on the shelf like Info events, with nothing to
  tap; never events. The display API's days gain a `holidays` list.

## Health, Restart / Shut down and the title (Phase 6a)

- **Health button** on the shelf, beside the clock: OK (green), Check (amber),
  Alert (red), or Not set up (grey) until the Pi has reported. Colour always
  comes with a symbol and a word. Tapping it opens the Pi's vital signs in
  plain words, with **Restart** and **Shut down**, each confirmed with the
  acting button placed away from Cancel. When the display can't reach the
  server, the page itself shows Check after 5 minutes and Alert once the
  schedule is stale.
- **Settings → Health** in the editor: every reading, when it arrived, recent
  Restart / Shut down requests, the limits (temperature, free storage, no
  contact, clock), and the name shown as "Tell …" on the shelf.
- **Old readings (v0.6.1):** the Pi's readings count towards the button only
  for 2 minutes after they arrive (`health.FRESH_SECONDS`, about four missed
  reports). After that the temperature, power, storage and clock rows show
  **Old** in grey with the time they were sent ("As of 3:12 PM"), and only the
  "Pi check-in" row (amber after 5 minutes, red after 30) sets the level. So a
  report sent just before a power cut can't show as a live alert after the
  Pi starts again.
- **Title:** Settings → "Title in the top bar" (default "Family Calendar";
  empty hides it). The display API carries it as `title`.
- `POST /api/v1/device/report` — the Pi helper's readings (JSON: `temp_c`,
  `throttled`, `disk_free_pct`, `ssd_present`, `uptime_s`, `mem_avail_pct`,
  `epoch`, `overlay`, `helper_version`, `os`, `hdmi`; unknown or out-of-range
  values are ignored). The reply carries `config` (dark hours, wake time) and
  `command` (`restart`, `shutdown` or null), each command delivered once.
- `POST /api/v1/device/command` with `{"action": "restart" | "shutdown"}` —
  from the health panel. One request waits at a time and expires after 5
  minutes; 409 `not_set_up` until the Pi has reported.
- The display payload gains `health` (`level`, `label`, `head`, `sub`, `rows`,
  `versions`, `set_up`). The server notes when the real display last fetched
  the schedule (not test-clock requests).

## Coming up panel (v0.6.2)

- On the shelf, the **Coming up · See all** heading opens a panel of the next
  30 days, from tomorrow, by day (today stays in the Today panel). Holidays
  show as quiet lines; household reminders aren't listed. A multi-day event
  shows once, on its first day ("until Sun").
- **Load 30 more days** at the end adds 30 days at a time, up to 12 months
  ahead ("That's everything for the next 12 months").
- Tapping an item opens the usual details panel over the list (Move, Delete);
  Close comes back to the list, and a change refreshes it. The panel closes by
  itself after a minute untouched, and at dark hours.
- When the server can't be reached, the panel shows only the saved schedule
  (Upcoming range plus 7 days) with an amber note, and the button reads
  "Can't load more right now" — never "nothing more".
- `GET /api/v1/display/days?from=YYYY-MM-DD&days=N` (default 30; 1–366):
  `from`, `to`, `limit` (today + 365 days), `more`, and `days` in the same shape
  as the main schedule's. `from` must be today to the limit; the range is cut
  at the limit. Errors: 400 `bad_request`, `bad_from`, `bad_days`, `bad_now`;
  404 for another API version. Additive: `/api/v1/display` is unchanged, and
  these requests don't count as display contact on the Health page.

## Out of town (v1.1)

- An event can be marked **Out of town** ("Away from home" in the event
  form, and in the import review form). It is set once for the whole event or
  series; moving or deleting one date on the shelf leaves it alone, and the
  shelf's Add form never sets it. Migration 0008 adds `events.out_of_town`
  (0 for every existing event) and the `import_places` table.
- **On the shelf** an "Out of town" tag (outlined, square corners, a car icon,
  never colour alone) shows wherever the event appears: Today, Coming up, the
  See all panel, the details panel and the banner.
- **Reminder:** an out-of-town event that uses its category's reminder gets the
  longer of that reminder and **Out of town reminder, in days before**
  (Settings, default 5; 0 turns it off). A category with no reminder counts as
  shorter, except Info (other people's events), which stays as it is. A custom
  reminder, or "No reminder", always wins.
- **Import:** a new Google event's place decides it, in this order: an answer
  given before for that place (Settings → Places answered at import); no
  location → local; a town on the **Local towns** list named in the location
  as a whole word, any capitals → local; otherwise the review asks **Local or
  out of town?** and remembers the answer for that place (trimmed, single
  spaces, capitals ignored). "Add ticked with defaults" leaves an event
  waiting until its question is answered; "Review and add" fills the tick box
  from the answer, and for a new place the tick box becomes the answer. An
  import never changes the setting on an event already here, and Link keeps it.
  The local towns list starts with Grovetown, Evans, Augusta, Martinez and North
  Augusta (the builder's household); edit it in Settings.
- **API (additive):** each event in `/api/v1/display` and
  `/api/v1/display/days` gains `out_of_town` (true/false).

## Weather (v1.2)

Off unless configured: with none of the three weather variables set,
`/api/v1/display` carries `"weather": {"enabled": false}`.

- **Sources.** The current reading (temperature, feels-like, measured rain)
  and the NWS alerts come from Weather Sentinel's `GET /api/conditions`, which
  already tracks the county's alerts. The NWS API (`api.weather.gov`) supplies
  only the forecast and the sky word ("Partly cloudy"). The server fetches both
  in a background thread, started by a display request when data is due
  (Weather Sentinel every minute; the NWS every 30 minutes, 5 after a
  failure), so a slow source never delays the display. The Pi never fetches
  weather itself.
- **Age rules.** A reading more than 15 minutes old is not current
  (`now.current: false`): the display shows no temperature. Alerts are
  `"status": "unknown"`, never "none", when Weather Sentinel hasn't answered
  for 5 minutes, when its NWS check is failing, or while it runs a test
  simulation (simulated alerts are never shown). A forecast more than 6 hours
  old is not shown (`forecast.available: false`).
- **The line.** `now.temp_f`; `now.feels_f` only when it differs by 3° or
  more; `now.word`, which becomes "Raining (light/moderate/heavy)" when the
  Tempest measures rain; `now.icon` (sun, moon, partly, cloud, rain, storm,
  snow, fog); `alerts.dot` (`red` for warnings, `amber` for watches and
  advisories, none for informational statements) with `alerts.word`.
- **The panel.** `alerts.items[]` (event, `until_label`, `what`,
  `instruction`), and `forecast`: NWS's period name ("This Afternoon",
  "Tonight"), its text, the high or low, the highest chance of rain in the next
  6 hours and when, wind and gusts, and when NWS updated it.
- Times are local (`YYYY-MM-DDTHH:MM`) with ready-made labels ("1:59 PM"), so
  the display can apply the same age rules to its saved copy.
- **On the shelf (v1.2.0):** a line at the bottom of Today (alert dot and
  word, icon, temperature, sky word, feels-like, "Forecast ›"); when it is too
  long, feels-like goes first, then the sky word. Tapping it opens the weather
  panel: an alert on top if there is one, the reading, "No weather alerts
  right now" or "Couldn't check for weather alerts", NWS's forecast for the
  current period with high or low, rain in the next 6 hours and wind. The
  page applies the age rules to its saved copy as well, counting from when it
  last heard from the server: alerts become unknown after 5 minutes, the
  reading stops being current 15 minutes after it was measured, and the
  forecast is hidden after 6 hours.
- **Checking it:** `GET /api/v1/weather` returns the same field plus
  `diagnostics`: which variables are set (never their values), when each
  source last answered, and the last error ("timed out", "HTTP 503").

## Quiet-day weather, sunrise and sunset (v1.3)

- **Sunrise and sunset** are worked out on the server (`app/sun.py`, NOAA's
  solar calculator equations) from `CAL_WEATHER_LATLON`; no internet and no
  extra variable. Every day in `/api/v1/display` and `/api/v1/display/days`
  carries `sun`: `{"sunrise", "sunrise_label", "sunset", "sunset_label"}`
  (local `YYYY-MM-DDTHH:MM` and "7:16 AM"), or `null` when the location isn't
  set. Because each day carries its own times, the saved copy stays right for
  its whole window when the server can't be reached. Checked against
  published tables to within a minute.
- **On the shelf (v1.3.0):** on a day with nothing scheduled, the weather line
  gives way to a larger card under "Nothing scheduled today": the reading in
  large type, the top alert by name ("Severe Thunderstorm Warning until 3:15
  PM"), the forecast tiles (high, or "Low tonight"; rain in the next 6 hours;
  wind), and "Sunrise 7:16 AM · Sunset 5:24 PM", which becomes "Sunrise
  tomorrow 7:17 AM" after sunset. The age and alert rules are the line's. If a
  banner, the reminder strip or the amber bar leaves too little room, the card
  tightens, then drops the tiles (still in the panel). Tapping it opens the
  weather panel, which on every day now has one line for the next sunrise or
  sunset.

## Weather symbols (v1.4)

- A reminder to dress for the weather or take an umbrella, and to look at the
  forecast: grey chips with an icon and a word, on the quiet-day card and in
  the weather panel (not on the one-line weather of a busy day).
- **Rules** (constants at the top of `app/weather.py`): **Rain** when it is
  raining now or the chance in the next 6 hours is 70% or more; **Cold** when
  it feels like 40° or colder now, or the forecast period's high or low is 40°
  or colder; **Hot** when it feels like 90° or warmer now, or today's high is
  90° or more; **Windy** when the forecast wind reaches 20 mph or gusts 30 mph.
- **Data:** `weather.now.symbols` (`rain`, `cold`, `hot`, from the reading)
  and `weather.forecast.symbols` (`rain`, `cold`, `hot`, `windy`, from the
  forecast), both additive. The page shows a reading's symbols only while the
  reading is current, and a forecast's only while the forecast is shown, so
  old data never drives a symbol. Snow and ice have no symbol (rare, and
  visible from the window); NWS alerts still cover the serious cases.

## Quick titles and Recently deleted (editor)

- **Quick titles** (Settings → Quick titles): the one-tap titles on the
  shelf's Add form, each with an optional category. "Suggest from my events"
  lists titles used on two or more events.
- **Recently deleted** (Events page, or Settings): deleted events, and dates
  deleted from the shelf, can be restored for 3 days (at most the 20 most
  recent), then are removed for good. A date skipped on purpose in the editor
  isn't listed.

## Times

Times are stored as local wall-clock text (`2026-11-10T14:30`), not converted
to UTC, so a 2:30 PM appointment stays at 2:30 PM across daylight-saving
changes. All-day events store dates only, with an inclusive end date.

## Tests

Plain Python `unittest`, fictional data only. From the `server` folder:

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The same tests run in GitHub Actions before every image build, so a failing
test stops the image being published.

**Dates in tests:** anything that depends on "today" must use a date relative
to the real clock (for example `timeutil.now_local() + timedelta(days=7)`) or
pass a fixed test clock (`?now=` or a `now` argument). A fixed calendar date
works until that date passes, then fails the build: this happened three times
in November 2026.
