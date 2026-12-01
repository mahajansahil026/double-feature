"""Print a popularity baseline from the earliest MovieLens 1M ratings."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple


class Rating(NamedTuple):
    user_id: int
    movie_id: int
    stars: int
    timestamp: int


def load_ratings(path: Path) -> list[Rating]:
    with path.open(encoding="latin-1") as source:
        ratings = [Rating(*map(int, line.rstrip("\r\n").split("::"))) for line in source]
    ratings.sort(key=lambda rating: rating.timestamp)
    return ratings


def load_movie_titles(path: Path) -> dict[int, str]:
    titles = {}
    with path.open(encoding="latin-1") as source:
        for line in source:
            movie_id, title, _genres = line.rstrip("\r\n").split("::", maxsplit=2)
            titles[int(movie_id)] = title
    return titles


def split_by_time(ratings: list[Rating]) -> dict[str, list[Rating]]:
    """Split sorted ratings at approximately 60%, 80%, and 90%."""
    if not ratings:
        raise ValueError("ratings.dat contains no ratings.")

    boundaries = [0]
    for percent in (60, 80, 90):
        index = len(ratings) * percent // 100
        cutoff = ratings[index].timestamp
        # Start the later window at the first row with the cutoff timestamp.
        while index > 0 and ratings[index - 1].timestamp == cutoff:
            index -= 1
        boundaries.append(index)
    boundaries.append(len(ratings))

    labels = ("Retrieval training", "Ranker training", "Validation", "Test")
    splits = {
        label: ratings[start:stop]
        for label, start, stop in zip(labels, boundaries, boundaries[1:])
    }
    if any(not window for window in splits.values()):
        raise ValueError("The timestamps do not produce four nonempty rating windows.")
    return splits


def top_popular_movies(training_ratings: list[Rating], limit: int = 10) -> list[tuple[int, int]]:
    positive_counts = Counter(rating.movie_id for rating in training_ratings if rating.stars >= 4)
    # Sort tied counts by movie ID so reruns produce the same order.
    return sorted(positive_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]


def format_utc(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data/ml-1m"),
        help="folder containing ratings.dat and movies.dat (default: data/ml-1m)",
    )
    args = parser.parse_args()

    try:
        ratings = load_ratings(args.data_dir / "ratings.dat")
        titles = load_movie_titles(args.data_dir / "movies.dat")
        splits = split_by_time(ratings)
    except FileNotFoundError as error:
        parser.error(f"Could not find {error.filename}. Set --data-dir to the extracted ml-1m folder.")
    except (OSError, ValueError) as error:
        parser.error(f"Could not load and split MovieLens: {error}")

    print(f"Loaded {len(ratings):,} ratings and {len(titles):,} movie titles.")
    print("\nChronological split (UTC)")
    for label, window in splits.items():
        start = format_utc(window[0].timestamp)
        end = format_utc(window[-1].timestamp)
        print(f"{label:<19} {len(window):>9,} ({len(window) / len(ratings):>6.1%})  {start} to {end}")

    print("\nTop 10 movies by 4- or 5-star ratings in the retrieval training window")
    for position, (movie_id, votes) in enumerate(top_popular_movies(splits["Retrieval training"]), start=1):
        title = titles.get(movie_id, f"Unknown movie ({movie_id})")
        print(f"{position:>2}. {title:<42} {votes:>6,} positive ratings  [movie ID {movie_id}]")


if __name__ == "__main__":
    main()
