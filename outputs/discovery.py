"""Public TMDB discovery lists. Apply session-specific history after the cache."""

from concurrent.futures import wait
from datetime import date, timedelta
from itertools import chain

import requests
import streamlit as st

if __package__:
    from .recent_movies import FIRST_YEAR, MARKETS, fetch_page, filtered, interleave
else:
    from recent_movies import FIRST_YEAR, MARKETS, fetch_page, filtered, interleave


TRENDING = "Trending Movies"
GEMS = "Hidden Gems"
NEW = "New Releases"
SECTIONS = {
    TRENDING: {"icon": "trend", "short": "Trending",
               "description": "This week’s worldwide TMDB chart. Numbers show the original chart positions."},
    GEMS: {"icon": "gem", "short": GEMS,
           "description": "Films at least a year old with a TMDB score of 7 or higher from 50–500 votes."},
    NEW: {"icon": "release", "short": NEW,
          "description": "Popular films first released in the past 90 days, newest first."},
}
# Require a story genre to keep concert recordings and making-of specials out of Gems.
STORY = (28, 12, 16, 35, 80, 18, 10751, 14, 27, 9648, 10749, 878, 53, 10752, 37)


def window(section, today):
    if section == NEW:
        return (today - timedelta(days=89)).isoformat(), today.isoformat()
    if section == GEMS:
        try:
            cutoff = today.replace(year=today.year - 1)
        except ValueError:  # February 29
            cutoff = today.replace(year=today.year - 1, day=28)
        return f"{FIRST_YEAR}-01-01", cutoff.isoformat()
    return f"{FIRST_YEAR}-01-01", today.isoformat()


@st.cache_data(ttl=10800, max_entries=160, show_spinner=False)
def page(section, country, language, number, today, _token):
    """Cache only public results, keyed by release date boundary and market."""
    start, end = window(section, today)
    params = {"page": number}
    if section == TRENDING:
        endpoint = "trending/movie/week"
    else:
        endpoint = "discover/movie"
        params.update({"primary_release_date.gte": start, "primary_release_date.lte": end,
                       "include_video": "false", "sort_by": "popularity.desc"})
        if country:
            params["with_origin_country"] = country
        if language:
            params["with_original_language"] = language
        if section == GEMS:
            params.update({"vote_average.gte": 7, "vote_count.gte": 50, "vote_count.lte": 500,
                           "with_genres": "|".join(map(str, STORY)), "sort_by": "vote_average.desc"})

    rows, _ = fetch_page(endpoint, params, _token)
    # Assign chart positions before filtering out future titles and invalid entries.
    if section == TRENDING:
        rows = [dict(row, chart_position=pos) for pos, row in enumerate(rows, 1 + 20 * (number - 1))
                if isinstance(row, dict)]
    result = []
    for movie in filtered(rows, today, language=language).values():
        # Normalize all accepted ISO forms before sorting and rendering in the browser.
        movie["release_date"] = date.fromisoformat(movie["release_date"]).isoformat()
        if not start <= movie["release_date"] <= end:
            continue
        if section == GEMS and not (
            7 <= movie["vote_average"] <= 10 and 50 <= movie["vote_count"] <= 500
            and type(movie["vote_count"]) is int and set(STORY).intersection(movie["genre_ids"])
        ):
            continue
        if country:
            movie["origin_country"] = [country]
        result.append(movie)
    return result


def start(pool, sections, today, token, language=""):
    """Load the two weekly chart pages and a bounded selection from each market."""
    jobs = {}
    for section in sections:
        if section == TRENDING:
            queries = [("", "", 1), ("", "", 2)]
        elif language:
            queries = [("", language, 1)]
        else:
            queries = [(country, lang, 1) for country, lang in MARKETS]
        jobs[section] = [pool.submit(page, section, *q, today, token) for q in queries]
    return jobs


def finish(jobs, timeout=4):
    """A slow source cannot take down the other lists or delay them indefinitely."""
    done, pending = wait(list(chain.from_iterable(jobs.values())), timeout=timeout)
    for job in pending:
        job.cancel()
    results, failed = {}, []
    for section, futures in jobs.items():
        groups = []
        for future in futures:
            if future in done and not future.cancelled():
                try:
                    groups.append(future.result())
                except requests.RequestException:
                    pass
        if len(groups) != len(futures):
            failed.append(section)
        if section == TRENDING:
            unique = {}
            for movie in chain.from_iterable(groups):
                unique.setdefault(movie["id"], movie)
            results[section] = list(unique.values())
        else:
            films = list(interleave(groups, movie_of=lambda m: m))
            if section == NEW:
                films.sort(key=lambda movie: movie["release_date"], reverse=True)
            results[section] = films
    return results, failed
