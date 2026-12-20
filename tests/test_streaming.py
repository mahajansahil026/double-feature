"""Offline checks for India-only subscription discovery and watchlist filtering."""
import os
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

from outputs import (discovery, movie_finder, movie_night, personalization, recent_movies as tm,
                     streaming as ott, taste_match)


TODAY = date(2026, 1, 1)


def movie(mid, lang="ta", tags=(28, 35), **changes):
    return dict({"id": mid, "title": f"Film {mid}", "release_date": "2023-01-03",
                 "original_language": lang, "genre_ids": list(tags), "vote_average": 8,
                 "vote_count": 100}, **changes)


def offer(pid):
    return {"provider_id": pid, "provider_name": f"Service {pid}"}


def listing(mid, *providers, **extra):
    return tm.india_watch({"id": mid, "results": {
        "IN": {"flatrate": [offer(i) for i in providers], **extra},
        "US": {"flatrate": [offer(8)]}}}, mid)


class SubscriptionTests(unittest.TestCase):
    def setUp(self):
        self.pool = self.enterContext(ThreadPoolExecutor(4))

    def browse(self, settings, movies=None, page=1, hidden=()):
        return ott.browse(ott.settings(settings, TODAY), TODAY, "fixture", self.pool,
                          page, movies or [], set(hidden))

    def test_settings_validate_provider_ids_and_all_filters(self):
        for bad in (None, [], {"ids": "8"}, {"ids": [8, False]}, {"ids": [8, 999999]},
                    {"ids": [8] * 17}, {"genre": True}, {"genre": 90000}, {"year": 1999},
                    {"year": 2100}, {"language": []}, {"language": "123"},
                    {"sort": "other"}, {"source": "all"}, {"source": "watchlist", "sort": "For you"}):
            self.assertIsNone(ott.settings(bad, TODAY))
        self.assertEqual(ott.settings({"ids": [119, 8, 119]}, TODAY)["ids"], [8, 119])

    def test_no_selection_means_no_catalog_or_listing_requests(self):
        with patch.object(tm, "discover") as discover, patch.object(tm, "watch_providers") as check:
            self.assertEqual(self.browse({}), ([], 1, 1, {}, 0))
            discover.assert_not_called()
            check.assert_not_called()

    def test_tmdb_query_uses_indian_flat_rate_offers_and_any_selected_service(self):
        with patch.object(tm, "fetch_page", return_value=([], 3)) as fetch:
            tm.discover.__wrapped__("", "ta", 2023, True, 2, TODAY, "", providers=(8, 119), genre=28)
        endpoint, params, _ = fetch.call_args.args
        self.assertEqual(endpoint, "discover/movie")
        self.assertEqual(params["watch_region"], "IN")
        self.assertEqual(params["with_watch_monetization_types"], "flatrate")
        self.assertEqual(params["with_watch_providers"], "8|119")
        self.assertEqual(params["with_genres"], "28")
        self.assertEqual(params["with_original_language"], "ta")
        self.assertEqual(params["sort_by"], "primary_release_date.desc")
        self.assertEqual(params["page"], 2)
        self.assertEqual(params["primary_release_date.lte"], "2023-12-31")
        self.assertNotIn("with_origin_country", params)

    def test_regular_explore_queries_are_unaffected(self):
        with patch.object(tm, "fetch_page", return_value=([], 1)) as fetch:
            tm.discover.__wrapped__("JP", "ja", None, False, 1, TODAY, "")
        params = fetch.call_args.args[1]
        self.assertEqual(params["with_origin_country"], "JP")
        self.assertNotIn("watch_region", params)
        self.assertNotIn("with_watch_providers", params)

    def test_rejects_other_regions_stores_rentals_free_ads_and_unselected_addons(self):
        data = {
            1: listing(1, 8), 2: listing(2, 119, 8), 3: listing(3, 237, rent=[offer(8)]),
            4: listing(4, free=[offer(8)], buy=[offer(119)], ads=[offer(119)]),
            5: listing(5, 201, 2100), 6: listing(6), 7: listing(7, 119),
        }
        with patch.object(tm, "discover", return_value=([movie(i) for i in data], 3)), \
                patch.object(tm, "watch_providers", side_effect=lambda i, _: data[i]):
            rows, page, pages, matches, missed = self.browse({"ids": [8, 119]})
        self.assertEqual([m["id"] for m in rows], [1, 2, 7])
        self.assertEqual((page, pages, missed), (1, 3, 0))
        self.assertEqual(matches, {"1": [8], "2": [8, 119], "7": [119]})

    def test_filters_apply_before_verification_and_exclude_seen_or_bad_films(self):
        rows = [movie(1), movie(1), movie(2, "en"), movie(3, tags=[18]), movie(4, adult=True),
                movie(5), movie(6, release_date="2024-08-13"), movie(7, release_date="2028-01-01")]
        with patch.object(tm, "discover", return_value=(rows, 1)), \
                patch.object(tm, "watch_providers", return_value=listing(1, 8)) as check:
            result = self.browse({"ids": [8], "language": "ta", "genre": 28, "year": 2023}, hidden=[5])
        self.assertEqual([m["id"] for m in result[0]], [1])
        check.assert_called_once_with(1, "fixture")

    def test_failed_and_incomplete_checks_are_not_included(self):
        def lookup(mid, _):
            if mid == 2:
                raise requests.Timeout()
            if mid == 3:
                return listing(3, 119, buy=[None])
            return listing(mid, 8)
        with patch.object(tm, "watch_providers", side_effect=lookup):
            matches, missing = ott.confirmed([movie(1), movie(2), movie(3)], [8], "", self.pool)
        self.assertEqual(matches, {"1": [8]})
        self.assertEqual(missing, 2)

    def test_slow_checks_are_bounded_and_never_assumed_available(self):
        with patch.object(tm, "watch_providers", return_value=listing(1, 8)), \
                patch.object(ott, "wait", side_effect=lambda jobs, timeout: (set(), set(jobs))) as deadline:
            self.assertEqual(ott.confirmed([movie(1)], [8], "", self.pool), ({}, 1))
        self.assertLessEqual(deadline.call_args.kwargs["timeout"], 5)

    def test_watchlist_handles_paging_removals_and_previously_rated_titles(self):
        movies = [movie(i) for i in range(1, 23)]
        opts = {"source": "watchlist", "ids": [8]}
        with patch.object(tm, "discover") as discover, \
                patch.object(tm, "watch_providers", side_effect=lambda i, _: listing(i, 8)) as check:
            rows, page, pages, _, _ = self.browse(opts, movies, page=2, hidden=[21])
            self.assertEqual([m["id"] for m in rows], [21, 22])
            self.assertEqual((page, pages), (2, 2))
            self.assertEqual(check.call_count, 2)
            self.assertEqual(self.browse(opts, movies[:20], page=2)[1:3], (1, 1))
            discover.assert_not_called()

    def test_watchlist_year_genre_and_release_order(self):
        saved = [movie(1), movie(2, release_date="2024-05-04"), movie(3, tags=[14])]
        with patch.object(tm, "watch_providers", side_effect=lambda i, _: listing(i, 8)):
            params = {"source": "watchlist", "ids": [8], "genre": 28, "sort": "Newest first"}
            self.assertEqual([m["id"] for m in self.browse(params, saved)[0]], [2, 1])
            self.assertEqual([m["id"] for m in self.browse(dict(params, year=2023), saved)[0]], [1])


