"""India-only JustWatch listings. All tests use local fixtures."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import unittest
from unittest.mock import patch

import requests

from outputs import recent_movies as tm


LINK = "https://www.themoviedb.org/movie/42-film/watch?locale=IN"


def offer(pid, name, logo="/image.jpg"):
    return {"provider_id": pid, "provider_name": name, "logo_path": logo}


def payload(**fields):
    return {"results": {"IN": {"link": LINK, **fields},
                        "US": {"flatrate": [offer(99, "Another market")]}}}


class WatchTests(unittest.TestCase):
    def test_offers_keep_methods_separate_and_use_only_india(self):
        item = offer(1, "Store")
        result = tm.india_watch(payload(rent=[item], buy=[item], free=[offer(2, "Open")],
                                        ads=[offer(3, "Ads")], flatrate=[offer(4, "Plan")]), 42)
        self.assertEqual(result["link"], LINK)
        self.assertEqual([(g["label"], g["offers"][0]["name"]) for g in result["groups"]],
                         [("Free", "Open"), ("Free with ads", "Ads"), ("Subscription", "Plan"),
                          ("Rent", "Store"), ("Buy", "Store")])
        self.assertNotIn("Another market", str(result))

    def test_another_country_does_not_imply_india_availability(self):
        result = tm.india_watch({"results": {"US": {"free": [offer(1, "Free in US")]}}}, 42)
        self.assertEqual(result, {"link": "", "groups": [], "partial": False})
        self.assertEqual(tm.india_watch({"results": {}}, 42), result)

    def test_bad_responses_are_distinct_from_no_listings(self):
        for bad in (None, 5, [], {}, {"results": None}, {"results": {"IN": []}},
                    dict(payload(), id=51), payload(free=[{}]), payload(buy="bad")):
            with self.subTest(bad=bad):
                self.assertIsNone(tm.india_watch(bad, 42))

    def test_logo_optional_duplicate_entries_and_mixed_quality(self):
        result = tm.india_watch(payload(free=[offer(1, " Play  Now ", "https://bad.example/x"),
                                            offer(1, "Play"), offer(4, "PLAY NOW"),
                                            offer(3, "Music & TV"), None, offer(True, "Bad")]), 42)
        self.assertTrue(result["partial"])
        self.assertEqual(result["groups"][0]["offers"], [{"name": "Play Now", "logo": ""},
                                                         {"name": "Music & TV", "logo": "/image.jpg"}])

    def test_watch_link_must_match_market_film_and_site(self):
        for wrong in [LINK.replace("42", "420"), LINK.replace("IN", "GB"),
                      LINK.replace("www.", "fake."), LINK + "&redirect=elsewhere", [], None]:
            self.assertEqual(tm.india_watch(payload(link=wrong), 42)["link"], "")

    def test_appended_data_uses_one_movie_details_request(self):
        detail = {"id": 42, "watch/providers": payload(free=[offer(1, "Free films")])}
        with patch.object(tm, "fetch_json", return_value=detail) as fetch:
            result = tm.film_details.__wrapped__(42, "ja", date(2026, 1, 1), "fixture")
            fetch.assert_called_once()
            self.assertIn("watch/providers", fetch.call_args.args[1]["append_to_response"].split(","))
            self.assertEqual(result["watch"]["groups"][0]["label"], "Free")

    def test_direct_lookup_rejects_wrong_or_incomplete_records(self):
        for row in [dict(payload(), id=19), payload(), {"id": 42}]:
            with patch.object(tm, "fetch_json", return_value=row):
                with self.assertRaises(requests.RequestException):
                    tm.watch_providers.__wrapped__(42, "fixture")
        with patch.object(tm, "fetch_json", return_value=dict(payload(), id=42)) as fetch:
            self.assertEqual(tm.watch_providers.__wrapped__(42, "fixture")["link"], LINK)
            fetch.assert_called_once_with("movie/42/watch/providers", {}, "fixture")

    def test_one_failed_lookup_never_drops_another_movie_or_overwrites_data(self):
        def provider(mid, _token):
            if mid == 2:
                raise requests.Timeout()
            return {"groups": []}
        rows = [{"id": 1}, {"id": 2}, {"id": 3, "watch": {"groups": [], "link": LINK}}]
        with ThreadPoolExecutor(2) as pool, patch.object(tm, "watch_providers", side_effect=provider) as fetch:
            tm.add_watch(rows, "", pool)
            self.assertEqual(fetch.call_count, 2)
        self.assertEqual(rows, [{"id": 1, "watch": {"groups": []}}, {"id": 2},
                                {"id": 3, "watch": {"groups": [], "link": LINK}}])
