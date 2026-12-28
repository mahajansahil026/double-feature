"""Compare paired genre ablations, attribute misses, and record the final model."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import lightgbm as lgb
import numpy as np

from movielens_step1 import load_movie_titles
from train_ranker import (BOOST_ROUNDS, FEATURES, PARAMETERS, examples, fit_popularity,
                          load_genres, read_rows, score_at_k)


def review(directory, data, models):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    retrieval = directory / "retrieval.jsonl.gz"
    popularity = fit_popularity(read_rows(retrieval), manifest)
    votes = Counter(m for _, m, stars, _ in read_rows(retrieval) if stars >= 4)
    inputs = popularity, votes, dict(read_rows(directory / "neighbors.jsonl.gz")), load_genres(data / "movies.dat")
    train = examples(directory, "ranker_training", *inputs)["Collaborative"]
    valid = examples(directory, "validation", *inputs)["Collaborative"]
    users = [q["user_id"] for q in read_rows(directory / "validation.jsonl.gz")]
    titles = load_movie_titles(data / "movies.dat")
    x = np.concatenate([row[1] for row in train])
    labels = [int(m in fav) for ids, _, fav, _ in train for m in ids]
    sizes = [len(row[0]) for row in train]
    batch = np.concatenate([row[1] for row in valid])
    metrics = defaultdict(list)
    misses = defaultdict(Counter)
    cases = defaultdict(dict)
    paths = {"With genre": models / "collaborative_ranker.txt",
             "Without genre": models / "collaborative_no_genre.txt"}
    for variant, path in paths.items():
        cols = [i for i, f in enumerate(FEATURES) if variant == "With genre" or f != "genre_score"]
        names = [FEATURES[i] for i in cols]
        dataset = lgb.Dataset(x[:, cols], label=labels, group=sizes, feature_name=names)
        fitted = lgb.train(PARAMETERS, dataset, num_boost_round=BOOST_ROUNDS)
        if variant == "Without genre":
            fitted.save_model(str(path))
        saved = lgb.Booster(model_file=str(path))
        scores = saved.predict(batch[:, cols], num_threads=2)
        np.testing.assert_array_equal(scores, fitted.predict(batch[:, cols], num_threads=2))
        offset = 0
        for user, (ids, _, favorites, group) in zip(users, valid, strict=True):
            order = np.argsort(-scores[offset:offset+len(ids)], kind="stable")
            offset += len(ids)
            ranked = [ids[i] for i in order]
            top = ranked[:10]
            metrics[variant, group].append(score_at_k(top, favorites))
            counts = misses[variant, group]
            retrieved = favorites.intersection(ids)
            hits = favorites.intersection(top)
            counts.update(total=len(favorites), outside=len(favorites-retrieved),
                          below=len(retrieved-hits), hits=len(hits))
            sample = cases[variant, group]
            if favorites-retrieved and "retrieval" not in sample:
                sample["retrieval"] = f"Viewer {user}: {titles[min(favorites-retrieved)]} fell outside the shortlist."
            if retrieved-hits and "ranking" not in sample:
                pos = next(i for i in range(10, len(ranked)) if ranked[i] in favorites)
                sample["ranking"] = f"Viewer {user}: {titles[ranked[pos]]} ranked {pos+1}."
    groups = ("Returning", "Five-rating")
    # Equal group weight keeps the larger returning cohort from determining selection alone.
    def selection_score(variant):
        return np.mean([np.mean([m[1] for m in metrics[variant, g]]) for g in groups])

    winner = max(paths, key=selection_score)
    path = paths[winner]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    lines = ["# Double Feature — Validation review and final configuration", "",
             "Selection criterion: mean validation NDCG@10 within each cohort, then equal weight across the two cohorts. "
             "Both models use the same training requests, labels, shortlist, settings and popularity tie-breaks. "
             "The four-feature refit reproduced the Phase 8 predictions exactly.", "",
             "| Group | Ranker | Viewers | Recall@10 | NDCG@10 | Viewers with hits |",
             "|---|---|---:|---:|---:|---:|"]
    for group in groups:
        for variant in paths:
            recall, ndcg, hit = zip(*metrics[variant, group])
            lines.append(f"| {group} | {variant} | {len(hit)} | {np.mean(recall):.4%} | {np.mean(ndcg):.5f} | {sum(hit)} |")
    lines.extend(["", "## Favorite-level diagnosis", "",
                  "Each count represents one viewer–movie pair. A viewer may have both kinds of miss.", "",
                  "| Group | Ranker | Eligible favorites | Outside top 200 | At ranks 11–200 | Top-ten hits |",
                  "|---|---|---:|---:|---:|---:|"])
    for group in groups:
        for variant in paths:
            c = misses[variant, group]
            assert c["total"] == c["outside"] + c["below"] + c["hits"]
            lines.append(f"| {group} | {variant} | {c['total']} | {c['outside']} | {c['below']} | {c['hits']} |")
    lines.extend(["", "Examples for the selected model:", ""])
    for group in groups:
        for case in cases[winner, group].values():
            lines.append(f"- {group}, {case}")
    features = lgb.Booster(model_file=str(path)).feature_name()
    lines.extend(["", "## Freeze for final testing", "",
                  f"Selected **{winner}**. Equal-cohort NDCG@10 was " +
                  ", ".join(f"{v.lower()} {selection_score(v):.5f}" for v in paths) + ".",
                  "", f"Use the saved weights in `work/models/{path.name}` (SHA-256 `{digest}`).",
                  f"Feature order: {', '.join(features)}. LightGBM {lgb.__version__}, {BOOST_ROUNDS} rounds.",
                  "", "Use the Phase 3 catalog and reserved viewer assignments, the saved 50-neighbor index, "
                  "and the Phase 7 collaborative top 200 with training-popularity fallback. Exclude all profile "
                  "movies (all five seeds in the seed-size experiment), rank candidates with the frozen weights, "
                  "break score ties by training popularity then movie ID, and return ten. Apply the original "
                  "per-viewer binary NDCG and recall definitions to eligible future favorites. Use this single "
                  "configuration for both cohorts without refitting on validation.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("VALIDATION_REVIEW.md"))
    args = parser.parse_args()
    report = review(args.evaluation_dir, args.data_dir, args.model_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
