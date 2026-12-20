from concurrent.futures import ThreadPoolExecutor
from datetime import date
import os
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest

from outputs import discovery, movie_finder, movie_night as night, personalization, recent_movies as tm


TODAY = date(2026, 1, 1)
TAMIL = {"language": "ta", "genre": 28, "mood": "laugh"}
JAPANESE = {"language": "ja", "genre": 16, "mood": "sun"}
OPEN = {"language": "", "genre": 0, "mood": ""}


def film(mid, language="ta", tags=(28, 35), **changes):
    return dict({"id": mid, "title": f"Movie {mid}", "original_language": language,
                 "release_date": "2023-05-02", "genre_ids": list(tags),
                 "vote_average": 8.4, "vote_count": 327}, **changes)


def card(movie, ratings, full):
    assert ratings == {} and full
    return {"id": movie["id"], "lang": movie["original_language"]}


def play(provider, players=None, omit=None):
    with (ThreadPoolExecutor(4) as pool, patch.object(movie_finder, "candidates", side_effect=provider)):
        return night.build(dict(players=players or [TAMIL, JAPANESE], omit=omit or []),
                           TODAY, "fixture", pool, card)


class MovieNightTests(unittest.TestCase):
    def test_untrusted_profiles_do_not_trigger_catalog_requests(self):
        bad = [None, [], [OPEN], [OPEN] * 9, [OPEN, None], [OPEN, dict(OPEN, genre=True)],
               [dict(OPEN, language="bad"), OPEN], [OPEN, dict(OPEN, mood=[])], [OPEN, dict(OPEN, genre=999)]]
        with patch.object(movie_finder, "candidates") as fetch:
            for players in bad:
                result = night.build({"players": players}, TODAY, "", None, card)
                self.assertIn("error", result)
            for omit in (["1"], [True], list(range(41)), {}):
                self.assertIn("error", night.build(dict(players=[OPEN, OPEN], omit=omit), TODAY, "", None, card))
            fetch.assert_not_called()

    def test_shared_sources_are_bounded_but_each_person_counts(self):
        players = night.preferences([TAMIL] * 7 + [JAPANESE])
        self.assertEqual(len(night.sources(players)), 2)
        rows = [film(i) for i in range(1, 12)] + [film(99, "ja", (16, 10751))]
        picks = night.shortlist(rows, players)
        self.assertEqual(len(picks), 8)
        self.assertIn(99, [m["id"] for m, _ in picks])
        # Seven complete matches plus the eighth player's feel-good mood (comedy).
        self.assertEqual(picks[0][1], round(100 * (7 + 1 / 3) / 8))

    def test_equal_weight_for_players_and_neutral_open_preferences(self):
        rows = [film(1)]
        players = night.preferences([TAMIL, dict(OPEN, language="ja"), OPEN])
        self.assertEqual(night.shortlist(rows, players)[0][1], 50)
        self.assertIsNone(night.shortlist(rows, night.preferences([OPEN, OPEN]))[0][1])
        self.assertEqual(night.affinity(film(1, tags=(28, 35, 27)), players[0]), 2 / 3)
        self.assertEqual({country for _, country, _ in night.sources([("", 0, "")] * 2)}, {"IN", "JP", "US"})

    def test_two_languages_duplicates_and_previous_round_exclusions(self):
        def fetch(lang, *args):
            if lang == "ja":
                return [film(i, "ja", (16, 10751)) for i in range(10, 17)]
            return [film(i) for i in range(1, 8)] + [film(4)]
        result = play(fetch, omit=[1, 10])
        self.assertFalse(result["partial"])
        self.assertEqual({m["lang"] for m in result["films"]}, {"ta", "ja"})
        mids = {m["id"] for m in result["films"]}
        self.assertEqual(len(mids), 5)
        self.assertFalse(mids.intersection([1, 10]))

    def test_bad_rows_wrong_language_unreleased_and_old_movies(self):
        result = play(lambda *args: [film(1), film(2), None, film(2), film(3, adult=True),
                                      film(4, release_date="1998-01-02"), film(5, release_date="2027-05-01"),
                                      film(6, "en")], [TAMIL, TAMIL])
        self.assertEqual({m["id"] for m in result["films"]}, {1, 2})

    def test_partial_and_total_service_failure(self):
        def fetch(lang, *args):
            if lang == "ja":
                raise requests.Timeout()
            return [film(1), film(2)]
        self.assertTrue(play(fetch)["partial"])
        self.assertIn("error", play(requests.Timeout()))
        self.assertIn("error", play(lambda *args: [film(1)]))

    def test_streamlit_round_does_not_change_the_personal_catalog(self):
        app_path = Path(__file__).resolve().parents[1] / "outputs/app.py"
        with (patch.dict(os.environ, TMDB_READ_TOKEN="fixture"),
              patch.dict(sys.modules, movie_night=night, movie_finder=movie_finder,
                         discovery=discovery, personalization=personalization, recent_movies=tm),
              patch.object(discovery, "page", return_value=[]),
              patch.object(tm, "watch_providers", return_value={"groups": []}) as watch,
              patch.object(tm, "discover", return_value=([film(9)], 1)),
              patch.object(movie_finder, "candidates", return_value=[film(1), film(2)]) as fetch):
            app = AppTest.from_file(str(app_path), default_timeout=12).run()
            self.assertFalse(app.exception)
            fetch.assert_not_called()
            watch.assert_not_called()
            state = app.session_state
            state["night_request"] = {"players": [TAMIL, TAMIL], "roundId": 1}
            app.run()
            self.assertFalse(app.exception)
            fetch.assert_called_once()
            self.assertEqual({c.args[0] for c in watch.call_args_list}, {1, 2})
            self.assertNotIn("night_request", state)
            self.assertEqual(set(state["catalog_movies"]), {9})
            self.assertEqual(state["ratings"], {})
            self.assertEqual(state["lists"], {})
