"""Paired validation of mixed retrieval for returning viewers."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import lightgbm as lgb
import numpy as np

from final_evaluation import MODEL_HASH
from matrix_retrieval import retrieve
from train_ranker import (BOOST_ROUNDS, PARAMETERS, collaborative_scores, fit_popularity,
                          read_rows, score_at_k)


def experiment(directory, model_dir):
    manifest = json.loads((directory / "manifest.json").read_text())
    retrieval = directory / "retrieval.jsonl.gz"
    popularity = fit_popularity(read_rows(retrieval), manifest)
    votes = Counter(m for _, m, stars, _ in read_rows(retrieval) if stars >= 4)
    index = {m: i for i, m in enumerate(popularity)}
    neighbors = dict(read_rows(directory / "neighbors.jsonl.gz"))
    with np.load(model_dir / "matrix_retriever.npz") as archive:
        np.testing.assert_array_equal(archive["movie_ids"], popularity)
        basis = archive["basis"]
    frozen_path = model_dir / "collaborative_no_genre.txt"
    if hashlib.sha256(frozen_path.read_bytes()).hexdigest() != MODEL_HASH:
        raise ValueError("Unexpected frozen ranker")
    frozen = lgb.Booster(model_file=str(frozen_path))

    def requests(window):
        for q in read_rows(directory / f"{window}.jsonl.gz"):
            profile, excluded = q["profile"], set(q["exclude_movie_ids"])
            cf = collaborative_scores(profile, neighbors)
            if q["group"] == "Returning":
                base, mixed, _ = retrieve(profile, excluded, popularity, index, neighbors, basis)
            else:
                base = sorted((m for m in popularity if m not in excluded), key=cf.__getitem__, reverse=True)[:200]
                mixed = base
            pools = []
            for movies in (base, mixed):
                if len(set(movies)) != 200 or not set(movies).isdisjoint(excluded):
                    raise ValueError("Invalid shortlist")
                ids = sorted(movies, key=index.__getitem__)
                x = np.array([[cf[m], votes[m], len(profile)] for m in ids], dtype=float)
                pools.append((ids, x))
            yield q["group"], set(q["favorite_ids"]), pools

    features, labels, sizes = [], [], []
    for _, favorites, pools in requests("ranker_training"):
        ids, x = pools[1]
        features.append(x)
        labels.extend(int(m in favorites) for m in ids)
        sizes.append(len(ids))
    dataset = lgb.Dataset(np.concatenate(features), label=labels, group=sizes,
                          feature_name=frozen.feature_name())
    refit = lgb.train(PARAMETERS, dataset, num_boost_round=BOOST_ROUNDS)
    refit.save_model(str(model_dir / "returning_mixed_ranker.txt"))

    results = defaultdict(list)
    for group, favorites, pools in requests("validation"):
        variants = [("Current", frozen, pools[0])]
        if group == "Returning":
            variants += [("Mixed, frozen", frozen, pools[1]), ("Mixed, refit", refit, pools[1])]
        for name, ranker, (ids, x) in variants:
            order = np.argsort(-ranker.predict(x, num_threads=2), kind="stable")[:10]
            results[group, name].append(score_at_k([ids[i] for i in order], favorites))
    lines = ["# Returning-viewer shortlist experiment", "",
             "| Viewers | Configuration | N | Recall@10 | NDCG@10 | Viewers with a hit |",
             "|---|---|---:|---:|---:|---:|"]
    for (group, name), scores in results.items():
        recall, ndcg, hits = np.asarray(scores).T
        lines.append(f"| {group} | {name} | {len(scores)} | {recall.mean():.4%} | {ndcg.mean():.5f} | {int(hits.sum())} |")
    lines.extend(["", "Each mixed list keeps 150 collaborative candidates and adds 50 from PureSVD. "
                  "Candidates tie-break by training popularity and ID. The first comparison holds the frozen "
                  "ranker fixed. The refit uses the same three features, hyperparameters and training queries; "
                  "only returning-viewer training pools change. Five-rating viewers use the original frozen model and pool.",
                  "", "Paired viewer bootstrap, 95% percentile intervals for changes from current:", ""])
    base = np.array(results["Returning", "Current"])[:, :2]
    samples = np.random.default_rng(42).integers(len(base), size=(5000, len(base)))
    for name in ("Mixed, frozen", "Mixed, refit"):
        diff = np.array(results["Returning", name])[:, :2] - base
        lo, hi = np.percentile(diff[samples].mean(axis=1), [2.5, 97.5], axis=0)
        lines.append(f"- {name}: Recall@10 [{100*lo[0]:+.2f}, {100*hi[0]:+.2f}] percentage points; "
                     f"NDCG@10 [{lo[1]:+.5f}, {hi[1]:+.5f}].")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", required=True, type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("MIXED_RANKING.md"))
    args = parser.parse_args()
    report = experiment(args.evaluation_dir, args.model_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
