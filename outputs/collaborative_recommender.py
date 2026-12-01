"""Fit movie neighbors on shared retrieval data and compare three recommenders."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from heapq import nlargest
from math import sqrt
from pathlib import Path
from statistics import mean

from genre_recommender import load_genres, recommend_genre
from popularity_baseline import fit_popularity, read_rows, recommend_popular, score_at_k


def fit_neighbors(rows, popularity, limit=50):
    # A set bit identifies a viewer who liked the movie. Intersection counts
    # give the dot product of two binary movie vectors without a dense matrix.
    audiences = Counter()
    viewer_bits = {}
    for user, movie, stars, _ in rows:
        if stars >= 4:
            position = viewer_bits.setdefault(user, len(viewer_bits))
            audiences[movie] |= 1 << position
    active = [(movie, audiences[movie], audiences[movie].bit_count())
              for movie in popularity if audiences[movie]]
    neighbors = {}
    for movie, viewers, size in active:
        candidates = []
        for other, other_viewers, other_size in active:
            if other == movie:
                continue
            common = (viewers & other_viewers).bit_count()
            if common:
                candidates.append((other, common / sqrt(size * other_size)))
        neighbors[movie] = nlargest(limit, candidates, key=lambda pair: pair[1])
    return neighbors


def collaborative_scores(profile, neighbors):
    scores = Counter()
    for movie, stars, _ in profile:
        if stars >= 4:
            for candidate, similarity in neighbors.get(movie, ()):
                scores[candidate] += similarity
    return scores


def recommend_collaborative(profile, neighbors, popularity, excluded, k=10):
    scores = collaborative_scores(profile, neighbors)
    ranking = sorted(popularity, key=scores.__getitem__, reverse=True)
    return recommend_popular(ranking, excluded, k)


def evaluate(directory, data):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    retrieval = directory / "retrieval.jsonl.gz"
    popularity = fit_popularity(read_rows(retrieval), manifest)
    neighbors = fit_neighbors(read_rows(retrieval), popularity)
    with gzip.open(directory / "neighbors.jsonl.gz", "wt", encoding="utf-8") as stream:
        for movie, pairs in neighbors.items():
            stream.write(json.dumps([movie, pairs]) + "\n")
    genres = load_genres(data / "movies.dat")
    catalog = set(popularity)
    metrics = defaultdict(list)
    fallback = Counter()
    seen = set()
    for query in read_rows(directory / "validation.jsonl.gz"):
        user, group = query["user_id"], query["group"]
        profile = query["profile"]
        excluded = set(query["exclude_movie_ids"])
        favorites = set(query["favorite_ids"])
        if (user in seen or not favorites or not favorites <= catalog - excluded
                or any(m not in excluded or t >= query["cutoff"] for m, _, t in profile)):
            raise ValueError(f"Invalid validation query for viewer {user}")
        seen.add(user)
        predictions = {
            "Popularity": recommend_popular(popularity, excluded),
            "Genre": recommend_genre(profile, genres, popularity, excluded),
            "Collaborative": recommend_collaborative(profile, neighbors, popularity, excluded),
        }
        scores = collaborative_scores(profile, neighbors)
        fallback_slots = sum(movie not in scores for movie in predictions["Collaborative"])
        if fallback_slots:
            fallback[group, "any"] += 1
            fallback[group, "full"] += fallback_slots == 10
        for name, movies in predictions.items():
            if len(movies) != 10 or len(set(movies)) != 10 or not set(movies) <= catalog - excluded:
                raise ValueError(f"Invalid {name} recommendations for viewer {user}")
            metrics[group, name].append(score_at_k(movies, favorites))
    lines = ["# Double Feature — Collaborative filtering validation", "",
             "Shared retrieval-training ratings of four or five stars define binary movie audiences. "
             "Each movie retains up to 50 neighbors with positive cosine similarity. "
             "Sum neighbor scores across liked profile movies. Training popularity breaks ties and fills empty slots.", "",
             "| Group | Model | Viewers | Recall@10 | NDCG@10 | Viewers with a hit |",
             "|---|---|---:|---:|---:|---:|"]
    for group in ("Returning", "Five-rating"):
        for name in ("Popularity", "Genre", "Collaborative"):
            recall, ndcg, hit = zip(*metrics[group, name])
            lines.append(f"| {group} | {name} | {len(hit)} | {mean(recall):.4%} | {mean(ndcg):.5f} | {sum(hit)} |")
    lines.extend(["", f"Verified unique, eligible and unseen recommendations for each model on all {len(seen)} viewers. "
                  "Recall and binary NDCG are averaged per viewer. A hit is at least one future favorite in the top ten.", ""])
    for group in ("Returning", "Five-rating"):
        lines.append(f"- {group}: {fallback[group, 'any']} lists needed popularity fill, "
                     f"including {fallback[group, 'full']} entirely supplied by popularity.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("COLLABORATIVE_RESULTS.md"))
    args = parser.parse_args()
    report = evaluate(args.evaluation_dir, args.data_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
