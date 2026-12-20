"""Offline rules, availability and integration checks for the three discovery feeds."""
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import date, timedelta
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

from outputs import discovery as feeds, personalization, recent_movies as movies


TODAY = date(2026, 1, 12)


def film(mid, days=400, **fields):
    return {"id": mid, "title": f"Movie {mid}", "release_date": str(TODAY - timedelta(days=days)),
            "original_language": "ta", "vote_count": 100, "vote_average": 8.1,
            "genre_ids": [35], **fields}


class FeedTests(unittest.TestCase):
    def test_chart_positions_survive_filtering_duplicates_and_page_boundaries(self):
        rows = [None, film(2, -1), film(3, adult=True), film(4), film(4), film(5, video=True),
                film(6, release_date="1999-12-31"), film(7, media_type="tv"), film(8)]
        with patch.object(feeds, "fetch_page", return_value=(rows, 2)) as get:
            result = feeds.page.__wrapped__(feeds.TRENDING, "", "", 2, TODAY, "")
        get.assert_called_once_with("trending/movie/week", {"page": 2}, "")
        self.assertEqual([(m["id"], m["chart_position"]) for m in result], [(4, 24), (8, 29)])
        self.assertNotIn("chart_position", rows[3])

    def test_exact_release_cutoff_across_new_year(self):
        rows = [film(1, 0), film(2, 89), film(3, 90), film(4, -1), film(5, 2, original_language="hi")]
        with patch.object(feeds, "fetch_page", return_value=(rows, 1)) as get:
            result = feeds.page.__wrapped__(feeds.NEW, "", "ta", 1, TODAY, "")
        self.assertEqual([f["id"] for f in result], [1, 2])
        params = get.call_args.args[1]
        self.assertEqual(params["primary_release_date.gte"], "2025-10-15")
        self.assertEqual(params["primary_release_date.lte"], str(TODAY))
        self.assertEqual(params["with_original_language"], "ta")
        self.assertNotIn("with_origin_country", params)

    def test_hidden_gems_require_an_older_film_and_a_credible_vote_count(self):
        rows = [film(1, 365, vote_count=50, vote_average=7), film(2, vote_count=500),
                film(3, 364), film(4, vote_count=49), film(5, vote_count=501),
                film(6, vote_average=6.99), film(7, vote_average=11),
                film(8, vote_count="200"), film(9, genre_ids=[10402]),
                film(10, vote_average=float("nan")), film(11, genre_ids=[18, 10402])]
        with patch.object(feeds, "fetch_page", return_value=(rows, 1)) as get:
            result = feeds.page.__wrapped__(feeds.GEMS, "IN", "", 1, TODAY, "")
        self.assertEqual([m["id"] for m in result], [1, 2, 11])
        self.assertTrue(all(m["origin_country"] == ["IN"] for m in result))
        self.assertEqual(get.call_args.args[1]["with_origin_country"], "IN")
        self.assertEqual(feeds.window(feeds.GEMS, date(2024, 2, 29))[1], "2023-02-28")

    def test_order_and_duplicates_across_markets_and_chart_pages(self):
        def source(section, country, lang, number, *args):
            if section == feeds.TRENDING:
                return [film(number), film(number + 1)]
            mid = {"IN": 10, "US": 20, "JP": 30}[country]
            return [film(mid, mid), film(42, 1)]

        with patch.object(feeds, "page", side_effect=source), ThreadPoolExecutor(3) as pool:
            results, failed = feeds.finish(feeds.start(pool, feeds.SECTIONS, TODAY, ""))
        self.assertFalse(failed)
        self.assertEqual([m["id"] for m in results[feeds.TRENDING]], [1, 2, 3])
        self.assertEqual([m["id"] for m in results[feeds.GEMS]], [10, 30, 20, 42])
        self.assertEqual([m["id"] for m in results[feeds.NEW]], [42, 10, 20, 30])

    def test_unavailable_and_slow_sources_leave_other_sections_usable(self):
        ok, bad, slow = Future(), Future(), Future()
        ok.set_result([film(1)])
        bad.set_exception(requests.Timeout())
        results, failed = feeds.finish({feeds.NEW: [ok, bad], feeds.GEMS: [slow]}, timeout=0)
        self.assertEqual(failed, [feeds.NEW, feeds.GEMS])
        self.assertEqual(results, {feeds.NEW: [film(1)], feeds.GEMS: []})
        self.assertTrue(slow.cancelled())


