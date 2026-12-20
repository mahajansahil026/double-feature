"""Exercise the same Streamlit entry point as production with a synthetic catalog."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from outputs import discovery, personalization, recent_movies


def example_market(country, language, *args):
    offset = {"IN": 100, "JP": 200, "US": 300}[country]
    # Include a co-production outside the initial mixed list in every market.
    ids = [offset + i for i in range(12)] + [900]
    return [dict(id=mid, title=f"Film {mid}", original_language=language or "ta",
                 release_date="2023-05-26", genre_ids=[28]) for mid in ids], 1


class HomeTests(unittest.TestCase):
    def render(self, provider):
        source = Path(__file__).resolve().parents[1] / "outputs" / "app.py"
        with (patch.dict(os.environ, TMDB_READ_TOKEN="offline-fixture"),
              patch.dict(sys.modules, discovery=discovery, personalization=personalization, recent_movies=recent_movies),
              patch.object(discovery, "page", return_value=[]),
              patch.object(recent_movies, "discover", side_effect=provider)):
            app = AppTest.from_file(str(source), default_timeout=15).run()
        self.assertFalse(app.exception)
        return app.session_state["catalog"]

    def test_new_viewer_has_unique_shelves(self):
        catalog = self.render(example_market)
        rows = catalog["shelves"]
        self.assertEqual([r["title"] for r in rows],
                         ["Popular now", "Indian cinema", "From Japan", "Hollywood"])
        ids = [mid for row in rows for mid in row["items"]]
        self.assertEqual(len(ids), 37)
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(len(rows[0]["items"]), 18)

    def test_no_candidates(self):
        catalog = self.render(lambda *args: ([], 0))
        self.assertEqual(catalog["shelves"], [])
        self.assertEqual(catalog["hero"], [])