class StreamingAppTests(unittest.TestCase):
    def test_personalized_ranking_cannot_add_a_film_without_a_confirmed_offer(self):
        with (patch.dict(os.environ, TMDB_READ_TOKEN="fixture"),
              patch.dict(sys.modules, movie_night=movie_night, movie_finder=movie_finder,
                         discovery=discovery, personalization=personalization, recent_movies=tm,
                         streaming=ott, taste_match=taste_match),
              patch.object(discovery, "page", return_value=[]),
              patch.object(tm, "discover", return_value=([movie(1), movie(2), movie(3)], 1)),
              patch.object(tm, "watch_providers", side_effect=lambda i, _: listing(i, 8 if i == 1 else 119))):
            path = Path(__file__).resolve().parents[1] / "outputs/app.py"
            app = AppTest.from_file(str(path), default_timeout=14).run()
            self.assertFalse(app.exception)
            state = app.session_state
            state["view"] = "streaming"
            state["ott"] = ott.settings({"ids": [8]}, TODAY)
            state["ratings"] = {3: {"movie": movie(3), "stars": 5, "related": [movie(4)]}}
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(state["catalog"]["items"], [1])
            self.assertEqual(state["catalog"]["ott"]["matches"], {"1": [8]})
            self.assertEqual(set(state["visible"]), {1})
            self.assertEqual(state["ratings"][3]["stars"], 5)
            self.assertEqual(state["lists"], {})
