"""Audit the local MovieLens 1M files and write a Markdown report."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import median

from movielens_step1 import format_utc, load_ratings, split_by_time


def audit(data: Path) -> str:
    ratings = load_ratings(data / "ratings.dat")
    windows = split_by_time(ratings)
    movies = Counter()
    genres = Counter()
    missing_titles = missing_genres = 0
    with (data / "movies.dat").open(encoding="latin-1") as source:
        for line in source:
            movie_id, title, tags = line.rstrip("\r\n").split("::")
            movies[int(movie_id)] += 1
            labels = {tag.strip() for tag in tags.split("|") if tag.strip()}
            genres.update(labels)
            missing_titles += not title.strip()
            missing_genres += not labels
    with (data / "users.dat").open(encoding="latin-1") as source:
        users = Counter(int(line.split("::", 1)[0]) for line in source)

    per_user = Counter(r.user_id for r in ratings)
    per_movie = Counter(r.movie_id for r in ratings)
    stars = Counter(r.stars for r in ratings)
    training_catalog = {r.movie_id for r in windows["Retrieval training"]}
    periods = list(windows.values())
    checks = {
        "Extra rows for repeated user–movie pairs": len(ratings) - len({(r.user_id, r.movie_id) for r in ratings}),
        "Duplicate movie metadata IDs (extra rows)": sum(movies.values()) - len(movies),
        "Duplicate user metadata IDs (extra rows)": sum(users.values()) - len(users),
        "Rating rows with an unknown movie ID": sum(per_movie[k] for k in per_movie.keys() - movies.keys()),
        "Rating rows with an unknown user ID": sum(per_user[k] for k in per_user.keys() - users.keys()),
        "Ratings outside 1–5 stars": sum(n for k, n in stars.items() if k not in range(1, 6)),
        "Nonpositive Unix timestamps": sum(r.timestamp <= 0 for r in ratings),
        "Catalog rows with a missing title": missing_titles,
        "Catalog rows with no genre": missing_genres,
        "Overlapping adjacent time windows": sum(a[-1].timestamp >= b[0].timestamp for a, b in zip(periods, periods[1:])),
        "Difference between input and total split row counts": abs(len(ratings) - sum(map(len, periods))),
    }
    report = [
        "# Double Feature — MovieLens 1M data audit", "",
        f"The dataset contains {len(ratings):,} ratings from {len(per_user):,} viewers across {len(per_movie):,} rated movies. "
        f"The metadata lists {len(movies):,} titles, including {len(movies.keys() - per_movie.keys()):,} with no ratings.", "",
        "## Integrity checks", "", "| Check | Count |", "|---|---:|",
        *[f"| {name} | {value:,} |" for name, value in checks.items()],
        "", "## Rating and genre coverage", "",
        "Ratings per active viewer (minimum / median / maximum) are "
        f"{min(per_user.values()):,} / {median(per_user.values()):g} / {max(per_user.values()):,}. "
        "Ratings per rated movie are "
        f"{min(per_movie.values()):,} / {median(per_movie.values()):g} / {max(per_movie.values()):,}.", "",
        "| Stars | Ratings |", "|---:|---:|",
        *[f"| {k} | {n:,} |" for k, n in sorted(stars.items())],
        "", f"The catalog contains {len(genres)} distinct genre labels. Each movie counts once per assigned genre.", "",
        "| Genre | Movies |", "|---|---:|",
        *[f"| {k} | {n:,} |" for k, n in sorted(genres.items())],
        "", "## Chronological split", "",
        f"The retrieval-training catalog contains {len(training_catalog):,} distinct rated movies before cohort reservation. "
        "The last column counts 4- and 5-star ratings for movies outside that catalog.", "",
        "| Window | Ratings | Active viewers | Start (UTC) | End (UTC) | Out-of-catalog positives |",
        "|---|---:|---:|---|---|---:|",
    ]
    for name, rows in windows.items():
        outside = sum(r.stars >= 4 and r.movie_id not in training_catalog for r in rows)
        report.append(f"| {name} | {len(rows):,} | {len({r.user_id for r in rows}):,} | "
                      f"{format_utc(rows[0].timestamp)} | {format_utc(rows[-1].timestamp)} | {outside:,} |")
    report.extend(["", "## Implication for evaluation", "",
                   "Use the retrieval catalog to define eligible future favorites. Recompute catalog coverage after "
                   "reserving the new-viewer cohorts in Phase 3. Active viewer counts above include everyone who "
                   "rated a movie during a window, regardless of eligibility for evaluation.", ""])
    return "\n".join(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=Path(__file__).with_name("DATA_AUDIT.md"))
    args = parser.parse_args()
    args.report.write_text(audit(args.data_dir), encoding="utf-8")
    print(f"Wrote {args.report}")
