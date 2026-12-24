# User guide

How to use N4MI Calendar Display day to day.

- **Part 1, At the shelf:** for anyone in the house. Reading the screen and the few things you can do by touch.
- **Part 2, In the editor:** for whoever looks after the calendar. The browser pages, on a computer or a phone, where almost everything is set up.

If you're building one, start with [Building your own](building-your-own.md) instead. A printable one-page version of Part 1 is in [shelf-quick-guide.pdf](shelf-quick-guide.pdf).

*All names, events and places in the pictures are made up.*

---

## Part 1: At the shelf

![The shelf on a busy morning](images/shelf-home.png)

### Reading the screen

From top to bottom:

- **The banner** (top, when something is coming up) names the next thing to be ready for, for example "Dentist at 10:30 AM today". It turns bright when it's close: "Dentist in 45 minutes". Birthdays and other all-day events are announced a few days ahead ("Mom's birthday is Thursday"). When nothing is due, there's no banner.
- **Household reminders** sit under the banner, such as "Garbage cans to the curb". Each has an **I did it** button.
- **The date, the title, the clock and the health button.**
- **Today** (left) lists today's events in time order, with all-day events first. Each shows who it's for (coloured name pills) and what kind it is (a category with a coloured square). The colour always comes with a name, so you never need to tell colours apart. Finished events fold into one "Earlier today" line. An event happening soon is highlighted with "in 45 min".
- **Coming up** (right) shows the next two weeks, by day. Scroll it with a finger. It goes back to the top by itself after half a minute.
- **The weather line** (bottom of Today, if weather is set up): the temperature, the sky, and "feels like" when that's quite different.

Small labels you may see:

- **Out of town**, outlined with a car: the event is away from home.
- **Notes**: the event has notes. Tap it to read them.
- **Holiday**: a quiet line for a holiday. It has nothing to tap.
- An *Info* event (lighter, in italics) is something to know about, such as a relative's flight, rather than one of your own appointments.

### Tap an event for its details

Tap any event in Today or Coming up. A panel shows the day and time, the place, who it's for and any notes, with **Move**, **Delete** and **Close**. It closes by itself after a minute.

![Details of an event](images/shelf-details.png)

- **Move:** pick a new day (the next two weeks, or **Later…** for a month view) and a time (an hour, then :00, :15, :30 or :45). The event keeps its length. Then tap **Move it**.
- **Delete:** asks once more, with **Delete it** placed away from the first button, so a stray tap can't delete anything. A deleted event can be brought back from the editor for 3 days.
- On a **repeating** event, Move and Delete change **that date only**. The rest of the series is untouched.

### Add an event

Tap **+ Add** at the top of Today.

![Adding an event, step 1](images/shelf-add.png)

1. **What is it?** Tap one of the ready-made titles, or type with the large keys on the screen. Then tap **Next**.
2. **When and who:** pick the day, a time (or **All day**), at least one person and a category. **Save** lights up when everything needed is chosen. The panel says what's still missing.

The event appears straight away, marked "Added on the shelf" in the editor, so the place or notes can be added there later. Repeats, places and notes are set in the editor.

### See everything coming up

Tap **Coming up · See all** for the next 30 days, day by day. **Load 30 more days** reaches further, up to a year ahead. Tap an item for its details. **Close** comes back to the list.

![The See all panel](images/shelf-coming-up.png)

### Household reminders: "I did it"

When a reminder is done, tap **I did it**. You have a few seconds to tap **Undo** if it was a mistake. Some reminders disappear at the end of their day whether or not they were done, such as the garbage cans. Others stay until someone taps "I did it", such as changing a filter. A reminder that has waited since an earlier day says "Waiting since Thursday".

### A quiet day

