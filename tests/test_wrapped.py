"""All-time recap tests with no network, credentials or real viewer data."""
from datetime import date
from io import BytesIO
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

from outputs import discovery, movie_finder, movie_night, personalization, recent_movies as tm, wrapped


def film(i, lang="ta", genres=(28,), votes=100):
    return dict(id=i, title=f"Private film {i}", original_language=lang, release_date="2023-01-02",
                genre_ids=list(genres), vote_count=votes, vote_average=7.6)


def rating(i, stars=5, **details):
    return dict(movie=film(i, **details), stars=stars)


class WrappedTests(unittest.TestCase):
    def test_missing_ratings_watchlist_and_watched(self):
        saved = {1: dict(movie=film(1), list="watchlist")}
        self.assertEqual(wrapped.summary({}, saved)["total"], 0)
        saved[2] = dict(movie=film(2), list="watched")
        recap = wrapped.summary({}, saved)
        self.assertEqual((recap["total"], recap["watched"], recap["average"]), (1, 1, ""))
        self.assertEqual(recap["top"], [])
        self.assertEqual(recap["covers"], [2])
        self.assertEqual(recap["badge"], "Cinema Scout")

    def test_watched_rated_and_multiple_genres_are_disambiguated(self):
        ratings = {1: rating(1, genres=[28, 28, 35]), 2: rating(2, 4), 3: rating(3, 2, lang="en")}
        lists = {1: dict(movie=film(1), list="watched"), 4: dict(movie=film(4, "ja"), list="watched")}
        s = wrapped.summary(ratings, lists)
        self.assertEqual([s[k] for k in ("total", "rated", "watched", "languageCount")], [4, 3, 2, 3])
        self.assertEqual((s["average"], s["five"], s["favorites"]), ("3.7", 1, 2))
        self.assertEqual(s["genres"], [["Action", 2], ["Comedy", 1]])
        self.assertEqual(s["badge"], "Adrenaline Seeker")
        self.assertEqual(s["top"], [1, 2])
        self.assertEqual(sum(n for _, n in s["languages"]), 4)

    def test_newest_tie_breaker_and_recalculation(self):
        ratings = {i: rating(i, lang=["en", "ta", "ja"][i % 3]) for i in range(7)}
        self.assertEqual(wrapped.summary(ratings, {})["top"], [6, 5, 4, 3, 2])
        self.assertEqual(wrapped.summary(ratings, {})["badge"], "Global Explorer")
        ratings[6]["stars"] = 1
        self.assertEqual(wrapped.summary(ratings, {})["top"], [5, 4, 3, 2, 1])
        self.assertEqual(wrapped.summary({2: rating(2, genres=[])}, {})["genres"], [])

    def test_hidden_favorites_need_actual_vote_counts(self):
        ratings = {i: rating(i, votes=v) for i, v in enumerate([None, 300, 0, 500, 1, 501, True])}
        ratings[8] = rating(8, 3, votes=7)
        self.assertEqual(wrapped.summary(ratings, {})["gems"], [4, 1, 3])

    def test_restoration_of_legacy_and_new_votes(self):
        row = dict(id=1, lang="ta", title="Film", stars=4, date="2023-01-01")
        for votes in (None, 27, True, -1, "123"):
            rows = [dict(row, votes=votes)] if votes is not None else [row]
            saved = tm.restored_ratings(rows, date(2026, 1, 1), {})
            self.assertEqual(wrapped.summary(saved, {})["gems"], [1] if votes == 27 else [])
            self.assertIn(1, saved)

    def test_png_has_no_title_or_viewer_metadata(self):
        stats = wrapped.summary({1: rating(1, genres=(878,))}, {})
        self.assertEqual(stats["badge"], "Mind-Bender")
        self.assertNotIn("Private film", repr(stats))
        payload = wrapped.portrait(stats)
        with Image.open(BytesIO(payload)) as img:
            self.assertEqual((img.format, img.size, img.mode), ("PNG", (1080, 1920), "RGB"))
            self.assertEqual(img.info, {})
            img.verify()
        self.assertNotIn(b"Private film", payload)

    def test_app_reuses_home_pool_excludes_history_and_exports(self):
        with (patch.dict(os.environ, TMDB_READ_TOKEN="fixture"),
              patch.dict(sys.modules, discovery=discovery, movie_finder=movie_finder,
                         movie_night=movie_night, personalization=personalization, recent_movies=tm,
                         wrapped=wrapped),
              patch.object(discovery, "page", return_value=[]),
              patch.object(tm, "discover", return_value=([film(i) for i in range(1, 7)], 1)) as fetch):
            path = Path(__file__).resolve().parents[1] / "outputs/app.py"
            app = AppTest.from_file(str(path), default_timeout=15).run()
            self.assertFalse(app.exception)
            state = app.session_state
            state["ratings"] = {1: rating(1)}
            state["lists"] = {i: dict(movie=film(i), list=kind, added=1)
                              for i, kind in [(2, "watched"), (3, "watchlist")]}
            state["view"] = "wrapped"
            state["wrap_download"] = True
            fetch.reset_mock()
            app.run()
            self.assertFalse(app.exception)
            stats = state["catalog"]["wrapped"]
            self.assertEqual(set(stats["picks"]), {4, 5, 6})
            self.assertEqual(set(state["catalog"]["reasons"]), {"4", "5", "6"})
            self.assertEqual(len(app.get("download_button")), 1)
            self.assertNotIn("wrap_download", state)
            fetch.assert_not_called()
            state["ratings"] = {}
            state["lists"] = {}
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(state["catalog"]["wrapped"]["total"], 0)
            self.assertEqual(state["visible"], {})
