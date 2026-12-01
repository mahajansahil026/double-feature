"""Evaluate the Phase 9 frozen model and baselines on the Phase 3 test cohorts."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import lightgbm as lgb
import numpy as np

from train_ranker import blend, collaborative_scores, fit_popularity, genre_scores, load_genres, read_rows, score_at_k


MODEL_HASH = "764ab2ec6c05cfb73aa5c356026ce3c16103272052d9b5d432cba02612f68b4a"


def rankings(profile, excluded, popularity, votes, neighbors, genres, model):
    eligible = [m for m in popularity if m not in excluded]
    cf = collaborative_scores(profile, neighbors)
    gs = genre_scores(profile, genres, popularity)
    collaborative = sorted(eligible, key=cf.__getitem__, reverse=True)[:200]
    pool = set(collaborative)
    ids = [m for m in eligible if m in pool]
    x = np.array([[cf[m], votes[m], len(profile)] for m in ids], dtype=float)
    scores = model.predict(x, num_threads=2)
    blended = blend(np.array([[cf[m], gs.get(m, 0)] for m in ids], dtype=float))
    return {
        "Popularity": eligible[:10],
        "Genre": sorted(eligible, key=lambda m: gs.get(m, 0), reverse=True)[:10],
        "Collaborative": collaborative[:10],
        "Equal blend": [ids[i] for i in np.argsort(-blended, kind="stable")[:10]],
        "Frozen LightGBM": [ids[i] for i in np.argsort(-scores, kind="stable")[:10]],
    }, pool


def run(directory, data, model_path):
    if hashlib.sha256(model_path.read_bytes()).hexdigest() != MODEL_HASH:
        raise ValueError("Model checksum differs from the Phase 9 freeze")
    model = lgb.Booster(model_file=str(model_path))
    if model.feature_name() != ["collaborative_score", "positive_training_votes", "profile_size"]:
        raise ValueError("Feature order differs from the Phase 9 freeze")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    retrieval = directory / "retrieval.jsonl.gz"
    popularity = fit_popularity(read_rows(retrieval), manifest)
    votes = Counter(m for _, m, stars, _ in read_rows(retrieval) if stars >= 4)
    inputs = popularity, votes, dict(read_rows(directory / "neighbors.jsonl.gz")), load_genres(data / "movies.dat"), model
    catalog = set(popularity)
    results, seed_results = defaultdict(list), defaultdict(list)
    seen = set()
    for q in read_rows(directory / "test.jsonl.gz"):
        uid, group, profile = q["user_id"], q["group"], q["profile"]
        excluded, favorites = set(q["exclude_movie_ids"]), set(q["favorite_ids"])
        cold = group == "Five-rating"
        if (uid in seen or not favorites or not favorites <= catalog - excluded
                or manifest["assignment"][str(uid)] != ("Test" if cold else "Returning")
                or any(m not in excluded or t >= q["cutoff"] for m, _, t in profile)
                or (cold and (len(profile) != 5 or len(excluded) != 5))):
            raise ValueError("Invalid test profile")
        seen.add(uid)
        for size in ((1, 3, 5) if cold else (len(profile),)):
            lists, pool = rankings(profile[:size], excluded, *inputs)
            if len(pool) != 200 or not pool <= catalog - excluded:
                raise ValueError("Invalid collaborative shortlist")
            for name, movies in lists.items():
                if len(set(movies)) != 10 or not set(movies) <= catalog - excluded:
                    raise ValueError("Invalid top ten")
                score = score_at_k(movies, favorites)
                if size == len(profile):
                    results[group, name].append(score)
                if cold and name == "Frozen LightGBM":
                    seed_results[size].append((*score, len(pool & favorites) / len(favorites)))
    lines = ["# Double Feature — Final held-out test", "",
             "Checked the frozen model SHA-256 and feature order before inference. Used the saved Phase 3 "
             "cohorts and full eligible favorite sets. Recall and binary NDCG are means over viewers. "
             "A hit means at least one eligible future favorite in the top ten.", "",
             "| Viewers | Model | N | Recall@10 | NDCG@10 | Viewers with hits |",
             "|---|---|---:|---:|---:|---:|"]
    for group in ("Returning", "Five-rating"):
        for name in ("Popularity", "Genre", "Collaborative", "Equal blend", "Frozen LightGBM"):
            recall, ndcg, hit = zip(*results[group, name])
            lines.append(f"| {group} | {name} | {len(hit)} | {mean(recall):.4%} | {mean(ndcg):.5f} | {sum(hit)} |")
    lines.extend(["", "## Paired seed-size experiment", "",
                  "Every run uses the same reserved test viewers, the same held-out favorites, and all five seed "
                  "movie exclusions. Only the visible profile prefix changes. The blend and the learned ranker "
                  "use the collaborative 200-candidate pool; genre enters the blend only.", "",
                  "| Visible ratings | Viewers | Candidate Recall@200 | Frozen Recall@10 | Frozen NDCG@10 | Viewers with hits |",
                  "|---:|---:|---:|---:|---:|---:|"])
    for size, rows in sorted(seed_results.items()):
        recall, ndcg, hit, candidates = zip(*rows)
        lines.append(f"| {size} | {len(hit)} | {mean(candidates):.4%} | {mean(recall):.4%} | {mean(ndcg):.5f} | {sum(hit)} |")
    ndcgs = [mean(s[1] for s in seed_results[n]) for n in (1, 3, 5)]
    lines.extend(["", "```mermaid", "xychart-beta", '    title "Frozen ranker on the same new viewers"',
                  '    x-axis "Seed ratings" [1, 3, 5]', '    y-axis "Mean NDCG@10" 0 --> 1',
                  "    line [" + ", ".join(f"{n:.5f}" for n in ndcgs) + "]", "```", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("FINAL_RESULTS.md"))
    args = parser.parse_args()
    report = run(args.evaluation_dir, args.data_dir, args.model)
    args.report.write_text(report, encoding="utf-8")
    print(report)