When nothing is scheduled today, Today says so, names the next event, and shows a larger weather card. The card has the temperature, any weather alert by name, the forecast for the next few hours, and **sunrise and sunset** (after sunset, tomorrow's sunrise).

![A quiet day: the weather card](images/shelf-quiet-day.png)

The grey symbols are reminders to dress for the weather or take an umbrella:

| Symbol | Shows when |
| --- | --- |
| **Rain** (umbrella) | it's raining now, or rain is likely (70% or more) in the next 6 hours |
| **Cold** | it feels like 40° or colder, or the high or low is 40° or colder |
| **Hot** | it feels like 90° or warmer, or today's high is 90° or more |
| **Windy** | wind of 20 mph or more, or gusts of 30 mph or more |

They follow the forecast, so they will sometimes be wrong. They're also a reminder to tap for the full forecast.

### The weather panel

Tap the weather line, or the weather card, for the full picture. It shows any alert first, then the current reading, the same symbols, the National Weather Service forecast for the rest of today (or tonight), and the next sunrise or sunset.

![The weather panel](images/shelf-weather.png)

- A **red dot with "Warning"**, or an **amber dot with "Watch" or "Advisory"**, means the National Weather Service has issued an alert for the area. The panel says what it is and until when.
- **"Can't check alerts"** (a grey ?) means the calendar couldn't find out whether there are alerts right now. It does **not** mean "all clear". Phones and any weather alarm still give warnings.
- **"Weather not current"** means the last reading is too old to trust, so no temperature is shown.

### If something looks wrong

- **An amber bar at the bottom, "Not updated since 1:10 PM":** the display can't reach the calendar server. It keeps showing the last schedule it received, so recent changes may be missing. **Add**, **Move** and **Delete** are greyed out until it's back. It clears by itself.
- **"Can't reach the calendar right now":** the display has no saved schedule to show, usually just after a restart while the server is unavailable. It will appear as soon as the connection is back. The screen never says "Nothing scheduled" when the truth is that it can't reach the calendar.
- **The screen is black:** it's night (dark hours, 11 PM to 6 AM unless changed). Touch the screen to wake it for two minutes. The waking touch never presses anything.
- **The health button** (top right, beside the clock) is normally green **OK**. **Check** (amber) or **Alert** (red) means something needs attention: tap it to see which reading, and tell whoever looks after the calendar. **Restart** and **Shut down** are in this panel too, each with a confirming tap.

![The health panel](images/shelf-health.png)

---

## Part 2: In the editor

Open the calendar's address in any browser on the home network, for example `http://SERVER-ADDRESS:8087`. On a phone, use **Add to Home Screen** to get an app-like icon. The editor's **Tips** page (Settings → More) has short answers to the less obvious tasks. This part gives the overview.

![The editor on a phone](images/editor-phone.png)

The menu: **Events**, **Reminders**, **People**, **Categories**, **Import** and **Settings**.

### Events

**+ Add event** opens the form:

- **What**, **Who** (tick one or more people), **All day** or a time (**Starts** and **Ends**), **Repeats**, **Category**, and optionally **Where**, **Notes** and **Out of town**.
- **Reminder on the display:** use the category's usual reminder, choose no reminder, or set this event's own, in minutes, hours or days.
- A blank end time means one hour after the start. A timed event may end the next day.

![The event form](images/editor-event-form.png)

**Repeats** offers weekly (every week or every other week, on chosen days), monthly by weekday (for example 1st Tuesday, or 2nd to 5th Friday), monthly on a date, and yearly. An optional end date stops the series.

Opening one date of a repeating event gives three groups of choices:

- **Just this date:** **Change this date** (time, place, notes, or a different day), **Skip this date**, or **Put back as normal**.
- **This date and all later ones:** **Change from this date on** or **Delete from this date on**. Earlier dates keep their old details.
- **Every date:** **Edit the whole series** or **Delete the whole series**, past dates included.

The Events list shows the coming year by day. **Show the last 60 days** looks back. **Recently deleted** keeps anything deleted, here or on the shelf, for 3 days (the last 20 deletions), with **Restore**.

### Household reminders

**Reminders** → **Add reminder**: the text, when it shows (**Shows from**, the end of dark hours unless set), the pattern (or **Doesn't repeat** for a one-time reminder), and **If nobody does it that day**:

- take it off the display at the end of the day (for example, the garbage cans), or
- keep showing it until someone taps "I did it" (for example, a filter change). It never shows twice.

For a job that should be counted from the last time it was done, choose **A number of days after it's done** under **Repeats** and enter the days, such as 90 for a water filter. It stays on the shelf until someone taps "I did it", then comes back that many days later. If it's done late, the next one moves with it. If it was done early, before it showed, set the first date to the day it should next appear.

### People and categories

- **People:** names and colours. Anyone can be added at any time, such as a visiting relative. Someone can't be removed while events use them; the page says how many.
- **Categories:** name, colour, the usual reminder for timed events, and a separate reminder in days for all-day events (for example, Birthday: 2 days). The **Info** category, for other people's events, has no reminder unless an event sets one.

### Settings

- **Shelf display:** how many days **Coming up** shows, the **Title in the top bar**, and when to show "Not updated".
- **Night mode:** dark hours (**Dark from … until …**) and how long a touch wakes the screen.
- **Out of town:** how many days ahead an out-of-town event is reminded, the **Local towns** list, and the places answered at import.
- **Holidays:** a switch for all of them, and which ones to show.
- **Backup:** **Download a backup** saves a complete copy of the calendar to keep.
- **More:** **Tips**, **Quick titles** (the one-tap titles on the shelf's Add form; **Suggest from my events** helps pick them), **Recently deleted** and **Health** (every reading from the display, its limits, and **Who to tell when the button turns amber or red**).

### Importing from Google Calendar (optional)

Google is only ever read; nothing is written to it, and nothing reaches the calendar until it's reviewed.

1. **Import** → **Fetch from Google**.
2. **Review import:**
   - **New:** tick events and **Add ticked with defaults**, or **Review and add** to adjust one first, or **Skip** (remembered).
   - **Already here?:** for events entered by hand that are also in Google. **Link** ties them together; **Not the same** keeps both.
   - **Changed in Google:** **Apply**, or **Keep mine**. People, category and reminder set here are never overwritten.
   - **No longer in Google:** **Delete here** or **Keep**. Nothing is deleted on its own.
   - **Local or out of town?:** asked once for a new place, then remembered.
3. **Not in Google** lists events that exist only here, as of the last fetch, each with an **Add to Google** link that opens Google Calendar pre-filled. Press Save there yourself. **Not needed in Google** takes an item off the list.

Title rules on the import source page can set the category and people from a word in the title, for example "birthday" → Birthday, for everyone.

### Keeping it healthy

- The display's health button is described in Part 1. The editor's **Health** page (Settings → More) shows every reading, its limits, and recent Restart and Shut down requests.
- **Download a backup** now and then, as well as the server's own nightly backup.
