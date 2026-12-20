"""Exercise finder constraints and ranking without a model download or TMDB token."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np
import requests
from streamlit.testing.v1 import AppTest

from outputs import discovery, meaning, movie_finder as ai, personalization, recent_movies as tm

DAY = date(2026, 1, 12)


def film(mid, title="Sample", **kwargs):
    return {"id": mid, "title": title, "release_date": "2023-08-10", "genre_ids": [28, 35],
            "vote_count": 150, "vote_average": 7.4, "original_language": "ta",
            "overview": "A family adventure", **kwargs}


class RequestTests(unittest.TestCase):
    def test_example_and_exact_reference_disambiguation(self):
        plan = ai.parse(ai.EXAMPLES["Like Jailer"], DAY)
        self.assertEqual((plan.title, plan.language, plan.include), ("Jailer", "ta", (28, 35)))
        results = {1: film(1, "Jailer 2"), 2: film(2, "Jailer", original_language="ml", vote_count=9999),
                   3: film(3, "Jailer")}
        with patch.object(tm, "search_movies", return_value=(results, 1)):
            self.assertEqual(ai.lookup(plan, DAY, "")["id"], 3)
            with self.assertRaises(ai.Guidance):
                ai.lookup(ai.parse("Like Jail", DAY), DAY, "")

    def test_first_person_genre_preferences_are_not_titles(self):
        p = ai.parse("I like Tamil action comedies from India after 2015", DAY)
        self.assertEqual((p.title, p.language, p.country, p.include, p.start),
                         ("", "ta", "IN", (28, 35), date(2016, 1, 1)))
        self.assertEqual(ai.parse("We really like Japanese animation", DAY).include, (16,))
        self.assertEqual(ai.parse("I like Jailer", DAY).title, "Jailer")
        self.assertEqual(ai.parse('I like "American Gangster"', DAY).title, "American Gangster")

    def test_preferences_and_comparisons_can_be_combined(self):
        p = ai.parse("I like Tamil comedies like Jailer from India and no horror", DAY)
        self.assertEqual((p.title, p.country, p.include, p.exclude), ("Jailer", "IN", (35,), (27,)))
        p = ai.parse("Movies like Jailer from 2019 to 2022", DAY)
        self.assertEqual((p.title, p.start.year, p.end.year), ("Jailer", 2019, 2022))
        self.assertEqual(ai.parse("Movies like The Man from Earth", DAY).title, "The Man from Earth")

    def test_title_year_is_not_a_release_filter(self):
        p = ai.parse('A movie like "Jailer (2023)" in Tamil after 2018', DAY)
        self.assertEqual((p.title, p.start, p.end), ("Jailer (2023)", date(2019, 1, 1), DAY))
        self.assertEqual(ai.parse("Movies like The Fast and the Furious", DAY).title, "The Fast and the Furious")
        self.assertEqual(ai.parse("I'd like a Japanese animated film", DAY).language, "ja")

    def test_strict_time_limits_and_compact_units(self):
        for phrase, cap in (("under two hours", 119), ("up to 2h 30m", 150),
                            ("under 2h30m", 149), ("90 minutes or less", 90),
                            ("no more than 1.5 hours", 90), ("shorter than 90 mins", 89)):
            with self.subTest(phrase=phrase):
                self.assertEqual(ai.parse("Japanese anime " + phrase, DAY).minutes, cap)

    def test_time_limits_after_a_duration(self):
        for phrase, cap in (("Japanese movies two hours or less", 120),
                            ("Tamil movies 1h30m or shorter", 90),
                            ("A comedy one hour and 45 minutes max", 105),
                            ("English films 1.5 hours or less", 90),
                            ("A 90-minute comedy or shorter", 90)):
            with self.subTest(phrase=phrase):
                self.assertEqual(ai.parse(phrase, DAY).minutes, cap)
        self.assertEqual(ai.parse("A thriller about the last two hours of a flight", DAY).minutes, 0)

    def test_two_year_limits_keep_their_individual_boundaries(self):
        for clause, first, last in (("after 2015 and before 2020", 2016, 2019),
                                    ("before 2020 but after 2015", 2016, 2019),
                                    ("from 2015 to 2020", 2015, 2020),
                                    ("since 2015 and before 2020", 2015, 2019),
                                    ("2015–2020", 2015, 2020),
                                    ("after 2015 through 2020", 2016, 2020)):
            with self.subTest(clause=clause):
                p = ai.parse("Tamil thrillers " + clause, DAY)
                self.assertEqual((p.start, p.end), (date(first, 1, 1), date(last, 12, 31)))
        with self.assertRaises(ai.Guidance):
            ai.parse("Movies after 2019 and before 2020", DAY)

    def test_ages_decades_and_negations(self):
        p = ai.parse("A Tamil comedy or thriller from the 2010s, no horror or crime", DAY)
        self.assertEqual((p.start, p.end), (date(2010, 1, 1), date(2019, 12, 31)))
        self.assertTrue(p.any_genre)
        self.assertEqual(p.exclude, (27, 80))
        self.assertTrue(ai.matches(film(1, genre_ids=[53], release_date="2017-05-15"), p))
        self.assertFalse(ai.matches(film(1, genre_ids=[53, 80], release_date="2017-05-15"), p))
        self.assertFalse(ai.matches(film(1), p))

    def test_conflicts_and_unsupported_content_guarantees(self):
        for text in ("", "recommend a movie", "horror but no horror", "Tamil and Hindi comedies",
                     "Movies before 2000", "action after 2032", "a drama with no violence"):
            with self.subTest(text=text), self.assertRaises(ai.Guidance):
                ai.parse(text, DAY)

    def test_filters_are_sent_and_checked_locally(self):
        with patch.object(tm, "fetch_page", return_value=([film(1)], 1)) as get:
            found = ai.candidates.__wrapped__("ta", "IN", "28,35", "27", "2000-01-01",
                                               str(DAY), 119, 1, "", "test")
        self.assertEqual(get.call_args.args[1]["with_genres"], "28,35")
        self.assertEqual(get.call_args.args[1]["with_runtime.lte"], 119)
        self.assertEqual(get.call_args.args[1]["without_genres"], "27")
        self.assertEqual(found[0]["origin_country"], ["IN"])
        p = ai.parse("Indian Tamil action comedy without horror", DAY)
        self.assertTrue(ai.matches(found[0], p))
        for fields in (dict(genre_ids=[35]), dict(genre_ids=[28, 35, 27]),
                       dict(original_language="en"), dict(origin_country=["UK"])):
            self.assertFalse(ai.matches(dict(found[0], **fields), p))


class FinderTests(unittest.TestCase):
    def test_dates_are_not_used_as_story_match_explanations(self):
        p = ai.parse("Tamil thrillers after 2015 and before 2020", DAY)
        row = film(1, genre_ids=[53], overview="After dark the crew races to get home before sunrise.")
        with patch.object(meaning, "similarity", return_value=[[0.6]]):
            _, reasons, _ = ai.score([row], p, None, set(), set(), {}, None)
        self.assertNotIn("Matching words", reasons["1"][1])

    def test_sentence_scores_reorder_equal_candidates(self):
        pair = [film(1), film(2)]
        p = ai.parse("Two strangers travel across a desert", DAY)
        with patch.object(meaning, "similarity", return_value=[[0.02, 0.84]]):
            ordered, _, semantic = ai.score(pair, p, None, set(), set(), {}, None)
        self.assertTrue(semantic)
        self.assertEqual([m["id"] for m in ordered], [2, 1])

    def test_private_prompt_does_not_enter_public_embedding_cache(self):
        encoder = object.__new__(meaning.Encoder)
        from threading import Lock
        from collections import OrderedDict
        encoder.lock, encoder.documents = Lock(), OrderedDict()
        encoder.encode = Mock(side_effect=lambda texts: np.ones((len(texts), 2)))
        encoder.compare(["viewer query"], ["public summary"])
        encoder.compare(["second query"], ["public summary"])
        self.assertEqual(list(encoder.documents), ["public summary"])
        self.assertEqual(encoder.encode.call_count, 3)

    def test_reference_watched_rated_and_wrong_genre_excluded_from_all_sources(self):
        rows = [film(1, "Jailer"), film(2), film(3), film(4, genre_ids=[28]), film(5)]
        details = {"related": [film(3), film(6, original_language="en"), film(7)]}
        with (ThreadPoolExecutor(4) as pool, patch.object(meaning, "prepare"),
              patch.object(meaning, "similarity", return_value=None),
              patch.object(ai, "lookup", return_value=rows[0]), patch.object(ai, "candidates", return_value=rows),
              patch.object(tm, "film_details", return_value=details)):
            result, _, meta = ai.find(ai.EXAMPLES["Like Jailer"], DAY, "", pool,
                                      {2: {"movie": rows[1], "stars": 3}}, {3})
        self.assertEqual({m["id"] for m in result}, {5, 7})
        self.assertEqual(meta["mode"], "Keyword matching")
        self.assertIn("unavailable", meta["warning"])

    def test_runtime_checks_and_unknown_lengths(self):
        with (ThreadPoolExecutor(8) as pool, patch.object(meaning, "prepare"),
              patch.object(meaning, "similarity", return_value=[[0.5] * 3]),
              patch.object(ai, "candidates", return_value=[film(1), film(2), film(3)]),
              patch.object(tm, "movie_minutes", side_effect=lambda mid, _: {1:119, 2:120}.get(mid))):
            films, _, info = ai.find("Tamil movies under 2 hours", DAY, "", pool, {}, set())
        self.assertEqual(info["mode"], "MiniLM semantic search")
        self.assertEqual([(m["id"], m["verified_minutes"]) for m in films], [(1, 119)])

    def test_failure_and_empty_result_are_distinct(self):
        with (ThreadPoolExecutor(4) as pool, patch.object(meaning, "prepare"),
              patch.object(ai, "candidates", return_value=[]) as fetch):
            rows, _, info = ai.find("Japanese anime", DAY, "", pool, {}, set())
            self.assertFalse(rows)
            self.assertIn("No unseen", info["message"])
            fetch.side_effect = requests.Timeout()
            with self.assertRaises(requests.RequestException):
                ai.find("Japanese anime", DAY, "", pool, {}, set())

    def test_damaged_download_is_rejected_before_loading(self):
        with patch.object(meaning.requests, "get", return_value=Mock(content=b"not a model")):
            with self.assertRaises(ValueError):
                meaning.asset("tokenizer.json")

    def test_streamlit_only_loads_ai_when_requested_and_keeps_recommendations_explainable(self):
        source = Path(__file__).resolve().parents[1] / "outputs/app.py"
        with (patch.dict(os.environ, TMDB_READ_TOKEN="offline-fixture"),
              patch.dict(sys.modules, movie_finder=ai, discovery=discovery, personalization=personalization,
                         recent_movies=tm), patch.object(discovery, "page", return_value=[]),
              patch.object(tm, "discover", return_value=([film(1)], 1)),
              patch.object(meaning, "prepare") as prepare,
              patch.object(meaning, "similarity", return_value=[[0.8]]),
              patch.object(ai, "candidates", return_value=[film(1)])):
            app = AppTest.from_file(str(source), default_timeout=12).run()
            self.assertFalse(app.exception)
            prepare.assert_not_called()
            app.session_state["view"] = "ask"
            app.session_state["ask_text"] = "Tamil action"
            app.run()
            self.assertFalse(app.exception)
            catalog = app.session_state["catalog"]
            self.assertEqual(catalog["items"], [1])
            self.assertIn("1", catalog["reasons"])
            self.assertEqual(catalog["ask"]["filters"], ["Tamil", "Action"])
            self.assertEqual(catalog["ask"]["mode"], "MiniLM semantic search")
