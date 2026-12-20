"""Deterministic ranking and data-source checks. No network or API key needed."""

from datetime import date
import unittest
from unittest.mock import patch

import requests

from outputs import personalization as model
from outputs import recent_movies as catalog

DAY = date(2026, 12, 19)


def film(mid, lang="en", genres=(), countries=(), **extra):
    return {"id": mid, "title": f"Movie {mid}", "original_language": lang,
            "origin_country": list(countries), "genre_ids": list(genres),
            "release_date": "2009-11-09", "vote_count": 25, **extra}


def rating(stars=5, **extra):
    return {"movie": film(1, "ta", [28], ["IN"], title="Favorite"), "stars": stars, **extra}


def order(movies, ratings, credits=None, **options):
    return model.rank(movies, ratings, model.profile(ratings), credits or {}, catalog.LABELS, **options)


def ids(entries):
    return [m["id"] for m, _, _ in entries]


class Ranking(unittest.TestCase):
    def test_empty_neutral_and_dedup(self):
        movies = [film(3), film(1), film(3), film(2, "ta")]
        self.assertEqual(ids(order(movies, {})), [3, 1, 2])
        neutral = order(movies, {1: rating(3)}, diversify=True)
        self.assertEqual(ids(neutral), [3, 2])
        self.assertTrue(all(score == 0 and not reason for _, score, reason in neutral))

    def test_signed_ratings(self):
        movies = [film(2), film(3, "ta", [28], ["IN"])]
        scores = []
        for n in range(1, 6):
            result = order(movies, {1: rating(n)})
            scores.append(next(score for m, score, _ in result if m["id"] == 3))
            self.assertEqual(ids(result), [3, 2] if n > 3 else [2, 3])
            if n <= 3:
                self.assertFalse(any(reason for _, _, reason in result))
        self.assertTrue(scores[0] < scores[1] < scores[2] == 0 < scores[3] < scores[4])

    def test_each_signal_and_explanation(self):
        for movie, hint in [(film(2, "ta"), "Tamil"), (film(2, genres=[28]), "action"),
                            (film(2, "hi", countries=["IN"]), "India")]:
            top, other = order([film(3), movie], {1: rating()})
            self.assertEqual(top[0]["id"], 2)
            self.assertIn(hint, top[2][1])
            self.assertIn("Favorite", top[2][1])
            self.assertIsNone(other[2])

    def test_credits_and_related(self):
        signals = {"people": [("actor", 52, "Lead", 1), ("director", 27, "Filmmaker", 1)]}
        ratings = {1: rating(signals=signals, related=[film(4), film(1)])}
        credits = {("actor", 52): [film(2), film(1)], ("director", 27): [film(3)]}
        results = order([film(5), film(4)], ratings, credits, expand=True)
        self.assertEqual(ids(results), [3, 2, 4, 5])
        self.assertEqual([r[2][0] for r in results[:3]], ["By Filmmaker", "With Lead", "Like Favorite"])
        # Country, language and year filters must not pull in unrelated credits.
        self.assertEqual(ids(order([film(5)], ratings, credits)), [5])
        ratings[1]["stars"] = 1
        self.assertEqual(ids(order([film(3), film(5)], ratings, credits, expand=True)), [5, 3])

    def test_wrong_role_and_missing_credits(self):
        signals = {"people": [("actor", 27, "Lead", 1)]}
        rated = {1: rating(signals=signals)}
        self.assertEqual(ids(order([film(3), film(2)], rated, {("director", 27): [film(2)]})), [3, 2])
        self.assertEqual(ids(order([film(3), film(2, "ta")], rated)), [2, 3])

    def test_diversity_and_repeatability(self):
        group = [film(mid, "ta", [28]) for mid in range(2, 15)] + [film(15, "ja"), film(16)]
        ranked = order(group, {1: rating()}, diversify=True)
        self.assertEqual(ids(ranked), ids(order(group, {1: rating()}, diversify=True)))
        self.assertEqual(len(set(m["original_language"] for m, _, _ in ranked[:4])), 2)
        self.assertCountEqual(ids(ranked), range(2, 17))
        self.assertEqual(ids(order(group, {1: rating()}, diversify=False))[:4], [2, 3, 4, 5])

    def test_people_budget_and_isolation(self):
        people = [(role, mid, "Same name", 1) for mid in range(20, 30)
                  for role in ("actor", "director")]
        weights, _ = model.profile({1: rating(signals={"people": people})})
        self.assertEqual(len(model.selected_people(weights)), 4)
        self.assertEqual(model.selected_people(model.profile({})[0]), [])


class CatalogInputs(unittest.TestCase):
    def test_screen_credits(self):
        payload = {"id": 7, "cast": [film(1), film(2, adult=True), None,
                  film(3, release_date="1999-12-31"), film(4, release_date="2026-12-20"),
                  film(5, media_type="tv"), film(6, video=True), film(7, softcore=True)],
                  "crew": [film(9, job="Director"), film(9, job="Writer"), film(8, job="Producer")]}
        with patch.object(catalog, "fetch_json", return_value=payload):
            result = catalog.filmography.__wrapped__(7, DAY, "dummy")
            self.assertEqual([m["id"] for m in result["actor"]], [1])
            self.assertEqual([m["id"] for m in result["director"]], [9])
            with self.assertRaises(requests.RequestException):
                catalog.filmography.__wrapped__(8, DAY, "dummy")

    def test_people_ids_and_names(self):
        person = {"name": "Actor", "id": 2}
        signals = catalog.movie_signals({"origin_country": ["IN"], "credits": {
            "cast": [person, person, {"name": "Unknown"}, {"name": "Actor", "id": 3}],
            "crew": [{"job": "Producer", "id": 7, "name": "Producer"},
                     {"job": "Director", "id": 8, "name": "Director"}]}})
        self.assertEqual(signals["origin_country"], ["IN"])
        self.assertEqual([p[:2] for p in signals["people"]], [("director", 8), ("actor", 2), ("actor", 3)])

    def test_numeric_title_and_explicit_year(self):
        literal = film(42, title="Film 2008")
        dated = film(43, title="Film", release_date="2008-01-01")
        with patch.object(catalog, "fetch_page", side_effect=[([dated], 1), ([literal], 1), ([dated], 1)]):
            search = catalog.search_movies.__wrapped__
            self.assertEqual(list(search("Film 2008", DAY, 1, "dummy")[0]), [42, 43])
            self.assertEqual(list(search("Film (2008)", DAY, 1, "dummy")[0]), [43])
