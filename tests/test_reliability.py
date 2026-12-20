"""Offline checks for malformed replies, outages and retry behavior."""

from datetime import date
import unittest
from unittest.mock import Mock, patch

import requests

from outputs import recent_movies as movies


def response(status, payload=None):
    reply = Mock(status_code=status)
    reply.json.return_value = payload or {"id": 1}
    if status >= 400:
        reply.raise_for_status.side_effect = requests.HTTPError(response=reply)
    return reply


class ServiceTests(unittest.TestCase):
    def test_failover(self):
        for failure in (requests.ConnectTimeout(), requests.ConnectionError(), response(503)):
            with patch.object(movies.requests, "get", side_effect=[failure, response(200)]) as get:
                self.assertEqual(movies.fetch_json("movie/1", {}, "dummy"), {"id": 1})
                self.assertEqual(get.call_count, 2)
                self.assertEqual(get.call_args.args[0], "https://api.themoviedb.org/3/movie/1")
                self.assertNotIn("dummy", str(get.call_args.kwargs["params"]))

    def test_no_retry_on_authorization_or_rate_limit(self):
        for status in (401, 403, 404, 429):
            with patch.object(movies.requests, "get", return_value=response(status)) as get:
                with self.assertRaises(requests.HTTPError):
                    movies.fetch_json("movie/1", {}, "dummy")
                self.assertEqual(get.call_count, 1)

    def test_bad_pages(self):
        for payload in ({"results": 1, "total_pages": 4}, {"results": [], "total_pages": -1},
                        {"results": [], "total_pages": True}):
            with patch.object(movies, "fetch_json", return_value=payload):
                with self.assertRaises(requests.RequestException):
                    movies.fetch_page("search/movie", {}, "dummy")

    def test_optional_fields_and_duplicates(self):
        row = {"id": 12, "title": "Sample", "original_language": "ta",
               "release_date": "2010-01-02", "genre_ids": [12, [], None],
               "overview": [], "vote_count": "many", "popularity": float("nan"),
               "vote_average": float("inf"), "poster_path": {}}
        items = movies.filtered([None, row, dict(row, title="Duplicate")], date(2026, 1, 1))
        self.assertEqual(list(items), [12])
        movie = items[12]
        self.assertEqual(movie["title"], "Sample")
        self.assertEqual(movie["genre_ids"], [12])
        self.assertNotIn("poster_path", movie)
        self.assertNotIn("overview", movie)
        for name in ("popularity", "vote_count", "vote_average"):
            self.assertEqual(movie[name], 0)
        self.assertEqual(row["vote_count"], "many")

    def test_bad_credits(self):
        payload = {"id": 7, "credits": {
            "crew": [{"job": "Director", "name": ["bad"]}],
            "cast": [{"id": [], "name": "Lead"}, {"name": 47}]}}
        with patch.object(movies, "fetch_json", return_value=payload):
            result = movies.film_details.__wrapped__(7, "ta", date(2026, 1, 1), "dummy")
        self.assertEqual(result["directors"], [])
        self.assertEqual([person["name"] for person in result["cast"]], ["Lead"])
