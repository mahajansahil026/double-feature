"""Offline checks for restoring profiles from browser-owned movie cards."""

from datetime import date
import unittest

from outputs.personalization import profile, rank
from outputs.recent_movies import LABELS, restored_ratings

TODAY = date(2026, 12, 20)
FILM = {"id": 42, "title": "Sample", "date": "2023-08-10", "lang": "ta",
        "stars": 5, "genres": [28], "countries": ["IN"], "poster": "/sample.jpg",
        "backdrop": "/picture.webp", "overview": "Story", "score": 7.5}


def load(*rows, previous=None):
    return restored_ratings(list(rows), TODAY, previous or {})


class RestoredRatingsTests(unittest.TestCase):
    def test_snapshot_recovers_scoring_and_exclusions(self):
        saved = load(FILM)
        movie = saved[42]["movie"]
        self.assertEqual(movie["poster_path"], "/sample.jpg")
        self.assertEqual(movie["backdrop_path"], "/picture.webp")
        self.assertEqual(movie["overview"], "Story")
        self.assertEqual(movie["vote_average"], 7.5)
        other = dict(movie, id=2, genre_ids=[18], original_language="ja", origin_country=["JP"])
        similar = dict(movie, id=3)
        result = rank([movie, other, similar], saved, profile(saved), {}, LABELS)
        self.assertEqual([r[0]["id"] for r in result], [3, 2])
        self.assertIn("5/5", result[0][2][1])

    def test_order_edits_and_deletions(self):
        rows = load(FILM, dict(FILM, id=7), dict(FILM, stars=1))
        self.assertEqual(list(rows), [7, 42])
        self.assertEqual(rows[42]["stars"], 1)
        self.assertEqual(load(previous=rows), {})
        self.assertEqual(list(load(FILM, previous=rows)), [42])
        self.assertEqual(rows[42]["stars"], 1)

    def test_no_user_supplied_credits_or_links(self):
        malformed = dict(FILM, signals={"people": [["actor", 1, "Fake", 1]]},
                         related=[FILM], poster="https://example.invalid/a.jpg",
                         backdrop="/../wrong", score=float("nan"), overview={},
                         genres=[28, True, {}, "12", 100000], countries=[False, "IN", [], "bad"])
        restored = load(malformed)[42]
        self.assertNotIn("signals", restored)
        self.assertNotIn("related", restored)
        self.assertEqual(restored["genres"], [28])
        self.assertEqual(restored["movie"]["origin_country"], ["IN"])
        for key in ["poster_path", "backdrop_path", "vote_average", "overview"]:
            self.assertNotIn(key, restored["movie"])

    def test_unusable_entries_do_not_break_valid_titles(self):
        invalid = [{"id": True}, {"id": -1}, {"id": 2**35}, {"stars": 0},
                   {"stars": True}, {"stars": 6}, {"stars": "4"}, {"stars": 3.1},
                   {"date": "1999-12-31"}, {"date": "2026-12-21"}, {"date": "2024-02-31"},
                   {"date": "20240101"}, {"lang": 1}, {"lang": "x "}, {"title": " "},
                   {"title": "A" * 513}, {"genres": 1, "title": []}]
        rows = [dict(FILM, **change) for change in invalid]
        self.assertEqual(list(load(1, None, [], {}, *rows, dict(FILM, id=9))), [9])
        self.assertIsNone(restored_ratings(None, TODAY, {}))
        self.assertIsNone(restored_ratings([FILM] * 2001, TODAY, {}))

    def test_recent_metadata_is_kept_only_in_the_same_session(self):
        previous = load(FILM)
        previous[42]["signals"] = {"people": [("actor", 1, "Lead", 1)]}
        updated = load(dict(FILM, stars=3), previous=previous)
        self.assertIn("signals", updated[42])
        self.assertNotIn("signals", load(FILM)[42])
        self.assertFalse(profile(updated)[0])
