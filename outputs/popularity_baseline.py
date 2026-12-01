"""Fit a popularity baseline on retrieval data and evaluate the validation queries."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from itertools import islice
from math import log2
from pathlib import Path
from statistics import mean


def read_rows(path):
    with gzip.open(path, "rt", encoding="utf-8") as source:
        for line in source:
            yield json.loads(line)


def fit_popularity(rows, manifest):
    counts = Counter()
    catalog = set(manifest["catalog"])
    observed = set()
    for user, movie, stars, timestamp in rows:
        if manifest["assignment"][str(user)] != "Returning" or timestamp > manifest["retrieval_last_timestamp"]:
            raise ValueError("Reserved viewer or late rating in retrieval training")
        observed.add(movie)
        if stars >= 4:
            counts[movie] += 1
    if observed != catalog:
        raise ValueError("Retrieval catalog differs from manifest")
    return sorted(catalog, key=lambda movie: (-counts[movie], movie))


def recommend_popular(ranking, excluded, k=10):
    excluded = set(excluded)
    return list(islice((movie for movie in ranking if movie not in excluded), k))


def score_at_k(recommended, favorites, k=10):
    discounts = [1 / log2(position + 2) for position in range(k)]
    hits = [i for i, movie in enumerate(recommended[:k]) if movie in favorites]
    recall = len(hits) / len(favorites)
    ndcg = sum(discounts[i] for i in hits) / sum(discounts[:min(k, len(favorites))])
    return recall, ndcg, bool(hits)


def evaluate(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    catalog = set(manifest["catalog"])
    ranking = fit_popularity(read_rows(directory / "retrieval.jsonl.gz"), manifest)
    if recommend_popular(ranking, []) != ranking[:10]:
        raise ValueError("Empty-profile check failed")
    groups = defaultdict(list)
    evaluated = set()
    for row in read_rows(directory / "validation.jsonl.gz"):
        excluded = set(row["exclude_movie_ids"])
        profile = {movie for movie, _, _ in row["profile"]}
        favorites = set(row["favorite_ids"])
        movies = recommend_popular(ranking, excluded)
        if row["user_id"] in evaluated or not favorites or not favorites <= catalog - excluded:
            raise ValueError("Invalid validation query")
        evaluated.add(row["user_id"])
        if len(movies) != 10 or len(set(movies)) != 10 or not set(movies) <= catalog - (excluded | profile):
            raise ValueError("Invalid recommendation list")
        groups[row["group"]].append(score_at_k(movies, favorites))
    lines = ["# Double Feature — Popularity baseline", "",
             "Rank all retrieval-catalog movies by count of four- and five-star training ratings. "
             "Break ties by ascending movie ID and skip each viewer’s excluded movies.", "",
             "| Validation group | Viewers | Recall@10 | NDCG@10 | Viewers with a hit |",
             "|---|---:|---:|---:|---:|"]
    for group in ("Returning", "Five-rating"):
        scores = groups[group]
        recall, ndcg, hit = zip(*scores)
        lines.append(f"| {group} | {len(scores)} | {mean(recall):.4%} | {mean(ndcg):.5f} | {sum(hit)} |")
    lines.extend(["", "Recall and binary NDCG are averaged per eligible viewer. Recall uses all eligible held-out "
                  "favorites as its denominator. A hit means at least one such favorite appeared in the top ten.", "",
                  f"All {len(evaluated)} validation lists passed the checks for length, uniqueness, catalog membership "
                  "and profile exclusions. Training rows passed viewer-assignment and time-cutoff checks. "
                  "An empty profile returns the global top ten.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("BASELINE_RESULTS.md"))
    args = parser.parse_args()
    report = evaluate(args.evaluation_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
