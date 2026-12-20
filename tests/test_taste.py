import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from outputs import discovery, movie_finder, movie_night, personalization, recent_movies as tm


def film(mid, title=None):
    return {"id": mid, "title": title or f"Film {mid}", "original_language": "ta",
            "release_date": "2023-08-10", "genre_ids": [28, 35],
            "vote_average": 7.2, "vote_count": 63}


class TasteDashboardTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, TMDB_READ_TOKEN="fixture"))
        self.enterContext(patch.dict(sys.modules, movie_night=movie_night, movie_finder=movie_finder,
                                     discovery=discovery, personalization=personalization, recent_movies=tm))
        self.feeds = self.enterContext(patch.object(discovery, "page", return_value=[]))
        self.discover = self.enterContext(patch.object(tm, "discover", return_value=([film(9)], 1)))
        self.watch = self.enterContext(patch.object(tm, "watch_providers", return_value={"groups": []}))
        app_path = Path(__file__).resolve().parents[1] / "outputs/app.py"
        self.app = AppTest.from_file(str(app_path), default_timeout=15).run()
        self.assertFalse(self.app.exception)
        self.state = self.app.session_state
        self.state["view"] = "taste"
        self.discover.reset_mock()
        self.feeds.reset_mock()

    def dashboard(self):
        self.app.run()
        self.assertFalse(self.app.exception)
        self.discover.assert_not_called()
        self.feeds.assert_not_called()
        self.watch.assert_not_called()
        self.assertEqual(self.state["catalog"]["view"], "taste")
        return self.state["catalog"]

    def test_empty_and_watchlist_only_do_not_add_watched_titles(self):
        self.assertEqual(self.dashboard()["items"], [])
        self.state["lists"] = {3: {"movie": film(3), "list": "watchlist", "added": 10}}
        data = self.dashboard()
        self.assertEqual(data["watchCount"], 1)
        self.assertEqual(data["tasteWatched"], [])
        self.assertEqual(data["ratedCount"], 0)
        self.assertEqual(self.state["visible"], {})

    def test_watched_and_rated_overlap_uses_latest_rating_card_once(self):
        self.state["lists"] = {
            1: {"movie": film(1, "Earlier title"), "list": "watched", "added": 1},
            2: {"movie": film(2), "list": "watched", "added": 2},
            3: {"movie": film(3), "list": "watchlist", "added": 3},
        }
        self.state["ratings"] = {i: {"movie": film(i), "stars": n}
                                 for i, n in [(1, 5), (4, 2), (5, 5), (6, 4)]}
        data = self.dashboard()
        self.assertEqual(data["items"], [5, 1, 6, 4])
        self.assertEqual(data["tasteWatched"], [2, 1])
        self.assertEqual(set(self.state["visible"]), {1, 2, 4, 5, 6})
        self.assertEqual(self.state["visible"][1]["title"], "Film 1")
        self.assertEqual(data["watchedCount"], 2)
        self.assertEqual(data["ratedCount"], 4)
        self.state["ratings"] = {}
        updated = self.dashboard()
        self.assertEqual(updated["items"], [])
        self.assertEqual(updated["tasteWatched"], [2, 1])
        self.assertEqual(set(self.state["visible"]), {1, 2})

    def test_watched_cards_are_scoped_to_the_dashboard(self):
        self.state["lists"] = {7: {"movie": film(7), "list": "watched", "added": 11}}
        self.assertEqual(self.dashboard()["tasteWatched"], [7])
        self.state["view"] = "rated"
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.state["catalog"]["tasteWatched"], [])
        self.assertNotIn(7, self.state["visible"])
