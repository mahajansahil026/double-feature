"""Build reproducible MovieLens query groups for Double Feature."""

import argparse
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from movielens_step1 import format_utc, load_ratings, split_by_time


def assignment(user_id):
    key = f"double-feature-v1/{user_id}".encode()
    bucket = int.from_bytes(hashlib.sha256(key).digest()[:8], "big") % 10
    return {0: "Ranker training", 1: "Validation", 2: "Test"}.get(bucket, "Returning")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def write_gzip_json(path, records):
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, separators=(",", ":")) + "\n")


def prepare(data, destination):
    windows = split_by_time(load_ratings(data / "ratings.dat"))
    train = windows.pop("Retrieval training")
    all_users = {r.user_id for rows in [train, *windows.values()] for r in rows}
    groups = {u: assignment(u) for u in sorted(all_users)}
    shared = [r for r in train if groups[r.user_id] == "Returning"]
    catalog = {r.movie_id for r in shared}
    shared_users = {r.user_id for r in shared}
    reserved = {u for u in groups if groups[u] != "Returning"}
    check(shared_users.isdisjoint(reserved), "Reserved viewer in shared training")
    destination.mkdir(parents=True, exist_ok=True)
    manifest = {"assignment": groups, "catalog": sorted(catalog),
                "retrieval_last_timestamp": train[-1].timestamp}
    (destination / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    write_gzip_json(destination / "retrieval.jsonl.gz", shared)
    history = defaultdict(list)
    for row in train:
        history[row.user_id].append(row)

    summary = []
    dates = []
    cold_seen = set()
    for name, rows in windows.items():
        cutoff = rows[0].timestamp
        dates.append(f"- {name} starts at {format_utc(cutoff)} UTC.")
        future = defaultdict(list)
        for row in rows:
            future[row.user_id].append(row)
        counts = defaultdict(Counter)
        queries = []
        for user, observations in sorted(future.items()):
            if groups[user] not in ("Returning", name):
                continue
            cold = groups[user] == name
            group = "Five-rating" if cold else "Returning"
            count = counts[group]
            count["active"] += 1
            prior = history[user]
            if len(prior) < (5 if cold else 6):
                count["short"] += 1
                continue
            profile = sorted(prior, key=lambda r: (r.timestamp, r.movie_id))[:5] if cold else prior
            blocked = {r.movie_id for r in profile}
            targets = sorted({r.movie_id for r in observations
                              if r.stars >= 4 and r.movie_id in catalog and r.movie_id not in blocked})
            check(max(r.timestamp for r in profile) < cutoff <= min(r.timestamp for r in observations),
                  "Profile and target periods overlap")
            if not targets:
                count["empty"] += 1
                continue
            check(blocked.isdisjoint(targets) and set(targets) <= catalog, "Invalid target set")
            if cold:
                check(user not in cold_seen and len(blocked) == 5, "Invalid reserved cohort")
                cold_seen.add(user)
            count["eligible"] += 1
            queries.append({"user_id": user, "group": group, "cutoff": cutoff,
                            "profile": [[r.movie_id, r.stars, r.timestamp] for r in profile],
                            "exclude_movie_ids": sorted(blocked), "favorite_ids": targets})
        for group in ("Returning", "Five-rating"):
            c = counts[group]
            check(c["active"] == c["short"] + c["empty"] + c["eligible"], "Count mismatch")
            check(c["eligible"] > 0, f"No eligible {group} viewers in {name}")
            summary.append(f"| {name} | {group} | {c['active']} | {c['short']} | {c['empty']} | {c['eligible']} |")
        write_gzip_json(destination / (name.lower().replace(" ", "_") + ".jsonl.gz"), queries)
        for row in rows:
            history[row.user_id].append(row)
    return "\n".join([
        "# Double Feature — Evaluation groups", "",
        "A stable hash of viewer ID assigns approximately 10% of viewers to each of three reserved cohorts. "
        "The remaining viewers form the returning pool. Assignment is independent of ratings and activity.", "",
        f"Reserved {len(reserved):,} of {len(groups):,} viewers. Shared training contains {len(shared):,} earliest-window "
        f"ratings from {len(shared_users):,} viewers, covering {len(catalog):,} movies.", "",
        "Each query forecasts at the start of its window. Returning profiles include all earlier ratings and require "
        "at least six. Simulated new viewers supply their first five earlier ratings, with movie ID breaking timestamp ties. "
        "All three seed-size experiments use the same five exclusions and the same future favorites. "
        "A favorite is a four- or five-star rating of an eligible unseen catalog movie during the target window.", "",
        *dates, "", "| Window | Group | Assigned and active | Too little history | No eligible favorites after history check | Eligible |",
        "|---|---|---:|---:|---:|---:|", *summary, "",
        "Checks passed for strict time ordering, reserved-user isolation, disjoint cold cohorts, five distinct seed movies, "
        "catalog membership, target exclusions, and count reconciliation.", "",
        "## Local evaluation files", "",
        "The output directory contains manifest.json (user assignments, catalog IDs and retrieval cutoff), retrieval.jsonl.gz "
        "(training rows in user ID, movie ID, stars, timestamp order), and one compressed query file per window. "
        "Each query records the profile, exclusions and future favorites. For the one- and three-rating experiments, truncate "
        "only the profile. Use favorite_ids for labels or scoring only. Keep final test labels out of model selection.", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("EVALUATION.md"))
    args = parser.parse_args()
    report = prepare(args.data_dir, args.output_dir)
    args.report.write_text(report, encoding="utf-8")
    print(report)
