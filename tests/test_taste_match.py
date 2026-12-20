from concurrent.futures import ThreadPoolExecutor
from datetime import date
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

from outputs import discovery, movie_finder, movie_night, personalization, recent_movies as tm, taste_match as match


INVITE = "1g28-35-53lta-en"
RESULT = INVITE + "_g28-35-18lta-ja"
TODAY = date(2026, 3, 1)


def film(mid, language="ta", tags=(28, 35), **kwargs):
    return dict({"id": mid, "title": f"Film {mid}", "original_language": language,
                 "genre_ids": list(tags), "vote_average": 7, "vote_count": 535,
                 "release_date": "2023-08-04"}, **kwargs)


class MatchTests(unittest.TestCase):
    def test_invite_and_result_are_distinct(self):
        self.assertEqual(match.decode(INVITE), [{"genres": [28, 35, 53], "languages": ["ta", "en"]}])
        self.assertEqual(len(match.decode(RESULT)), 2)
        self.assertEqual(match.decode("1g28")[0]["languages"], [])
        self.assertEqual(len(match.decode("1g28-35-14-12-878lta-ja-en_g18lfr")), 2)

    def test_bad_links_do_not_produce_profiles(self):
        for value in (None, True, {}, [], 1, "", "2g28", "1g", "1g0", "1g028", "1g28-28", "1g1",
                      "1g28lta-ta", "1g28lxx", "1g28-35-53-14-16-18", "1g28lta-ja-hi-en",
                      "1g28_", "1g28_g35_g53", "1g28<script>", "1g28\n", "1g" + "3" * 500):
            self.assertEqual(match.decode(value), [], repr(value))

    def test_known_score_symmetric_and_half_up_rounding(self):
        people = match.decode(RESULT)
        data = match.compare(people)
        self.assertEqual(data, match.compare(people[::-1]))
        self.assertEqual(data["score"], 63)
        self.assertEqual(data["shared"], {"genres": [28, 35], "languages": ["ta"]})
        self.assertEqual(data["scores"], {"genres": 67, "languages": 50})

    def test_empty_language_is_neutral_and_zero_and_full_overlap_work(self):
        for code, expected in (("1g28lta_g28", 100), ("1g28_g35", 0),
                               ("1g28-35_g35", 67), ("1g28lta_g28lja", 75)):
            self.assertEqual(match.compare(match.decode(code))["score"], expected)
        self.assertNotIn("languages", match.compare(match.decode("1g28_g28"))["scores"])

    def test_disjoint_tastes_search_for_crossovers_and_rank_them_first(self):
        people = match.decode("1g28_g35")
        self.assertIn(("", "IN", "28,35"), match.sources(people))
        rows = [film(1, tags=[28]), film(2, tags=[35]), film(3), film(4, tags=[14]), film(3)]
        ranked = match.rank(rows, people)
        self.assertEqual([m["id"] for m in ranked], [3, 1, 2])
        self.assertEqual(ranked, match.rank(rows[::-1], people[::-1]))
        self.assertEqual(match.reason(rows[2], people)[0], "Action + Comedy")
        self.assertEqual(match.reason(rows[0], people)[0], "Player 1 · Action")
        self.assertEqual(match.reason(rows[1], people)[0], "Player 2 · Comedy")

    def test_bounded_catalog_with_no_duplicates_or_unrequested_languages(self):
        people = match.decode("1g28-35lta-ja-en_g28-18lfr-te-hi")
        self.assertLessEqual(len(match.sources(people)), 8)
        rows = [film(i) for i in range(1, 21)] + [film(88, "ko"), film(89, "ja")]
        ranked = match.rank(rows, people)
        self.assertEqual(len(ranked), 6)
        self.assertEqual(len({m["id"] for m in ranked}), 6)
        self.assertIn("ja", {m["original_language"] for m in ranked})
        self.assertNotIn("ko", {m["original_language"] for m in ranked})
        self.assertEqual(match.reason(rows[0], people)[0], "Both like Action")

    def test_failed_feeds_keep_usable_films_and_filter_release_dates(self):
        def fetch(language, *args):
            if language != "ta":
                raise requests.Timeout()
            return [film(1), film(2, "en"), film(3, release_date="2035-01-22"),
                    film(4, release_date="1999-01-01"), film(5, adult=True)]
        with ThreadPoolExecutor(2) as pool, patch.object(movie_finder, "candidates", side_effect=fetch):
            picks, failed = match.recommend(match.decode(RESULT), TODAY, "", pool)
            self.assertTrue(failed)
            self.assertEqual([m["id"] for m in picks], [1])
            self.assertEqual(match.recommend(match.decode("1g28len_g28len"), TODAY, "", pool), ([], True))


class MatchViewTests(unittest.TestCase):
    def app(self, code):
        self.enterContext(patch.dict(os.environ, TMDB_READ_TOKEN="fixture"))
        self.enterContext(patch.dict(sys.modules, movie_night=movie_night, movie_finder=movie_finder,
                                     discovery=discovery, personalization=personalization, recent_movies=tm,
                                     taste_match=match))
        self.fetch = self.enterContext(patch.object(movie_finder, "candidates", return_value=[film(1)]))
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "outputs/app.py"), default_timeout=12)
        app.query_params["match"] = code
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["view"], "match")
        return app

    def test_invite_opens_guest_screen_without_catalog_requests(self):
        app = self.app(INVITE)
        self.assertEqual(app.session_state["catalog"]["pair"]["people"], match.decode(INVITE))
        self.assertEqual(app.session_state["visible"], {})
        self.fetch.assert_not_called()

    def test_incomplete_links_are_not_echoed(self):
        app = self.app("1g35_g")
        pair = app.session_state["catalog"]["pair"]
        self.assertTrue(pair["invalid"])
        self.assertEqual(pair["code"], "")
        self.fetch.assert_not_called()

    def test_result_opens_consistently_with_a_different_local_profile(self):
        app = self.app(RESULT)
        state = app.session_state
        self.assertEqual(state["catalog"]["pair"]["score"], 63)
        self.assertEqual(state["catalog"]["items"], [1])
        self.assertEqual(set(state["visible"]), {1})
        self.fetch.reset_mock()
        state["ratings"] = {1: {"movie": film(1), "stars": 1}}
        state["lists"] = {2: {"movie": film(2), "list": "watched", "added": 2}}
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(state["catalog"]["pair"]["code"], RESULT)
        self.assertEqual(state["catalog"]["items"], [1])
        self.assertEqual(state["ratings"][1]["stars"], 1)
        self.assertEqual(state["lists"][2]["list"], "watched")
        self.fetch.assert_not_called()
