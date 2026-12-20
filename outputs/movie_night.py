"""One bounded catalog lookup per distinct preference. Ballots stay on the device."""
from concurrent.futures import wait
from datetime import date
from math import log1p

import requests

if __package__:
    from . import movie_finder, recent_movies as tm
else:
    import movie_finder
    import recent_movies as tm


def preferences(rows):
    if not isinstance(rows, list) or not 2 <= len(rows) <= 8:
        raise ValueError("Choose between 2 and 8 players.")
    result = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Check each player’s choices.")
        lang, genre, mood = (row.get(k) for k in ("language", "genre", "mood"))
        if not (isinstance(lang, str) and lang in tm.LANGUAGES and type(genre) is int
                and (genre == 0 or genre in tm.GENRES) and isinstance(mood, str)
                and (not mood or mood in tm.MOODS)):
            raise ValueError("Check each player’s choices.")
        result.append((lang, genre, mood))
    return result


def sources(players):
    # With no language choices, alternate the three home markets. Otherwise
    # everyone with an open language can vote across the requested languages.
    codes = list(dict.fromkeys(lang for lang, _, _ in players if lang))
    result = {}
    for i, (language, genre, mood) in enumerate(players):
        if not language and codes:
            language = codes[i % len(codes)]
        region = "" if codes else tm.MARKETS[i % len(tm.MARKETS)][0]
        tags = set(tm.MOODS[mood].include if mood else ())
        if genre:
            tags.add(genre)
        result[language, region, "|".join(map(str, sorted(tags)))] = None
    if not codes and len(players) == 2:
        tags = sorted({tag for _, _, group in result for tag in group.split("|") if tag})
        result["en", "US", "|".join(tags)] = None
    return list(result)


def affinity(movie, player):
    language, genre, mood = player
    matches = []
    if language:
        matches.append(movie["original_language"] == language)
    if genre:
        matches.append(genre in movie["genre_ids"])
    if mood:
        matches.append(tm.matches_mood(movie, mood))
    return sum(matches) / len(matches) if matches else 1.0


def shortlist(rows, players):
    """Reward both overall fit and the players least served by earlier picks."""
    movies = {m["id"]: m for m in rows}
    profiles = [p for p in players if any(p)]
    strengths = {mid: [affinity(m, p) for p in profiles] for mid, m in movies.items()}
    coverage = [0.0] * len(profiles)
    counts, chosen = {}, []

    def priority(mid):
        movie, values = movies[mid], strengths[mid]
        fit = sum(values) / len(values) if values else 1
        gain = sum(max(0, v - c) for v, c in zip(values, coverage))
        quality = min(10, movie["vote_average"]) / 10 * min(1, log1p(movie["vote_count"]) / 6)
        repeats = counts.get(movie["original_language"], 0)
        return (fit + 1.25 * gain + 0.26 * quality - 0.12 * repeats, quality, -mid)

    while movies and len(chosen) < max(5, len(players)):
        mid = max(movies, key=priority)
        movie, values = movies.pop(mid), strengths[mid]
        coverage = [max(c, v) for c, v in zip(coverage, values)]
        lang = movie["original_language"]
        counts[lang] = counts.get(lang, 0) + 1
        match = round(100 * sum(values) / len(values)) if values else None
        chosen.append((movie, match))
    return chosen


def build(action, today, token, pool, card):
    try:
        players = preferences(action.get("players"))
    except ValueError as error:
        return {"error": str(error)}
    omit = action.get("omit", [])
    if not isinstance(omit, list) or len(omit) > 40 or not all(type(x) is int for x in omit):
        return {"error": "Try starting a new round."}
    jobs = {}
    for language, region, tags in sources(players):
        task = pool.submit(movie_finder.candidates, language, region, tags, "",
                           date(tm.FIRST_YEAR, 1, 1).isoformat(), today.isoformat(), 0, 1, "", token)
        jobs[task] = language
    ready, pending = wait(jobs, timeout=8)
    for task in pending:
        task.cancel()
    failed, pool_rows = bool(pending), {}
    for future, language in jobs.items():
        if future in ready:
            try:
                pool_rows.update(tm.filtered(future.result(), today, language=language))
            except requests.RequestException:
                failed = True
    available = [m for mid, m in pool_rows.items() if mid not in omit]
    if len(available) < 2:
        return {"error": ("Some movies couldn’t load. Try again." if failed else
                          "Too few new films. Open up a preference or restart the round.")}
    films = [dict(card(movie, {}, True), match=match) for movie, match in shortlist(available, players)]
    return {"films": films, "partial": failed}
