"""Evaluate genre cosine similarity and popularity on paired MovieLens profiles."""

import argparse
import json
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path
from statistics import mean

from popularity_baseline import fit_popularity, read_rows, recommend_popular, score_at_k


def load_genres(path):
    genres = {}
    with path.open(encoding="latin-1") as source:
        for line in source:
            movie, _, tags = line.rstrip("\r\n").split("::")
            genres[int(movie)] = tuple(sorted(set(tags.split("|"))))
    return genres


def genre_scores(profile, genres, catalog):
    # Summing liked movies' binary vectors gives the same cosine as averaging them.
    preference = Counter()
    for movie, stars, _ in profile:
        if stars >= 4:
            preference.update(genres[movie])
    if not preference:
        return {}
    norm = sqrt(sum(weight ** 2 for weight in preference.values()))
    scores_by_tags = {}
    scores = {}
    for movie in catalog:
        tags = genres[movie]
        if tags not in scores_by_tags:
            overlap = sum(preference[tag] for tag in tags)
            scores_by_tags[tags] = overlap / (norm * sqrt(len(tags)))
        scores[movie] = scores_by_tags[tags]
    return scores


def recommend_genre(profile, genres, popularity, excluded, k=10):
    scores = genre_scores(profile, genres, popularity)
    # Stable sorting preserves training popularity order for tied scores.
    ranking = sorted(popularity, key=scores.__getitem__, reverse=True) if scores else popularity
    return recommend_popular(ranking, excluded, k)


def evaluate(directory, data):
    genres = load_genres(data / "movies.dat")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    popularity = fit_popularity(read_rows(directory / "retrieval.jsonl.gz"), manifest)
    catalog = set(popularity)
    metrics = defaultdict(list)
    fallback = Counter()
    seen_users = set()
    example = None
    for query in read_rows(directory / "validation.jsonl.gz"):
        group, user = query["group"], query["user_id"]
        profile = query["profile"]
        excluded = set(query["exclude_movie_ids"])
        favorites = set(query["favorite_ids"])
        if (user in seen_users or not favorites or not favorites <= catalog - excluded
                or any(movie not in excluded or time >= query["cutoff"] for movie, _, time in profile)):
            raise ValueError(f"Invalid validation query for viewer {user}")
        seen_users.add(user)
        popular = recommend_popular(popularity, excluded)
        personal = recommend_genre(profile, genres, popularity, excluded)
        if not any(stars >= 4 for _, stars, _ in profile):
            fallback[group] += 1
            if personal != popular:
                raise ValueError("Fallback differs from popularity")
        for name, movies in (("Popularity", popular), ("Genre", personal)):
            if len(movies) != 10 or len(set(movies)) != 10 or not set(movies) <= catalog - excluded:
                raise ValueError(f"Invalid {name} list for viewer {user}")
            metrics[group, name].append(score_at_k(movies, favorites))
        if example is None and group == "Five-rating" and personal != popular:
            example = user, profile, personal

    lines = ["# Double Feature — Genre recommender validation", "",
             "Each 4- or 5-star profile rating contributes one vote to every genre of that movie. "
             "Cosine similarity ranks eligible movies against the resulting profile. Shared training popularity "
             "breaks ties and supplies the entire list for profiles with no liked movies.", "",
             "| Group | Model | Viewers | Mean Recall@10 | Mean NDCG@10 | Viewers with a hit |",
             "|---|---|---:|---:|---:|---:|"]
    for group in ("Returning", "Five-rating"):
        for name in ("Popularity", "Genre"):
            scores = metrics[group, name]
            recall, ndcg, hits = zip(*scores)
            lines.append(f"| {group} | {name} | {len(scores)} | {mean(recall):.4%} | {mean(ndcg):.5f} | {sum(hits)} |")
    lines.extend(["", f"All {len(seen_users)} viewers received two distinct-title lists of ten eligible, unseen movies. "
                  f"Popularity fallback applied to {fallback['Returning']} returning profiles and "
                  f"{fallback['Five-rating']} five-rating profiles. Both models used identical favorites and exclusions."])
    if example:
        from movielens_step1 import load_movie_titles
        titles = load_movie_titles(data / "movies.dat")
        user, profile, personal = example
        lines.extend(["", f"## Example from the five-rating group (viewer {user})", "",
                      "Profile in chronological order:", "",
                      *[f"- {titles[movie]} — {stars}/5 ({', '.join(genres[movie])})" for movie, stars, _ in profile],
                      "", "First three recommendations:", "",
                      *[f"- {titles[movie]} ({', '.join(genres[movie])})" for movie in personal[:3]]])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", required=True, type=Path)
    parser.add_argument("--data-dir", required=True, type=Path)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("GENRE_RESULTS.md"))
    args = parser.parse_args()
    report = evaluate(args.evaluation_dir, args.data_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
