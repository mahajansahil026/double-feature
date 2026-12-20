"""Indian OTT discovery. Confirm each film against JustWatch before displaying it."""
from concurrent.futures import wait

import requests

if __package__:
    from . import recent_movies as tm
else:
    import recent_movies as tm


# Curated TMDB movie provider IDs and logo paths from the India directory.
# The directory also includes stores and unrelated add-ons. Never infer a
# subscription from a brand name, logo, rental or separate channel.
SERVICES = {
    8: ("Netflix", "/rK1KljqmbvO9HQa1PBFLILWah72.png"),
    119: ("Prime Video", "/gMZdpavHmxFNnLpMHwVxfqeux2g.png"),
    2336: ("JioHotstar", "/ledoS6EgdjTNq8F1e6wubUQer18.png"),
    232: ("ZEE5", "/uQvhdtB8skccsGHmvKi3y5bqBsX.png"),
    237: ("SonyLIV", "/coM4QWbmIOa0xJ5cGR9BRmoV25B.png"),
    309: ("Sun NXT", "/1T9VcLknesOZZen9ZgLfcDdm5Ys.png"),
    532: ("aha", "/i8cMQ9Hw8oDcOO4rV6GYlO7VBDH.png"),
    350: ("Apple TV", "/v9SnyvYt0U3KGgBH3Sbh3z4yODe.png"),
    283: ("Crunchyroll", "/uFL3c4Cq8M6WoLymlC5Y8bmGytV.png"),
    315: ("Hoichoi", "/8dgAD4EzQWMsyudVwWCFg19998L.png"),
    561: ("Lionsgate Play", "/vvUYyCXlJMfKEo24vw4cEMavzvu.png"),
    11: ("MUBI", "/k7iSlvgWzZuO4zU5PcBjhABMuia.png"),
    482: ("ManoramaMAX", "/cBaQWaCbICFJTF42ItSGRhCo1aO.png"),
    2100: ("Prime Video with Ads", "/tpwTT1FpWqLLhxUfAuDavIXDDfI.png"),
    614: ("Vi Movies & TV", "/9SVVjJ89csOM0xoeVVK8BryUf9a.png"),
    502: ("Tata Play", "/plYToJSPNPQPJi2hJrkyVA9RISS.png"),
}
SORTS = ["For you", "Most popular", "Newest first"]
LIST_SORTS = ["Recently saved", "Newest first"]
PAGE_SIZE = 20


def settings(values, today):
    """Check the complete filter set together. Never expand a bad selection to all films."""
    if not isinstance(values, dict):
        return None
    ids = values.get("ids", [])
    lang = values.get("language", "")
    genre = values.get("genre", 0)
    year = values.get("year", 0)
    source = values.get("source", "discover")
    orders = LIST_SORTS if source == "watchlist" else SORTS
    order = values.get("sort", orders[0])
    if (not isinstance(ids, list) or len(ids) > len(SERVICES)
            or any(type(i) is not int or i not in SERVICES for i in ids)
            or not isinstance(lang, str) or lang not in tm.LANGUAGES
            or type(genre) is not int or (genre and genre not in tm.GENRES)
            or type(year) is not int or (year and not tm.FIRST_YEAR <= year <= today.year)
            or order not in orders or source not in ("discover", "watchlist")):
        return None
    return {"ids": [i for i in SERVICES if i in ids], "language": lang, "genre": genre,
            "year": year, "sort": order, "source": source}


def confirmed(rows, ids, token, pool):
    """A Discover match alone does not certify how a given provider offers a title."""
    jobs = {m["id"]: pool.submit(tm.watch_providers, m["id"], token) for m in rows}
    if not jobs:
        return {}, 0
    ready, pending = wait(jobs.values(), timeout=5)
    for job in pending:
        job.cancel()
    missing = len(pending)
    matches = {}
    for mid, job in jobs.items():
        if job not in ready:
            continue
        try:
            watch = job.result()
        except requests.RequestException:
            missing += 1
            continue
        offers = {offer.get("id") for group in watch["groups"] if group["label"] == "Subscription"
                  for offer in group["offers"]}
        found = [i for i in ids if i in offers]
        if found:
            matches[str(mid)] = found
        elif watch.get("partial"):
            missing += 1
    return matches, missing


def browse(params, today, token, pool, page, watchlist, hidden):
    ids = params["ids"]
    if not ids:
        return [], 1, 1, {}, 0
    lang, genre, year = params["language"], params["genre"], params["year"] or None
    newest = params["sort"] == "Newest first"
    saved = params["source"] == "watchlist"
    if saved:
        rows = watchlist
    else:
        rows, pages = tm.discover("", lang, year, newest, page, today, token,
                                  providers=tuple(sorted(ids)), genre=genre)
    usable = tm.filtered(rows, today, year, lang).values()
    choices = [m for m in usable if (not genre or genre in m["genre_ids"]) and (saved or m["id"] not in hidden)]
    if saved:
        if newest:
            choices.sort(key=lambda m: m["release_date"], reverse=True)
        pages = max(1, (len(choices) + PAGE_SIZE - 1) // PAGE_SIZE)
        page = min(page, pages)
        choices = choices[(page-1)*PAGE_SIZE:page*PAGE_SIZE]
    matches, missing = confirmed(choices[:PAGE_SIZE], ids, token, pool)
    return [m for m in choices[:PAGE_SIZE] if str(m["id"]) in matches], page, max(1, pages), matches, missing
