"""Anonymous Movie Taste Match links contain only allowlisted genre and language choices."""
from concurrent.futures import wait
from math import log1p
import re

import requests

if __package__:
    from . import movie_finder, recent_movies as tm
else:
    import movie_finder
    import recent_movies as tm


# A version followed by one invitation profile or two profiles for a shared result.
PART = re.compile(r"g([1-9][0-9]{0,4}(?:-[1-9][0-9]{0,4}){0,4})(?:l([a-z]{2}(?:-[a-z]{2}){0,2}))?")


def decode(code):
    if not isinstance(code, str) or not 3 <= len(code) <= 80 or code[0] != "1":
        return []
    parts = code[1:].split("_")
    if len(parts) > 2:
        return []
    people = []
    for text in parts:
        match = PART.fullmatch(text)
        if not match:
            return []
        genres = [int(item) for item in match[1].split("-")]
        languages = match[2].split("-") if match[2] else []
        if (len(set(genres)) != len(genres) or not set(genres) <= tm.GENRES.keys() or
                len(set(languages)) != len(languages) or not set(languages) <= tm.LANGUAGES.keys()):
            return []
        people.append({"genres": genres, "languages": languages})
    return people


def compare(people):
    left, right = people
    shared = {}
    scores = {}
    for key in ("genres", "languages"):
        a, b = set(left[key]), set(right[key])
        shared[key] = sorted(a & b)
        if a and b:
            scores[key] = 200 * len(shared[key]) / (len(a) + len(b))
    overall = .75 * scores["genres"] + .25 * scores.get("languages", scores["genres"])
    return {"score": int(overall + .5), "shared": shared,
            "scores": {key: int(value + .5) for key, value in scores.items()}}


def reason(movie, people):
    """Describe the matched genres without inventing a shared preference."""
    picks = [set(p["genres"]).intersection(movie["genre_ids"]) for p in people]
    common = picks[0] & picks[1]
    if common:
        tag = tm.GENRES[min(common)]
        return f"Both like {tag}", f"Both players chose {tag}."
    if all(picks):
        left, right = (tm.GENRES[min(tags)] for tags in picks)
        return f"{left} + {right}", f"Combines player 1’s {left} with player 2’s {right}."
    i = 0 if picks[0] else 1
    tag = tm.GENRES[min(picks[i])]
    return f"Player {i+1} · {tag}", f"Matches player {i+1}’s choice of {tag}."


def sources(people):
    """Use public catalog filters only. Balance the two players even with different languages."""
    languages = sorted({lang for person in people for lang in person["languages"]})
    markets = [(lang, "") for lang in languages] or [(lang, country) for country, lang in tm.MARKETS]
    left, right = (set(person["genres"]) for person in people)
    tags = "|".join(map(str, sorted(left | right)))
    queries = [(lang, region, tags) for lang, region in markets]
    # A second pass looks for crossovers when genres differ or narrows to shared favorites.
    shared = left & right
    bridge = ("|".join(map(str, sorted(shared))) if shared else
              ",".join(map(str, sorted([min(left), min(right)]))))
    if tags != bridge:
        queries.extend((lang, region, bridge) for lang, region in markets[:2])
    return queries


def fit(movie, person):
    hits = len(set(movie["genre_ids"]).intersection(person["genres"]))
    genre = 0 if not hits else .8 + .2 * min(1, hits / min(2, len(person["genres"])))
    if not person["languages"]:
        return genre
    return .75 * genre + .25 * (movie["original_language"] in person["languages"])


def rank(rows, people):
    """Start with the best compromise, then allow some variety in language and genre."""
    genres = {tag for person in people for tag in person["genres"]}
    languages = {lang for person in people for lang in person["languages"]}
    movies = {m["id"]: m for m in rows if genres.intersection(m["genre_ids"])
              and (not languages or m["original_language"] in languages)}
    relevance = {}
    for mid, film in movies.items():
        a, b = (fit(film, person) for person in people)
        quality = min(1, film["vote_average"] / 10) * min(1, log1p(film["vote_count"]) / 6)
        relevance[mid] = .45 * min(a, b) + .40 * (a+b)/2 + .15 * quality
    chosen, counts, covered = [], {}, set()
    while movies and len(chosen) < 6:
        def priority(mid):
            film = movies[mid]
            repeat = counts.get(film["original_language"], 0)
            new = genres.intersection(film["genre_ids"]) - covered
            return relevance[mid] - .065 * repeat + .04 * bool(new), -mid
        film = movies.pop(max(movies, key=priority))
        lang = film["original_language"]
        counts[lang] = counts.get(lang, 0) + 1
        covered.update(film["genre_ids"])
        chosen.append(film)
    return chosen


def recommend(people, today, token, pool):
    jobs = {}
    for lang, country, tags in sources(people):
        future = pool.submit(movie_finder.candidates, lang, country, tags, "",
                             f"{tm.FIRST_YEAR}-01-01", today.isoformat(), 0, 1, "", token)
        jobs[future] = lang
    ready, pending = wait(jobs, timeout=8)
    for task in pending:
        task.cancel()
    failed, rows = bool(pending), {}
    for task, language in jobs.items():
        if task in ready:
            try:
                rows.update(tm.filtered(task.result(), today, language=language))
            except requests.RequestException:
                failed = True
    return rank(rows.values(), people), failed
