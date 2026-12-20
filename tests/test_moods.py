"""Offline regression checks for mood discovery, runtime checks and surprise picks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import os
from pathlib import Path
import random
import sys
import unittest
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

from outputs import discovery, personalization, recent_movies as movies


def film(mid, genres=(35,), language="ta", **extra):
    return dict(id=mid, title=f"Film {mid}", original_language=language,
                release_date="2023-03-11", genre_ids=list(genres), **extra)


class FinderTests(unittest.TestCase):
    def test_mood_rules(self):
        cases = {"laugh": (35, 27), "love": (10749, None), "fear": (27, None),
                 "action": (12, None), "brain": (878, None), "cry": (18, 35),
                 "sun": (10402, 53), "clue": (80, None), "family": (10751, 27)}
        self.assertEqual(set(cases), set(movies.MOODS))
        for key, (wanted, blocked) in cases.items():
            with self.subTest(key=key):
                self.assertTrue(movies.matches_mood(film(1, [wanted]), key))
                self.assertFalse(movies.matches_mood(film(2, [99]), key))
                self.assertFalse(movies.matches_mood({}, key))
                if blocked:
                    self.assertFalse(movies.matches_mood(film(3, [wanted, blocked]), key))

    def test_settings_are_independent_and_validated(self):
        initial = movies.finder_settings("love", "ta", "120")
        self.assertEqual(movies.change_finder(initial, "mood", ""), movies.finder_settings("", "ta", "120"))
        for key, value in (("mood", "unknown"), ("language", {}), ("minutes", "-1"),
                           ("minutes", 90), ("year", "2020"), ([], None)):
            self.assertEqual(movies.change_finder(initial, key, value), initial)
        self.assertEqual(movies.change_finder(initial, "reset", None), movies.finder_settings())

    def test_discovery_enforces_language_genre_and_known_runtime(self):
        rows = [film(1), film(1), film(2, (27, 35)), film(3, language="en"), film(4, (28,)),
                film(5, runtime=121), film(6, runtime=120), film(7, adult=True)]
        with patch.object(movies, "fetch_page", return_value=(rows, 1)) as request:
            result, _ = movies.discover.__wrapped__(
                "", "ta", None, False, 1, date(2025, 1, 1), "", mood="laugh", minutes="120")
        self.assertEqual([m["id"] for m in result], [1, 6])
        params = request.call_args.args[1]
        self.assertEqual(params["with_original_language"], "ta")
        self.assertEqual(params["with_genres"], "35")
        self.assertEqual(params["without_genres"], "27")
        self.assertEqual(params["with_runtime.lte"], 120)
        self.assertNotIn("with_origin_country", params)

    def test_unfiltered_requests_keep_the_existing_query(self):
        with patch.object(movies, "fetch_page", return_value=([film(1)], 1)) as request:
            movies.discover.__wrapped__("IN", "", None, False, 1, date(2025, 1, 1), "")
        params = request.call_args.args[1]
        self.assertEqual(params["with_origin_country"], "IN")
        self.assertFalse({"with_genres", "without_genres", "with_runtime.lte"} & params.keys())

    def test_invalid_film_details_do_not_pass_runtime_check(self):
        for record in ({"id": 9, "runtime": 55}, {"id": 1, "runtime": True},
                       {"id": 1, "runtime": 0}, {"id": 1}, {"id": 1, "runtime": 90, "adult": True}):
            with patch.object(movies, "fetch_json", return_value=record):
                self.assertIsNone(movies.movie_minutes.__wrapped__(1, ""))

    def test_check_individual_lengths_in_rank_order_with_partial_failure(self):
        def duration(mid, token):
            if mid == 4:
                raise requests.Timeout()
            return {1: 155, 2: 120, 5: 93}.get(mid)

        rows = [film(i) for i in range(1, 16)]
        with ThreadPoolExecutor(4) as pool, patch.object(movies, "movie_minutes", side_effect=duration) as get:
            result, failed = movies.verified_lengths(rows, 120, "", pool)
            self.assertEqual(movies.verified_lengths([], 120, "", pool), ([], False))
        self.assertTrue(failed)
        self.assertEqual(get.call_count, 12)
        self.assertEqual([(m["id"], m["verified_minutes"]) for m in result], [(2, 120), (5, 93)])
        self.assertNotIn("verified_minutes", rows[1])

    def test_surprises_cycle_and_skip_rated_titles(self):
        history, pool, ratings = [], [1, 2, 2, 3, 4], {2: {"stars": 1}}
        rng = random.Random(42)
        for _ in range(3):
            history.append(personalization.surprise_pick(pool, ratings, history, rng))
        self.assertEqual(set(history), {1, 3, 4})
        self.assertEqual(personalization.surprise_pick(pool, ratings, history), history[0])
        self.assertEqual(personalization.surprise_pick([2, 3], ratings, history), 3)
        self.assertIsNone(personalization.surprise_pick([2], ratings, history))
        self.assertIsNone(personalization.surprise_pick([], {}, []))

    def test_home_scopes_picks_and_does_not_add_unrelated_favorites(self):
        source = Path(__file__).resolve().parents[1] / "outputs" / "app.py"
        with (patch.dict(os.environ, TMDB_READ_TOKEN="offline-fixture"),
              patch.dict(sys.modules, discovery=discovery, personalization=personalization, recent_movies=movies),
              patch.object(discovery, "page", return_value=[]),
              patch.object(movies, "discover", return_value=([film(1), film(2), film(3)], 1)) as get,
              patch.object(movies, "movie_minutes", side_effect=lambda mid, _: 90 if mid == 2 else 155)):
            app = AppTest.from_file(str(source), default_timeout=15).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["catalog"]["finder"]["pool"], [1, 2, 3])
            app.session_state["finder"] = movies.finder_settings("laugh", "ta", "120")
            app.session_state["ratings"] = {1: dict(movie=film(1), stars=5, related=[film(9, (27,))])}
            get.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(get.call_count, 1)
            self.assertEqual(get.call_args.args[:2], ("", "ta"))
            self.assertEqual(get.call_args.kwargs, dict(mood="laugh", minutes="120"))
            catalog = app.session_state["catalog"]
            self.assertEqual(catalog["finder"]["pool"], [2])
            self.assertFalse(catalog["hero"] or catalog["shelves"])
            self.assertEqual(set(app.session_state["catalog_movies"]), {2})
            get.return_value = ([], 0)
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["catalog"]["finder"]["pool"], [])
            self.assertFalse(app.session_state["catalog"]["errors"])
