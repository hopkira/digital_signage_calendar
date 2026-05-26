#!/usr/bin/env python3
import html
import os
import time
import requests

from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo

from icalendar import Calendar
import recurring_ical_events


ICS_URL_FILE = "ical_urls.txt"
OUTPUT_FILE = "index.html"
REFRESH_SECONDS = 300
DAYS_AHEAD = 21
TZ = ZoneInfo("Europe/London")


def load_ics_urls():
    with open(ICS_URL_FILE, "r", encoding="utf-8") as f:
        return [
            line.strip()
            for line in f.readlines()
            if line.strip() and not line.strip().startswith("#")
        ]


def fetch_calendars():
    calendars = []

    for url in load_ics_urls():
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        calendars.append(Calendar.from_ical(response.content))

    return calendars


def normalise_dt(value):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=TZ)
        return value.astimezone(TZ)

    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=TZ)

    return None


def expand_events(cal):
    now = datetime.now(TZ)
    end = now + timedelta(days=DAYS_AHEAD)

    raw_events = recurring_ical_events.of(cal).between(now, end)

    events = []

    for component in raw_events:
        summary = str(component.get("summary", "Busy"))
        location = str(component.get("location", ""))

        dtstart = component.get("dtstart").dt
        start = normalise_dt(dtstart)

        is_all_day = not isinstance(dtstart, datetime)

        if start:
            events.append({
                "start": start,
                "summary": summary,
                "location": location,
                "all_day": is_all_day,
            })

    return sorted(events, key=lambda e: e["start"])


def build_html(events):
    grouped = {}

    for event in events:
        day = event["start"].date()
        grouped.setdefault(day, []).append(event)

    sections = ""

    for day in sorted(grouped):
        sections += f"""
        <section class="day">
          <h2>{day.strftime('%A %-d %B')}</h2>
        """

        for event in grouped[day]:
            time_text = "All day" if event["all_day"] else event["start"].strftime("%H:%M")
            title = html.escape(event["summary"])
            location = html.escape(event["location"])

            sections += f"""
            <div class="event">
              <div class="time">{time_text}</div>
              <div class="details">
                <div class="title">{title}</div>
                <div class="location">{location}</div>
              </div>
            </div>
            """

        sections += "</section>"

    if not sections:
        sections = '<div class="empty">No events in the next three weeks.</div>'

    updated = datetime.now(TZ).strftime("%H:%M")

    return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="300">
  <title>My Calendar</title>
  <style>
    body {{
      margin: 0;
      width: 1080px;
      height: 1920px;
      background: #161616;
      color: #f4f4f4;
      font-family: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
      overflow: hidden;
    }}

    header {{
      padding: 52px 58px 34px;
      border-bottom: 5px solid #0f62fe;
    }}

    h1 {{
      margin: 0;
      font-size: 76px;
      font-weight: 400;
    }}

    .subtitle {{
      margin-top: 14px;
      color: #c6c6c6;
      font-size: 28px;
    }}

    main {{
      padding: 34px 58px;
    }}

    .day {{
      margin-bottom: 34px;
    }}

    h2 {{
      color: #c6c6c6;
      font-size: 30px;
      font-weight: 400;
      margin: 0 0 14px;
    }}

    .event {{
      display: grid;
      grid-template-columns: 145px 1fr;
      background: #262626;
      border-left: 8px solid #0f62fe;
      margin-bottom: 10px;
      min-height: 96px;
    }}

    .time {{
      padding: 24px 18px;
      font-size: 32px;
      background: #393939;
    }}

    .details {{
      padding: 20px 24px;
      border-bottom: 1px solid #525252;
    }}

    .title {{
      font-size: 34px;
      line-height: 1.2;
    }}

    .location {{
      margin-top: 8px;
      font-size: 24px;
      color: #c6c6c6;
    }}

    .empty {{
      font-size: 42px;
      color: #c6c6c6;
      margin-top: 160px;
    }}
  </style>
</head>
<body>
  <header>
    <h1>Calendar</h1>
    <div class="subtitle">Next three weeks · updated {updated}</div>
  </header>
  <main>
    {sections}
  </main>
</body>
</html>
"""

def write_calendar():
    all_events = []

    for cal in fetch_calendars():
        all_events.extend(expand_events(cal))

    all_events = sorted(all_events, key=lambda e: e["start"])

    page = build_html(all_events)

    tmp = OUTPUT_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(page)

    os.replace(tmp, OUTPUT_FILE)

    print(f"Updated {OUTPUT_FILE} with {len(all_events)} events")


def main():
    while True:
        try:
            write_calendar()
        except Exception as e:
            print(f"Calendar update failed: {e}")

        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()