class FeedViewTests(unittest.TestCase):
    def setUp(self):
        def feed(name, country, language, number, *args):
            if name == feeds.TRENDING:
                return [film(1, chart_position=1), film(2, chart_position=2),
                        film(3, original_language="sv", chart_position=3)]
            if name == feeds.NEW:
                return [film(5, 2), film(6, 1), film(1, 3)]
            return [film(7, genre_ids=[18]), film(8)]

        for ctx in (patch.dict(os.environ, TMDB_READ_TOKEN="offline-fixture"),
                    patch.dict(sys.modules, discovery=feeds, personalization=personalization,
                               recent_movies=movies),
                    patch.object(movies, "discover", return_value=([film(1), film(4)], 1)),
                    patch.object(feeds, "page", side_effect=feed)):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "outputs/app.py"),
                                    default_timeout=15).run()
        self.assertFalse(self.app.exception)
        self.state = self.app.session_state

    def explore(self, name, language=""):
        self.state["view"] = "explore"
        self.state["filters"] = {"collection": name, "language": language, "year": "", "sort": "For you"}
        self.app.run()
        self.assertFalse(self.app.exception)
        return self.state["catalog"]

    def test_home_previews_de_duplicate_and_all_surprises_are_openable(self):
        catalog = self.state["catalog"]
        shelves = {row["title"]: row["items"] for row in catalog["shelves"]}
        self.assertEqual(shelves[feeds.TRENDING], [1, 2, 3])
        self.assertEqual(shelves[feeds.GEMS], [7, 8])
        self.assertEqual(shelves[feeds.NEW], [6, 5])
        ids = [mid for group in shelves.values() for mid in group]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertTrue(set(catalog["finder"]["pool"]).issubset(self.state["catalog_movies"]))

    def test_watched_rated_and_language_filters(self):
        self.state["lists"] = {2: {"movie": film(2), "list": "watched", "added": 1},
                               5: {"movie": film(5), "list": "watchlist", "added": 2}}
        self.state["ratings"] = {1: {"movie": film(1), "stars": 4}}
        chart = self.explore(feeds.TRENDING)
        self.assertEqual(chart["items"], [3])
        self.assertIn("sv", chart["languages"])
        self.assertEqual(self.explore(feeds.TRENDING, "sv")["items"], [3])
        self.assertEqual(self.explore(feeds.TRENDING, "ta")["items"], [])
        self.assertEqual(self.explore(feeds.NEW)["items"], [6, 5])

    def test_taste_reorders_only_gems_and_does_not_insert_unrelated_films(self):
        self.state["ratings"] = {4: {"movie": film(4), "stars": 5, "related": [film(77)]}}
        self.assertEqual(self.explore(feeds.GEMS)["items"], [8, 7])
        self.assertEqual(self.explore(feeds.TRENDING)["items"], [1, 2, 3])
        self.assertEqual(self.explore(feeds.NEW)["items"], [6, 5, 1])

    def test_discovery_requests_skip_focused_mood_and_saved_list_views(self):
        with patch.object(feeds, "start", side_effect=AssertionError("unneeded call")) as start:
            self.state["finder"] = movies.finder_settings("laugh", "ta")
            self.app.run()
            self.assertFalse(self.app.exception)
            self.state["view"] = "watchlist"
            self.app.run()
            self.assertFalse(self.app.exception)
            start.assert_not_called()
