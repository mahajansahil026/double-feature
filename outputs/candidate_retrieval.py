"""Build candidate pools and measure incremental validation coverage."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

from collaborative_recommender import collaborative_scores
from genre_recommender import genre_scores, load_genres
from popularity_baseline import fit_popularity, read_rows


def shortlist(profile, excluded, popularity, neighbors, genres):
    cf = collaborative_scores(profile, neighbors)
    genre = genre_scores(profile, genres, popularity)
    eligible = [m for m in popularity if m not in excluded]
    cf_rank = sorted(eligible, key=lambda m: cf.get(m, 0), reverse=True)
    cf_top = [m for m in cf_rank[:100] if cf.get(m, 0) > 0]
    genre_rank = sorted(eligible, key=lambda m: genre.get(m, 0), reverse=True)
    genre_top = [m for m in genre_rank[:100] if genre.get(m, 0) > 0]
    cf_set, genre_set = set(cf_top), set(genre_top)
    pool = list(dict.fromkeys(cf_top + genre_top + eligible))[:200]
    candidates = [
        {"movie_id": m, "collaborative_score": cf.get(m, 0), "genre_score": genre.get(m, 0),
         "from_collaborative": m in cf_set, "from_genre": m in genre_set,
         "popularity_fill": m not in cf_set and m not in genre_set}
        for m in pool
    ]
    return candidates, cf_set, genre_set, set(cf_rank[:200])


def run(directory, data):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    popularity = fit_popularity(read_rows(directory / "retrieval.jsonl.gz"), manifest)
    catalog = set(popularity)
    neighbors = dict(read_rows(directory / "neighbors.jsonl.gz"))
    genres = load_genres(data / "movies.dat")
    stats = defaultdict(Counter)
    for window in ("ranker_training", "validation"):
        output = directory / f"{window}_candidates.jsonl.gz"
        with gzip.open(output, "wt", encoding="utf-8") as stream:
            for q in read_rows(directory / f"{window}.jsonl.gz"):
                excluded = set(q["exclude_movie_ids"])
                candidates, cf, genre, cf200 = shortlist(q["profile"], excluded, popularity, neighbors, genres)
                pool = {c["movie_id"] for c in candidates}
                if len(candidates) != len(pool) or len(pool) != min(200, len(catalog - excluded)) or not pool <= catalog - excluded:
                    raise ValueError("Invalid candidate pool")
                stream.write(json.dumps({"user_id": q["user_id"], "candidates": candidates}, separators=(",", ":")) + "\n")
                if window == "validation":
                    favorites = set(q["favorite_ids"])
                    hits = favorites & pool
                    extra = favorites & (genre - cf)
                    fill = favorites & (pool - cf - genre)
                    if len(hits) != len(favorites & cf) + len(extra) + len(fill):
                        raise ValueError("Source attribution did not reconcile")
                    s = stats[q["group"]]
                    s["viewers"] += 1
                    s["combined"] += len(hits) / len(favorites)
                    s["cf200"] += len(favorites & cf200) / len(favorites)
                    s["genre adds"] += len(extra)
                    s["benefit"] += bool(extra)
                    s["genre beyond 200"] += len(extra - cf200)
                    s["fill"] += len(fill)
    lines = ["# Double Feature — Candidate retrieval validation", "",
             "Take up to 100 positive-score collaborative and 100 positive-score genre candidates, "
             "merge duplicates, and fill from training popularity to 200. Popularity breaks score ties. "
             "The equal-budget comparator takes 200 collaborative candidates with popularity fallback.", "",
             "| Group | Viewers | Collaborative Recall@200 | Combined Recall@200 | Genre additions over collaborative 100 | Viewers gaining | Genre additions outside collaborative 200 | Popularity-fill favorites |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for group, s in stats.items():
        n = s["viewers"]
        lines.append(f"| {group} | {n} | {s['cf200']/n:.4%} | {s['combined']/n:.4%} | {s['genre adds']} | {s['benefit']} | {s['genre beyond 200']} | {s['fill']} |")
    lines.extend(["", "Recall is averaged per viewer over all eligible held-out favorites. Each extra favorite is a "
                  "viewer–movie pair. Genre credit requires a positive genre score and excludes overlaps with the "
                  "collaborative first-stage pool. Popularity fill receives separate credit. Gross additions do not "
                  "account for favorites displaced at the 200-movie limit.", "",
                  "Saved candidate IDs, both model scores and source flags for ranker training and validation. "
                  "All lists passed size, uniqueness, catalog and profile-exclusion checks.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("CANDIDATE_RESULTS.md"))
    args = parser.parse_args()
    report = run(args.evaluation_dir, args.data_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
