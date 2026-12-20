"""Offline tests for the watchlist, history and existing recommendation routes."""
from datetime import date
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from outputs import discovery, personalization, recent_movies as movies


def row(mid, group="watchlist", **extra):
    return dict(id=mid, title=f"Film {mid}", date="2023-09-01", lang="ta",
                list=group, added=1000 + mid, genres=[35], **extra)


def restore(*rows):
    return movies.restored_lists(list(rows), date(2025, 1, 1))


class ListStorageTests(unittest.TestCase):
    def test_latest_status_wins_and_cannot_set_rating_or_people(self):
        saved = restore(row(1), row(2), row(1, "watched", stars=5, signals={"actor": 2},
                                           poster="https://example.invalid/poster.jpg"))
        self.assertEqual(list(saved), [2, 1])
        self.assertEqual(saved[1]["list"], "watched")
        self.assertEqual(set(saved[1]), {"list", "added", "movie"})
        self.assertNotIn("poster_path", saved[1]["movie"])

    def test_invalid_entries_are_isolated_and_large_snapshots_rejected(self):
        invalid = [{"list": "rated"}, {"added": True}, {"added": -1}, {"added": 9000000000000000},
                   {"date": "1999-01-01"}, {"id": 0}, {"lang": {}}, {"date": "2030-01-01"}]
        rows = [dict(row(i + 2), **values) for i, values in enumerate(invalid)]
        self.assertEqual(list(restore(row(1), *rows, None)), [1])
        self.assertIsNone(restore(*([row(1)] * 2001)))
        self.assertIsNone(movies.restored_lists({}, date.today()))


class ListViewTests(unittest.TestCase):
    def setUp(self):
        self.lists = restore(row(1, "watched"), row(2), row(3))
        self.catalog = [v["movie"] for v in restore(row(1), row(2), row(3), row(4)).values()]
        for context in (patch.dict(os.environ, TMDB_READ_TOKEN="offline-fixture"),
                        patch.dict(sys.modules, discovery=discovery, personalization=personalization, recent_movies=movies),
                        patch.object(discovery, "page", return_value=[]),
                        patch.object(movies, "discover", return_value=(self.catalog, 1)),
                        patch.object(movies, "search_movies", return_value=({1: self.catalog[0]}, 1))):
            context.start()
            self.addCleanup(context.stop)
        source = Path(__file__).resolve().parents[1] / "outputs" / "app.py"
        self.app = AppTest.from_file(str(source), default_timeout=15).run()
        self.assertFalse(self.app.exception)
        self.app.session_state["lists"] = self.lists

    def show(self, view):
        self.app.session_state["view"] = view
        self.app.run()
        self.assertFalse(self.app.exception)
        return self.app.session_state["catalog"]

    def test_watchlist_shelf_and_discovery_do_not_repeat_movies(self):
        catalog = self.show("home")
        shelves = {s["title"]: s["items"] for s in catalog["shelves"]}
        self.assertEqual(shelves["My watchlist"], [3, 2])
        self.assertEqual(shelves["Popular now"], [4])
        self.assertEqual((catalog["watchCount"], catalog["watchedCount"]), (2, 1))
        self.assertEqual(catalog["listOrder"], "1:watched:1001,2:watchlist:1002,3:watchlist:1003")
        self.assertEqual(catalog["ratingOrder"], "")
        self.assertNotIn(1, self.app.session_state["catalog_movies"])

    def test_watched_filtered_from_moods_and_surprises_but_available_in_search(self):
        self.app.session_state["finder"] = movies.finder_settings("laugh", "ta")
        self.assertEqual(set(self.show("home")["finder"]["pool"]), {2, 3, 4})
        self.assertEqual(self.show("watched")["items"], [1])
        self.assertEqual(self.show("watchlist")["items"], [3, 2])
        self.assertEqual(self.show("search")["items"], [1])
        self.assertEqual(self.show("rated")["items"], [])

    def test_watched_excluded_from_every_explore_sort(self):
        for sort in ("For you", "Newest first", "Most popular"):
            self.app.session_state["filters"]["sort"] = sort
            self.assertEqual(set(self.show("explore")["items"]), {2, 3, 4})

    def test_rated_and_watched_are_independent_and_expansion_cannot_bypass_history(self):
        self.app.session_state["ratings"] = {4: {"stars": 5, "movie": self.catalog[3],
                                                 "related": [self.catalog[0]]}}
        catalog = self.show("home")
        self.assertEqual(set(catalog["finder"]["pool"]), {2, 3})
        self.assertEqual(self.show("rated")["items"], [4])
        self.assertEqual(self.show("watched")["items"], [1])
        self.app.session_state["lists"] = {}
        self.assertEqual(self.show("rated")["items"], [4])
        self.assertIn(1, self.show("home")["finder"]["pool"])
