"""Regional releases for the calendar only. Never use these records in the playable catalog."""
from calendar import monthrange
from concurrent.futures import wait
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
import streamlit as st

if __package__:
    from . import recent_movies as tm
else:
    import recent_movies as tm


REGIONS = {"IN": "India", "JP": "Japan", "US": "United States"}
ZONES = {"IN": "Asia/Kolkata", "JP": "Asia/Tokyo", "US": "America/New_York"}
TYPES = {2: "Limited cinema", 3: "Cinema", 4: "Digital"}
FORMATS = {"all": (2, 3, 4), "cinema": (2, 3), "digital": (4,)}
BATCH = 2


def local_day(market):
    return datetime.now(ZoneInfo(ZONES[market])).date()


def selected_event(batch, action):
    """Use the server record only. Never accept a title, URL or file from a viewer."""
    if not batch or type(action.get("id")) is not int:
        return None
    request = {key: action.get(key) for key in ("id", "date", "format")}
    return next((item for item in batch["events"] if item == request), None)


def _fold(line):
    """Fold iCalendar lines at 75 octets without splitting UTF-8 characters."""
    result = bytearray()
    size = 0
    for char in line:
        encoded = char.encode("utf-8")
        if size + len(encoded) > 75:
            result.extend(b"\r\n ")
            size = 1
        result.extend(encoded)
        size += len(encoded)
    return bytes(result)


def calendar_file(title, event, market):
    day = date.fromisoformat(event["date"])
    tag = event["format"].lower().replace(" ", "-")
    name = f"double-feature-{event['id']}-{market}-{day}-{tag}.ics"
    title = title.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    title = "\\n".join(title.splitlines())
    title = "".join(c if c.isprintable() else " " for c in title)
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Double Feature//Movie Releases//EN",
        "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
        f"UID:{event['id']}-{market}-{day:%Y%m%d}-{tag}@double-feature-sahil.streamlit.app",
        f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{title} · {event['format']} ({REGIONS[market]})",
        "DESCRIPTION:Double Feature · Release date from TMDB. Dates can change. This event won’t update automatically.",
        f"URL:https://www.themoviedb.org/movie/{event['id']}",
        "TRANSP:TRANSPARENT", "END:VEVENT", "END:VCALENDAR", "",
    ]
    return name, b"\r\n".join(map(_fold, lines))


