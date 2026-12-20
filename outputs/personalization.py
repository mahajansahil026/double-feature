"""Session-only, content-based ranking. No API access or shared viewer data."""

from collections import Counter, defaultdict
from math import sqrt
import random

# Signed weights, not probabilities. A three-star rating only hides the movie.
WEIGHTS = {1: -0.85, 2: -0.45, 3: 0.0, 4: 0.65, 5: 1.0}
STRENGTH = {"director": 1.9, "actor": 1.55, "related": 1.35,
            "genre": 1.4, "language": 0.95, "country": 0.65}


def surprise_pick(pool, ratings, history, rng=random):
    """Draw from ranked, unrated IDs. Reuse the oldest pick only after a full cycle."""
    ids = list(dict.fromkeys(mid for mid in pool if mid not in ratings))
    if not ids:
        return None
    fresh = [mid for mid in ids if mid not in history]
    if not fresh:
        return next(mid for mid in history if mid in ids)
    # Keep lower-ranked options in play while giving the best match twice the weight.
    weights = [2 - i / max(1, len(fresh) - 1) for i in range(len(fresh))]
    return rng.choices(fresh, weights=weights, k=1)[0]


def origins(movie):
    codes = movie.get("origin_country") or []
    return {code for code in codes if isinstance(code, str) and len(code) == 2}


def profile(ratings):
    """Track net support and the strongest positive example behind each feature."""
    weights = Counter()
    examples = {}
    for rating in ratings.values():
        stars = rating["stars"]
        weight = WEIGHTS[stars]
        if not weight:
            continue
        movie = rating.get("movie", {})
        genres = set(rating.get("genres") or movie.get("genre_ids") or [])
        sources = rating.get("signals", {})
        countries = origins(sources) or origins(movie)
        features = [(("genre", g), 1 / sqrt(len(genres)), "") for g in sorted(genres)]
        if movie.get("original_language"):
            features.append((("language", movie["original_language"]), 1, ""))
        features.extend((("country", c), 1 / len(countries), "") for c in sorted(countries))
        for role, pid, name, prominence in sources.get("people", []):
            features.append(((role, pid), prominence, name))
        for neighbor in rating.get("related", []):
            features.append((("related", neighbor["id"]), 1, ""))
        for key, factor, name in features:
            # One bad film is weak evidence against a whole language or nation.
            if weight < 0 and key[0] in ("language", "country"):
                factor *= 0.2
            contribution = weight * factor
            weights[key] += contribution
            if contribution > 0 and contribution >= examples.get(key, (0,))[0]:
                examples[key] = (contribution, movie.get("title", ""), stars, name)
    return weights, examples


def selected_people(weights):
    """Bound credits traffic. Include a second person per role for mixed tastes."""
    selected = []
    for role in ("director", "actor"):
        keys = [key for key in weights if key[0] == role and abs(weights[key]) >= 0.35]
        keys.sort(key=lambda key: -abs(weights[key]))
        liked = next((key for key in keys if weights[key] > 0), None)
        if liked:
            selected.append(liked)
        selected.extend([key for key in keys if key != liked][:1])
    return selected


def build_pool(base, ratings, people, credits, expand):
    """Match by TMDB ID and never infer country from spoken language."""
    movies = {}
    matches = defaultdict(set)
    for movie in base:
        mid = movie["id"]
        if mid not in movies:
            movies[mid] = movie
        else:
            countries = sorted(origins(movies[mid]) | origins(movie))
            movies[mid] = dict(movies[mid], origin_country=countries)
    if expand:
        liked = sorted(reversed(list(ratings.values())), key=lambda r: -r["stars"])
        for item in liked[:3]:
            if item["stars"] >= 4:
                for film in item.get("related", []):
                    movies.setdefault(film["id"], film)
    for key, films in credits.items():
        for movie in films:
            mid = movie["id"]
            matches[mid].add(key)
            if expand and people[key] > 0 and (movie.get("vote_count") or 0) >= 3:
                movies.setdefault(mid, movie)
    return [m for mid, m in movies.items() if mid not in ratings], matches


def explanation(key, example, labels):
    kind, value = key
    _, title, stars, name = example
    ref = f"{title}, which you rated {stars}/5."
    if kind == "director":
        return f"By {name}", f"{name} also directed {ref}"
    if kind == "actor":
        return f"With {name}", f"{name} also appears in {ref}"
    if kind == "related":
        return f"Like {title}", f"TMDB links this film to {ref}"
    label = labels.get(kind, {}).get(value)
    if not label:
        return None
    if kind == "country":
        return f"From {label}", f"Also from {label}, like {ref}"
    if kind == "language":
        return f"More in {label}", f"Another film in {label}, like {ref}"
    return f"More {label.lower()}", f"Shares the {label.lower()} genre with {ref}"


def rank(movies, ratings, tastes, credits, labels, *, expand=False, diversify=False):
    """Return (movie, affinity, reason) in display order. Preserve order for ties."""
    weights, examples = tastes
    pool, matches = build_pool(movies, ratings, weights, credits, expand)
    if not weights:
        return [(m, 0, None) for m in pool]
    ranked = []
    for movie in pool:
        mid = movie["id"]
        genres = set(movie.get("genre_ids") or [])
        keys = [("language", movie["original_language"]), ("related", mid)]
        keys.extend(("genre", g) for g in sorted(genres))
        keys.extend(("country", c) for c in sorted(origins(movie)))
        keys.extend(sorted(matches[mid]))
        score = 0
        reasons = []
        for key in keys:
            value = weights[key]
            if not value:
                continue
            # Diminishing returns keep repeated preferences from drowning out others.
            effect = STRENGTH[key[0]] * value / sqrt(max(1, abs(value)))
            if key[0] == "genre":
                effect /= sqrt(len(genres))
            score += effect
            if effect > 0 and key in examples:
                reason = explanation(key, examples[key], labels)
                if reason:
                    reasons.append((effect, reason))
        reason = max(reasons, key=lambda pair: pair[0])[1] if reasons and score > 0 else None
        ranked.append((movie, score, reason))
    ranked.sort(key=lambda row: -row[1])
    if not diversify:
        return ranked
    return diverse_first(ranked, matches)


def diverse_first(ranked, matches):
    """Rerank the first shelf, keeping space for different languages and genres."""
    remaining = ranked.copy()
    chosen = []
    counts = Counter()
    recent = []

    def tags(movie):
        genres = movie.get("genre_ids") or []
        return [("language", movie["original_language"]),
                *(("genre", g) for g in genres[:1]), *sorted(matches[movie["id"]])]

    def priority(row):
        movie, score, _ = row
        language = movie["original_language"]
        repeat = len(recent) >= 3 and recent[-3:] == [language] * 3
        penalty = sum(counts[t] * (0.16 if t[0] == "language" else 0.28) for t in tags(movie))
        if chosen and matches[movie["id"]] & matches[chosen[-1][0]["id"]]:
            penalty += 1.45
        # Never promote a negative match ahead of a positive one just for variety.
        return score >= 0, not repeat, score - penalty

    while remaining and len(chosen) < 18:
        best = max(remaining, key=priority)
        remaining.remove(best)
        chosen.append(best)
        recent.append(best[0]["original_language"])
        counts.update(tags(best[0]))
    return chosen + remaining
