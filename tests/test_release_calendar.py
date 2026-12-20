"""Offline tests for regional, future-only discovery and its separation from ratings."""
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

from outputs import (discovery, movie_finder, movie_night, personalization, recent_movies as tm,
                     release_calendar as cal, streaming, taste_match)


TODAY = date(2027, 12, 31)
JAN = date(2028, 1, 1)
PARAMS = cal.settings({"language": "ta"}, TODAY)


def movie(mid, **changes):
    return dict({"id": mid, "title": f"Film {mid}", "release_date": JAN.isoformat(),
                 "original_language": "ta", "genre_ids": [28], "vote_average": 8,
                 "vote_count": 100, "popularity": mid}, **changes)


class CalendarTests(unittest.TestCase):
    def test_export_only_accepts_events_from_verified_batch(self):
        event = {"id": 1, "date": "2028-02-29", "format": "Cinema"}
        batch = {"events": [event]}
        self.assertIs(cal.selected_event(batch, dict(event, title="tampered")), event)
        for raw in [dict(event, id=True), dict(event, id=2), dict(event, format="Digital"),
                    dict(event, date="2028-03-01"), {}]:
            self.assertIsNone(cal.selected_event(batch, raw))

    def test_export_all_day_bounds_uid_and_datetime(self):
        event = {"id": 1, "date": "2028-02-29", "format": "Cinema"}
        name, payload = cal.calendar_file("Film", event, "IN")
        self.assertEqual(name, "double-feature-1-IN-2028-02-29-cinema.ics")
        self.assertTrue(payload.startswith(b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"))
        self.assertTrue(payload.endswith(b"END:VEVENT\r\nEND:VCALENDAR\r\n"))
        self.assertRegex(payload, rb"DTSTAMP:\d{8}T\d{6}Z\r\n")
        self.assertIn(b"DTSTART;VALUE=DATE:20280229\r\nDTEND;VALUE=DATE:20280301\r\n", payload)
        self.assertIn("SUMMARY:Film · Cinema (India)", payload.decode())
        for different, market in [(dict(event, format="Digital"), "IN"), (event, "JP")]:
            other_name, other = cal.calendar_file("Film", different, market)
            self.assertNotEqual(name, other_name)
            self.assertNotEqual(payload.split(b"UID:")[1].splitlines()[0],
                                other.split(b"UID:")[1].splitlines()[0])

    def test_export_multilingual_folding_and_injection_safety(self):
        title = "🎥 தமிழ் 映画 " * 11 + "A,B;\\C\r\nBEGIN:VEVENT"
        _, data = cal.calendar_file(title, {"id": 8, "date": "2028-12-31", "format": "Cinema"}, "JP")
        self.assertEqual(data.split(b"\r\n").count(b"BEGIN:VEVENT"), 1)
        self.assertIn(b"DTEND;VALUE=DATE:20290101", data)
        for line in data.split(b"\r\n"):
            self.assertLessEqual(len(line), 75)
            line.decode("utf-8")
        self.assertIn(r"A\,B\;\\C\nBEGIN:VEVENT", data.decode().replace("\r\n ", ""))

    def test_validate_market_language_format_and_horizon(self):
        for code in cal.REGIONS:
            self.assertIsInstance(cal.local_day(code), date)
        self.assertEqual(cal.settings({}, TODAY), dict(PARAMS, language=""))
        for raw in ([], None, {"month": "2027-11"}, {"month": "2028-07"}, {"format": "rent"},
                    {"market": "xx"}, {"language": "unknown"}, {"language": ["ta"]}, {"market": {}}):
            self.assertIsNone(cal.settings(raw, TODAY))
        self.assertEqual(cal.months(TODAY)[-1], "2028-06")
        self.assertEqual(cal.settings({"market": "JP", "language": "ja", "month": "2028-06"},
                                      TODAY)["month"], "2028-06")

    def test_next_thirty_excludes_today_and_month_includes_today_and_leap_day(self):
        self.assertEqual(cal.period(TODAY, ""), (JAN, date(2028, 1, 30)))
        self.assertEqual(cal.period(TODAY, "2027-12"), (TODAY, TODAY))
        self.assertEqual(cal.period(TODAY, "2028-02"), (date(2028, 2, 1), date(2028, 2, 29)))

    def test_discover_query_and_catalog_boundary(self):
        rows = [movie(1), movie(2, original_language="en"), movie(3, adult=True),
                movie(4, release_date="1999-10-01"), movie(5, video=True)]
        with patch.object(tm, "fetch_page", return_value=(rows, 7)) as fetch:
            films, pages = cal.discover.__wrapped__("IN", "ta", "cinema", JAN, JAN, 2, "fixture")
        self.assertEqual([m["id"] for m in films], [1])
        self.assertEqual(tm.filtered(rows, TODAY), {})
        self.assertEqual(pages, 7)
        endpoint, opts, _ = fetch.call_args.args
        self.assertEqual(endpoint, "discover/movie")
        self.assertEqual((opts["region"], opts["with_release_type"], opts["with_original_language"],
                          opts["release_date.gte"], opts["release_date.lte"], opts["page"]),
                         ("IN", "2|3", "ta", JAN.isoformat(), JAN.isoformat(), 2))

    def test_validate_and_deduplicate_official_dates(self):
        record = {"type": 3, "release_date": "2028-01-01T00:00:00.000Z"}
        rows = [record, record, dict(record, type=1), dict(record, type=5), dict(record, type=6),
                dict(record, type=True), dict(record, release_date="2028-13-31"),
                dict(record, release_date="2028-01-01-invalid"), None]
        payload = {"id": 9, "results": [{"iso_3166_1": "US", "release_dates": rows}]}
        with patch.object(tm, "fetch_json", return_value=payload) as fetch:
            self.assertEqual(cal.dates.__wrapped__(9, "fixture"), [("US", JAN, 3)])
            fetch.assert_called_once_with("movie/9/release_dates", {}, "fixture")
            with self.assertRaises(requests.RequestException):
                cal.dates.__wrapped__(8, "fixture")

    def test_only_local_dates_merge_wide_and_limited_but_keep_digital(self):
        rows = [("IN", TODAY, 3), ("IN", JAN, 2), ("IN", JAN, 3), ("IN", JAN, 4),
                ("JP", JAN, 4), ("US", JAN, 2), ("IN", JAN+timedelta(days=1), 3)]
        self.assertEqual(cal.schedule(rows, PARAMS, JAN, JAN),
                         [(JAN.isoformat(), "Cinema"), (JAN.isoformat(), "Digital")])
        self.assertEqual(cal.schedule(rows, dict(PARAMS, format="digital"), JAN, JAN),
                         [(JAN.isoformat(), "Digital")])
        self.assertEqual(cal.schedule(rows, dict(PARAMS, format="cinema", market="US"), JAN, JAN),
                         [(JAN.isoformat(), "Limited cinema")])
        self.assertEqual(cal.schedule(rows, dict(PARAMS, format="cinema", market="JP"), JAN, JAN), [])

    def test_paging_retries_and_sorting_preserve_confirmed_releases(self):
        def records(mid, _):
            if mid == 3:
                return [("US", JAN, 3)]
            if mid == 2:
                raise requests.Timeout()
            return [("IN", JAN if mid == 1 else JAN + timedelta(days=1), 3)]
        pages = [([movie(1), movie(2)], 3), ([movie(1), movie(3)], 3), ([movie(4)], 3)]
        with (ThreadPoolExecutor(2) as pool, patch.object(cal, "discover", side_effect=pages) as fetch,
              patch.object(cal, "dates", side_effect=records) as check):
            first = cal.load(PARAMS, "", pool, day=TODAY)
            self.assertEqual((first["next"], first["skipped"], set(first["films"])), (3, 1, {1}))
            self.assertEqual(check.call_count, 3)
            more = cal.load(PARAMS, "", pool, first, day=TODAY)
            self.assertEqual((more["next"], more["skipped"], set(more["films"])), (0, 1, {1, 4}))
            check.side_effect = None
            check.return_value = [("IN", JAN, 3)]
            fixed = cal.load(PARAMS, "", pool, more, day=TODAY, retry=True)
            self.assertEqual([e["id"] for e in fixed["events"]], [2, 1, 4])
            self.assertEqual((fixed["skipped"], check.call_count, fetch.call_count), (0, 5, 3))
            self.assertEqual(set(first["films"]), {1})

    def test_discovery_failure_can_resume_and_stale_month_rolls_over(self):
        params = dict(PARAMS, month="2027-12")
        with (ThreadPoolExecutor(1) as pool, patch.object(cal, "discover",
              side_effect=[requests.Timeout(), ([movie(1)], 1), ([], 1)]) as fetch,
              patch.object(cal, "dates", return_value=[("IN", TODAY, 3)])):
            batch = cal.load(params, "", pool, day=TODAY)
            self.assertTrue(batch["failed"])
            self.assertEqual(batch["next"], 1)
            batch = cal.load(params, "", pool, batch, day=TODAY)
            self.assertFalse(batch["failed"])
            self.assertEqual(set(batch["films"]), {1})
            batch = cal.load(params, "", pool, batch, day=JAN)
            self.assertEqual(batch["params"]["month"], "2028-01")
            self.assertFalse(batch["events"])
            self.assertEqual(fetch.call_count, 3)

    def test_slow_lookups_never_fall_back_to_a_worldwide_date(self):
        with (ThreadPoolExecutor(1) as pool, patch.object(cal, "discover", return_value=([movie(1)], 1)),
              patch.object(cal, "dates", return_value=[("IN", JAN, 3)]),
              patch.object(cal, "wait", side_effect=lambda jobs, timeout: (set(), set(jobs))) as deadline):
            data = cal.load(PARAMS, "", pool, day=TODAY)
            self.assertEqual((data["events"], data["skipped"]), ([], 1))
            self.assertLessEqual(deadline.call_args.kwargs["timeout"], 10)

    def test_app_never_mixes_calendar_into_home_ratings_or_ott(self):
        tomorrow = cal.local_day("IN") + timedelta(days=1)
        with (patch.dict(os.environ, TMDB_READ_TOKEN="fixture"),
              patch.dict(sys.modules, movie_night=movie_night, movie_finder=movie_finder,
                         discovery=discovery, personalization=personalization, recent_movies=tm,
                         release_calendar=cal, streaming=streaming, taste_match=taste_match),
              patch.object(discovery, "page", return_value=[]),
              patch.object(tm, "discover", return_value=([], 1)),
              patch.object(tm, "watch_providers") as offers,
              patch.object(cal, "discover", return_value=([movie(1), movie(2)], 1)) as fetch,
              patch.object(cal, "dates", side_effect=lambda i, _: [("IN" if i == 1 else "US", tomorrow, 3)])):
            path = Path(__file__).resolve().parents[1] / "outputs/app.py"
            app = AppTest.from_file(str(path), default_timeout=14).run()
            self.assertFalse(app.exception)
            state = app.session_state
            self.assertIsNone(state["catalog"]["schedule"])
            fetch.assert_not_called()
            state["view"] = "upcoming"
            state["calendar_params"] = cal.settings({})
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(state["catalog"]["items"], [])
            schedule = state["catalog"]["schedule"]
            self.assertNotIn("unverified", schedule)
            self.assertNotIn("films", schedule)
            self.assertEqual(schedule["events"], [{"id": 1, "date": tomorrow.isoformat(), "format": "Cinema"}])
            self.assertEqual(set(state["visible"]), {1})
            self.assertEqual((state["ratings"], state["lists"]), ({}, {}))
            state["export_event"] = ("Film 1", schedule["events"][0], "IN")
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.get("download_button")), 1)
            self.assertNotIn("export_event", state)
            state["film_path"] = [state["visible"][1]]
            with patch.object(tm, "film_details", side_effect=requests.Timeout()):
                app.run()
            self.assertFalse(app.exception)
            offers.assert_not_called()
            fetch.assert_called_once()
