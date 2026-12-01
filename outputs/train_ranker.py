"""Train one LambdaRank model per candidate pool and evaluate both against a fixed blend."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import lightgbm as lgb
import numpy as np

from collaborative_recommender import collaborative_scores
from genre_recommender import genre_scores, load_genres
from popularity_baseline import fit_popularity, read_rows, score_at_k


FEATURES = ["collaborative_score", "genre_score", "positive_training_votes", "profile_size"]
PARAMETERS = dict(objective="lambdarank", learning_rate=0.05, num_leaves=15,
                  min_data_in_leaf=50, lambdarank_truncation_level=13, num_threads=2,
                  seed=42, deterministic=True, force_col_wise=True, verbosity=-1)
BOOST_ROUNDS = 100


def examples(directory, window, popularity, votes, neighbors, genres):
    pools = {"Collaborative": [], "Combined": []}
    catalog = set(popularity)
    queries = read_rows(directory / f"{window}.jsonl.gz")
    saved = read_rows(directory / f"{window}_candidates.jsonl.gz")
    for q, record in zip(queries, saved, strict=True):
        profile = q["profile"]
        excluded = set(q["exclude_movie_ids"])
        eligible = [m for m in popularity if m not in excluded]
        cf = collaborative_scores(profile, neighbors)
        gs = genre_scores(profile, genres, popularity)
        candidates = {row["movie_id"] for row in record["candidates"]}
        if record["user_id"] != q["user_id"] or not candidates <= catalog - excluded:
            raise ValueError("Saved shortlist and profile do not match")
        cf_pool = set(sorted(eligible, key=cf.__getitem__, reverse=True)[:200])
        for name, pool in (("Collaborative", cf_pool), ("Combined", candidates)):
            # Input order supplies the same popularity tie-break for both rankers.
            ids = [m for m in eligible if m in pool]
            if len(ids) != 200:
                raise ValueError("Expected 200 distinct candidates")
            x = np.array([[cf[m], gs.get(m, 0), votes[m], len(profile)] for m in ids], dtype=float)
            pools[name].append((ids, x, set(q["favorite_ids"]), q["group"]))
    return pools


def blend(x):
    scores = x[:, :2]
    span = np.ptp(scores, axis=0)
    scaled = (scores - scores.min(axis=0)) / np.where(span > 0, span, 1)
    return scaled.mean(axis=1)


def run(directory, data, model_dir):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    retrieval = directory / "retrieval.jsonl.gz"
    popularity = fit_popularity(read_rows(retrieval), manifest)
    votes = Counter(m for _, m, stars, _ in read_rows(retrieval) if stars >= 4)
    args = popularity, votes, dict(read_rows(directory / "neighbors.jsonl.gz")), load_genres(data / "movies.dat")
    train = examples(directory, "ranker_training", *args)
    valid = examples(directory, "validation", *args)
    model_dir.mkdir(exist_ok=True, parents=True)
    results = defaultdict(list)
    fit_details = []
    for pool, rows in train.items():
        x = np.concatenate([features for _, features, _, _ in rows])
        labels = [int(m in favorites) for ids, _, favorites, _ in rows for m in ids]
        sizes = [len(ids) for ids, _, _, _ in rows]
        dataset = lgb.Dataset(x, label=labels, group=sizes, feature_name=FEATURES)
        model = lgb.train(PARAMETERS, dataset, num_boost_round=BOOST_ROUNDS)
        path = model_dir / f"{pool.lower()}_ranker.txt"
        model.save_model(str(path))
        restored = lgb.Booster(model_file=str(path))
        batch = np.concatenate([features for _, features, _, _ in valid[pool]])
        predictions = restored.predict(batch, num_threads=2)
        np.testing.assert_array_equal(predictions, model.predict(batch, num_threads=2))
        offset = 0
        for ids, features, favorites, group in valid[pool]:
            learned = predictions[offset:offset + len(ids)]
            offset += len(ids)
            for method, scores in (("Blend", blend(features)), ("LightGBM", learned)):
                if not np.isfinite(scores).all():
                    raise ValueError("Nonfinite rank score")
                top = [ids[i] for i in np.argsort(-scores, kind="stable")[:10]]
                results[group, pool, method].append(score_at_k(top, favorites))
        fit_details.append(f"- {pool}: {len(rows)} training queries, {len(labels):,} candidates, "
                           f"{sum(labels):,} observed positive labels.")
    lines = ["# Double Feature — Top-ten validation results", "",
             "| Viewers | Candidate pool | Ranker | N | Recall@10 | NDCG@10 | Viewers with a hit |",
             "|---|---|---|---:|---:|---:|---:|"]
    for group in ("Returning", "Five-rating"):
        for pool in train:
            for method in ("Blend", "LightGBM"):
                rec, ndcg, hits = zip(*results[group, pool, method])
                lines.append(f"| {group} | {pool} | {method} | {len(rec)} | {mean(rec):.4%} | {mean(ndcg):.5f} | {sum(hits)} |")
    lines.extend(["", *fit_details, "",
                  "The fixed blend gives equal weight to collaborative and genre scores after per-query, "
                  "per-pool min–max scaling. A constant signal contributes zero. Each pool has its own "
                  "100-tree LambdaRank model with collaborative score, genre score, training popularity, and "
                  "profile size as features. Both methods break ties by training popularity. "
                  "Training groups are viewer requests. Validation metrics average over all eligible viewers "
                  "and all their eligible favorites, including favorites absent from retrieval. "
                  "Only ranker-training labels were used for fitting. Both saved models reproduced their "
                  "original validation predictions exactly.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("RANKER_RESULTS.md"))
    args = parser.parse_args()
    report = run(args.evaluation_dir, args.data_dir, args.model_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