def months(today):
    first = today.year * 12 + today.month - 1
    return [date(n // 12, n % 12 + 1, 1).isoformat()[:7] for n in range(first, first + 7)]


def settings(raw, day=None):
    if not isinstance(raw, dict):
        return None
    market = raw.get("market", "IN")
    language = raw.get("language", "")
    kind = raw.get("format", "all")
    month = raw.get("month", "")
    if (not all(isinstance(i, str) for i in (market, language, kind, month))
            or market not in REGIONS or language not in tm.LANGUAGES or kind not in FORMATS
            or month not in ["", *months(day or local_day(market))]):
        return None
    return dict(market=market, language=language, format=kind, month=month)


def period(today, month):
    if not month:
        return today + timedelta(days=1), today + timedelta(days=30)
    first = date.fromisoformat(month + "-01")
    return max(first, today), first.replace(day=monthrange(first.year, first.month)[1])


@st.cache_data(ttl=3600, max_entries=512, show_spinner=False)
def discover(market, language, kind, start, end, page, _token):
    params = {"region": market, "release_date.gte": start.isoformat(), "release_date.lte": end.isoformat(),
              "primary_release_date.gte": f"{tm.FIRST_YEAR}-01-01", "sort_by": "popularity.desc",
              "include_video": "false", "with_release_type": "|".join(map(str, FORMATS[kind])), "page": page}
    if language:
        params["with_original_language"] = language
    rows, pages = tm.fetch_page("discover/movie", params, _token)
    # Discover can return a worldwide date. Use it for catalog eligibility only.
    return list(tm.filtered(rows[:20], date.max, language=language).values()), pages


@st.cache_data(ttl=3600, max_entries=4096, show_spinner=False)
def dates(mid, _token):
    payload = tm.fetch_json(f"movie/{mid}/release_dates", {}, _token)
    if type(payload.get("id")) is not int or payload["id"] != mid or not isinstance(payload.get("results"), list):
        raise requests.RequestException("Invalid release record")
    result = set()
    for group in payload["results"]:
        if not isinstance(group, dict):
            continue
        market = group.get("iso_3166_1")
        if not isinstance(market, str) or market not in REGIONS:
            continue
        entries = group.get("release_dates")
        if not isinstance(entries, list):
            raise requests.RequestException("Incomplete release record")
        for row in entries:
            if not isinstance(row, dict) or type(row.get("type")) is not int or row["type"] not in TYPES:
                continue
            stamp = row.get("release_date")
            if not isinstance(stamp, str) or len(stamp) < 10:
                continue
            try:
                # These are local calendar dates encoded at midnight, not screening times.
                day = date.fromisoformat(stamp[:10])
                if len(stamp) > 10:
                    if stamp[10] != "T":
                        continue
                    datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError:
                continue
            result.add((market, day, row["type"]))
    return sorted(result)


def schedule(records, params, start, end):
    events = {}
    for market, day, kind in records:
        if (market != params["market"] or kind not in FORMATS[params["format"]]
                or not start <= day <= end):
            continue
        # Merge a limited and wide opening on the same day, keeping digital separate.
        key = (day, kind == 4)
        events[key] = max(kind, events.get(key, 0))
    return [(day.isoformat(), TYPES[kind]) for (day, _), kind in sorted(events.items())]


def load(params, token, pool, previous=None, *, day=None, retry=False):
    """Look up a bounded batch. Reuse previously verified dates when loading more."""
    today = day or local_day(params["market"])
    if params["month"] and params["month"] not in months(today):
        params = dict(params, month=months(today)[0])
    start, end = period(today, params["month"])
    if previous and (previous["params"] != params or previous["today"] != today.isoformat()):
        previous = None
    movies = dict(previous["films"]) if previous else {}
    events = list(previous["events"]) if previous else []
    unverified = dict(previous["unverified"]) if previous else {}
    start_page = previous["next"] if previous else 1
    cursor = start_page
    pending_movies = {}
    failed = bool(previous and previous["failed"] and retry)
    if retry and previous:
        # Keep already verified titles from every page. Retry one bounded batch only.
        for mid, item in list(unverified.items())[:20*BATCH]:
            pending_movies[mid] = (item, pool.submit(dates, mid, token))
    elif cursor:
        for page in range(start_page, start_page+BATCH):
            try:
                rows, total = discover(params["market"], params["language"], params["format"],
                                       start, end, page, token)
            except requests.RequestException:
                failed = True
                break
            for item in rows:
                mid = item["id"]
                if mid not in movies and mid not in pending_movies and mid not in unverified:
                    pending_movies[mid] = (item, pool.submit(dates, mid, token))
            cursor = page + 1 if page < total else 0
            if not cursor:
                break
    if pending_movies:
        ready, pending = wait([v[1] for v in pending_movies.values()], timeout=10)
        for task in pending:
            task.cancel()
        for mid, (item, task) in pending_movies.items():
            if task not in ready:
                unverified[mid] = item
                continue
            try:
                verified = schedule(task.result(), params, start, end)
            except requests.RequestException:
                unverified[mid] = item
                continue
            unverified.pop(mid, None)
            if verified:
                movies[mid] = item
                events.extend({"id": mid, "date": stamp, "format": label} for stamp, label in verified)
    events.sort(key=lambda e: (e["date"], -movies[e["id"]]["popularity"], e["id"], e["format"]))
    return {"params": params, "today": today.isoformat(), "start": start.isoformat(), "end": end.isoformat(),
            "months": months(today), "regions": REGIONS, "events": events, "films": movies,
            "next": cursor, "failed": failed, "skipped": len(unverified), "unverified": unverified}
