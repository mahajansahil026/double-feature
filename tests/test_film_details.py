"""Movie details checks with no TMDB requests or credentials."""

from datetime import date
import unittest
from unittest.mock import patch

import requests

from outputs import recent_movies as movies


def entry(mid, language="ta", released="2023-03-01", **extra):
    return dict(id=mid, title=str(mid), original_language=language,
                release_date=released, **extra)


def video(key, code="ta", **extra):
    return {"key": key, "site": "YouTube", "type": "Trailer", "iso_639_1": code,
            "official": True, **extra}


class FilmDetails(unittest.TestCase):
    def details(self, **fields):
        with patch.object(movies, "fetch_json", return_value={"id": 9, **fields}) as fetch:
            result = movies.film_details.__wrapped__(9, "ta", date(2026, 12, 19), "dummy")
            fetch.assert_called_once()
            self.assertEqual(fetch.call_args.args[0], "movie/9")
            self.assertEqual(fetch.call_args.args[1]["include_video_language"], "ta,en,null")
            return result

    def test_optional_sections(self):
        result = self.details(credits=None, videos={"results": None}, runtime=0)
        self.assertEqual(result, {"directors": [], "cast": [], "runtime": None,
                                  "trailers": [], "related": []})

    def test_credits(self):
        person = {"name": "Director A", "job": "Director"}
        cast = [{"id": 5, "name": "Anya", "character": "Meena"}]
        result = self.details(runtime=165, credits={
            "crew": [person, person, {"job": "Producer", "name": "Producer A"},
                     {"job": "Director", "name": "Director B"}],
            "cast": [*cast, None, *cast, {}],
        })
        self.assertEqual(result["directors"], ["Director A", "Director B"])
        self.assertEqual(result["runtime"], 165)
        self.assertEqual(result["cast"], [{"name": "Anya", "role": "Meena", "photo": None}])

    def test_trailers(self):
        clips = [video("english0000", "en"), video("example_tam"), video("example_tam"),
                 video("tok/invalid"), video("clip_______", type="Clip"),
                 video("bad________", site="Unknown"), video("https://x.y"),
                 video("promo______", name="特報"), video("12345", site="Vimeo", official=False)]
        urls = [item["url"] for item in movies.trailers(clips, "ta")]
        self.assertEqual(urls, ["https://www.youtube.com/watch?v=example_tam",
                                "https://www.youtube.com/watch?v=english0000",
                                "https://vimeo.com/12345"])

    def test_release_range_and_language(self):
        result = self.details(
            recommendations={"results": [entry(1, "en"), entry(9), entry(2), entry(3, adult=True)]},
            similar={"results": [entry(2), entry(4, released="1999-12-31"), entry(5, video=True),
                                 entry(6, released="2000-01-01"), entry(7, released="2026-12-20"),
                                 entry(8, released="2026-12-19"), None, entry("bad id")]},
        )
        self.assertEqual([m["id"] for m in result["related"]], [2, 6, 8, 1])

    def test_wrong_movie(self):
        with self.assertRaises(requests.RequestException):
            self.details(id=3)
