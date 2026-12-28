"""Evaluate a 150 item-neighbor + 50 PureSVD shortlist on MovieLens validation."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds

from collaborative_recommender import collaborative_scores
from popularity_baseline import fit_popularity, read_rows


def fit_basis(rows, catalog):
    users, user_rows, movie_cols = {}, [], []
    for user, movie, stars, _ in rows:
        if stars >= 4:
            user_rows.append(users.setdefault(user, len(users)))
            movie_cols.append(catalog[movie])
    matrix = csr_matrix((np.ones(len(user_rows)), (user_rows, movie_cols)),
                        shape=(len(users), len(catalog)))
    _, _, vt = svds(matrix, k=64, which="LM", rng=np.random.default_rng(42))
    basis = np.ascontiguousarray(vt.T)
    basis[matrix.getnnz(axis=0) == 0] = 0
    return basis


def retrieve(profile, excluded, popularity, index, neighbors, basis):
    eligible = [m for m in popularity if m not in excluded]
    cf = collaborative_scores(profile, neighbors)
    baseline = sorted(eligible, key=cf.__getitem__, reverse=True)[:200]
    seeds = [index[m] for m, stars, _ in profile if stars >= 4 and m in index]
    if not seeds:
        return baseline, baseline.copy(), True
    # Fold in the visible positive ratings via the truncated-SVD projection x V Vᵀ.
    scores = basis @ basis[seeds].sum(axis=0)
    if not np.any(scores):
        return baseline, baseline.copy(), True
    keep = set(baseline[:150])
    remaining = [m for m in eligible if m not in keep]
    extra = sorted(remaining, key=lambda m: scores[index[m]], reverse=True)[:50]
    return baseline, baseline[:150] + extra, False


def evaluate(directory, models):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    training = directory / "retrieval.jsonl.gz"
    popularity = fit_popularity(read_rows(training), manifest)
    index = {m: i for i, m in enumerate(popularity)}
    basis = fit_basis(read_rows(training), index)
    models.mkdir(exist_ok=True, parents=True)
    np.savez_compressed(models / "matrix_retriever.npz", movie_ids=popularity, basis=basis)
    neighbors = dict(read_rows(directory / "neighbors.jsonl.gz"))
    stats = defaultdict(list)
    seen = set()
    for q in read_rows(directory / "validation.jsonl.gz"):
        profile, excluded = q["profile"], set(q["exclude_movie_ids"])
        favorites = set(q["favorite_ids"])
        if (q["user_id"] in seen or not favorites or not favorites <= index.keys() - excluded
                or any(m not in excluded or t >= q["cutoff"] for m, _, t in profile)
                or (q["group"] == "Five-rating" and len(profile) != 5)):
            raise ValueError("Invalid validation profile")
        seen.add(q["user_id"])
        base, hybrid, fallback = retrieve(profile, excluded, popularity, index, neighbors, basis)
        for pool in (base, hybrid):
            if len(pool) != 200 or len(set(pool)) != 200 or not set(pool) <= index.keys() - excluded:
                raise ValueError("Invalid candidate pool")
        old, new = favorites.intersection(base), favorites.intersection(hybrid)
        stats[q["group"]].append((len(old)/len(favorites), len(new)/len(favorites),
                                  len(new-old), len(old-new), fallback))
    lines = ["# Double Feature — Matrix factorization retrieval", "",
             "Validation comparison using 64-factor PureSVD on binary four- and five-star shared training ratings. "
             "Movie factors were fixed before scoring validation. Each profile is projected from its visible likes. "
             "Keep the baseline’s first 150 items, then take the highest-scoring 50 distinct eligible MF items "
             "outside those 150. Ties follow training popularity and movie ID. If the profile provides no usable "
             "latent signal, retain the original 200.", "",
             "| Viewers | N | Baseline Recall@200 | Mixed Recall@200 | Difference (pp) | Gained | Lost | Net | Full fallback |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for group in ("Returning", "Five-rating"):
        rows = stats[group]
        old, new, gained, lost, fallback = np.asarray(rows).T
        lines.append(f"| {group} | {len(rows)} | {old.mean():.4%} | {new.mean():.4%} | "
                     f"{100*(new-old).mean():+.4f} | {int(gained.sum())} | {int(lost.sum())} | "
                     f"{int(gained.sum()-lost.sum()):+d} | {int(fallback.sum())} |")
    lines.extend(["", "Recall is averaged per viewer. Gains and losses count viewer–movie pairs relative to "
                  "the full 200-item baseline. Both lists passed size, uniqueness, eligibility and exclusion checks.", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation-dir", required=True, type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("MATRIX_RESULTS.md"))
    args = parser.parse_args()
    report = evaluate(args.evaluation_dir, args.model_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
