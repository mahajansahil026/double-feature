"""Movie catalog for the public Double Feature app."""

from datetime import date
from concurrent.futures import wait
from itertools import zip_longest
from math import isfinite
import re
from typing import NamedTuple

import requests
import streamlit as st

if __package__:
    from .personalization import profile, rank
else:
    from personalization import profile, rank


FIRST_YEAR = 2000
FEATURED = "Featured"
COLLECTIONS = {
    "India": "IN", "Japan": "JP", "Hollywood (USA)": "US", "Worldwide": "",
    "United Kingdom": "GB", "Canada": "CA", "Australia": "AU",
    "United Arab Emirates": "AE", "Singapore": "SG", "South Korea": "KR",
    "Spain": "ES", "France": "FR", "Germany": "DE", "China": "CN",
}
# Each featured market earns its own places, independent of global popularity.
MARKETS = (("IN", ""), ("JP", "ja"), ("US", "en"))
LANGUAGES = {
    "": "All languages", "hi": "Hindi", "ta": "Tamil", "te": "Telugu",
    "ml": "Malayalam", "kn": "Kannada", "bn": "Bengali", "mr": "Marathi",
    "pa": "Punjabi", "gu": "Gujarati", "or": "Odia", "as": "Assamese",
    "ur": "Urdu", "ja": "Japanese", "en": "English", "ko": "Korean",
    "es": "Spanish", "fr": "French", "zh": "Chinese", "de": "German",
}
GENRES = {
    28: "Action", 12: "Adventure", 16: "Animation", 35: "Comedy", 80: "Crime",
    99: "Documentary", 18: "Drama", 10751: "Family", 14: "Fantasy", 27: "Horror",
    10402: "Music", 9648: "Mystery", 10749: "Romance", 878: "Sci-Fi",
    53: "Thriller", 10752: "War", 37: "Western",
}
LABELS = {"language": LANGUAGES, "genre": GENRES,
          "country": {code: name for name, code in COLLECTIONS.items() if code}}
LABELS["country"]["US"] = "the US"


class Mood(NamedTuple):
    name: str
    title: str
    description: str
    include: tuple
    exclude: tuple = ()


# A movie must match at least one included genre and none of the exclusions.
MOODS = {
    "laugh": Mood("Make me laugh", "Comedy picks", "Comedies without the horror.", (35,), (27,)),
    "love": Mood("Romance", "Romantic picks", "Love stories and romantic comedies.", (10749,)),
    "fear": Mood("Scare me", "Horror picks", "Horror films for a night of scares.", (27,)),
    "action": Mood("Action", "Action picks", "Action and adventure films.", (28, 12)),
    "brain": Mood("Mind-bending", "Mind-bending picks", "Sci-fi and mysteries that keep you guessing.", (878, 9648)),
    "cry": Mood("A good cry", "Emotional picks", "Dramas with less emphasis on action.", (18,), (28, 27, 35)),
    "sun": Mood("Feel-good", "Feel-good picks", "Lighter comedies, music and family films.",
                (35, 10402, 10751), (27, 80, 53, 10752, 18)),
    "clue": Mood("Mystery", "Suspense picks", "Mysteries, crime films and thrillers.", (9648, 80, 53)),
    "family": Mood("Family time", "Family picks", "Family films. Check the age rating before watching with children.",
                   (10751,), (27, 80, 53, 10752)),
}
LENGTHS = {"": "Any length", "90": "Up to 90 min", "120": "Up to 2 hours", "150": "Up to 2h 30m"}


def finder_settings(mood="", language="", minutes=""):
    return {"mood": mood, "language": language, "minutes": minutes}


def change_finder(settings, key, value):
    if key == "reset":
        return finder_settings()
    options = {"mood": MOODS, "language": LANGUAGES, "minutes": LENGTHS}
    if (isinstance(key, str) and key in options and isinstance(value, str)
            and (value == "" or value in options[key])):
        return {**settings, key: value}
    return settings


def matches_mood(movie, mood):
    if not mood:
        return True
    tags = set(movie.get("genre_ids") or [])
    spec = MOODS[mood]
    return not tags.isdisjoint(spec.include) and tags.isdisjoint(spec.exclude)


@st.cache_data(ttl=21600, max_entries=2048, show_spinner=False)
def movie_minutes(mid, _token):
    """Check the individual record. Some discovery hits exceed the requested runtime."""
    data = fetch_json(f"movie/{mid}", {}, _token)
    if data.get("id") != mid or data.get("adult") or data.get("video"):
        return None
    minutes = data.get("runtime")
    return minutes if type(minutes) is int and minutes > 0 else None


def verified_lengths(candidates, maximum, token, pool):
    """Check a bounded shortlist concurrently and preserve its original rank order."""
    pending = [(movie, pool.submit(movie_minutes, movie["id"], token)) for movie in candidates[:12]]
    if not pending:
        return [], False
    ready, waiting = wait([job for _, job in pending], timeout=4)
    for job in waiting:
        job.cancel()
    result = []
    failed = bool(waiting)
    for movie, job in pending:
        if job not in ready:
            continue
        try:
            duration = job.result()
        except requests.RequestException:
            failed = True
            continue
        if duration and duration <= maximum:
            result.append(dict(movie, verified_minutes=duration))
    return result, failed


def movie_label(movie):
    code = movie["original_language"]
    language = LANGUAGES.get(code, code.upper())
    return f"{movie['title']} ({movie['release_date'][:4]}) · {language}"


def eligible(movie, today, year=None, language=""):
    """Apply the same release dates to search results, collections and similar movies."""
    if not isinstance(movie, dict) or movie.get("media_type", "movie") != "movie":
        return False
    try:
        released = date.fromisoformat(movie.get("release_date") or "")
    except (TypeError, ValueError):
        return False
    return (
        date(FIRST_YEAR, 1, 1) <= released <= today
        and (year is None or released.year == year)
        and type(movie.get("id")) is int and movie["id"] > 0
        and isinstance(movie.get("title"), str) and movie["title"].strip()
        and isinstance(movie.get("original_language"), str) and movie["original_language"]
        and (not language or movie["original_language"] == language)
        and not movie.get("adult") and not movie.get("video") and not movie.get("softcore")
    )


def fetch_json(endpoint, params, token):
    headers = {"Authorization": "Bearer " + token}
    options = {"language": "en-US", "include_adult": "false", **params}
    optional = endpoint.startswith("person/") or endpoint.endswith("/watch/providers")
    timeout = (1.5, 3) if optional else (3, 8)
    # Some networks can reach only one of TMDB's two API hostnames.
    for host in ("api.tmdb.org", "api.themoviedb.org"):
        try:
            response = requests.get(f"https://{host}/3/{endpoint}", params=options,
                                    headers=headers, timeout=timeout)
        except (requests.ConnectionError, requests.Timeout):
            if host == "api.tmdb.org":
                continue
            raise
        # Only try another gateway for temporary gateway failures.
        if response.status_code not in (502, 503, 504):
            break
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise requests.RequestException("Invalid movie response")
    return payload


def fetch_page(endpoint, params, token):
    payload = fetch_json(endpoint, params, token)
    if (not isinstance(payload.get("results"), list)
            or type(payload.get("total_pages")) is not int or payload["total_pages"] < 0):
        raise requests.RequestException("Invalid movie list")
    return payload["results"], min(payload["total_pages"], 500)


def filtered(movies, today, year=None, language=""):
    """Keep valid films usable if individual optional TMDB fields are malformed."""
    result = {}
    for movie in movies:
        if not eligible(movie, today, year, language):
            continue
        item = movie.copy()
        genres = item.get("genre_ids")
        item["genre_ids"] = [g for g in genres if type(g) is int] if isinstance(genres, list) else []
        for field in ("vote_average", "vote_count", "popularity"):
            value = item.get(field)
            if (type(value) not in (int, float) or value < 0 or
                    (type(value) is float and not isfinite(value))):
                item[field] = 0
        for field in ("overview", "backdrop_path", "poster_path"):
            if not isinstance(item.get(field), str):
                item.pop(field, None)
        countries = item.get("origin_country")
        if not isinstance(countries, list):
            item.pop("origin_country", None)
        result.setdefault(item["id"], item)
    return result


def restored_ratings(rows, today, previous):
    """Rebuild an ordered profile from untrusted browser cards, never URLs or credits."""
    return _restore_cards(rows, today, previous, lists=False)


def restored_lists(rows, today):
    """The latest entry for a TMDB ID determines which list it belongs to."""
    return _restore_cards(rows, today, {}, lists=True)


def _restore_cards(rows, today, previous, *, lists):
    if not isinstance(rows, list) or len(rows) > 2000:
        return None
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        mid, stars = row.get("id"), row.get("stars")
        code, released, title = row.get("lang"), row.get("date"), row.get("title")
        if lists:
            group, added = row.get("list"), row.get("added")
            if (group not in ("watchlist", "watched") or type(added) is not int
                    or not 0 < added <= 8640000000000000):
                continue
        elif type(stars) is not int or not 1 <= stars <= 5:
            continue
        if (type(mid) is not int or not 0 < mid <= 2147483647
                or not isinstance(code, str) or not re.fullmatch("[a-z]{2,3}", code)
                or not isinstance(title, str) or not 0 < len(title) <= 512
                or not isinstance(released, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", released)):
            continue
        movie = dict(id=mid, original_language=code, release_date=released, title=title)
        if not eligible(movie, today):
            continue
        genres, origins = row.get("genres"), row.get("countries")
        movie["genre_ids"] = [g for g in genres[:24] if type(g) is int and g in GENRES] if isinstance(genres, list) else []
        movie["origin_country"] = [c for c in origins[:12] if isinstance(c, str) and
                                   re.fullmatch("[A-Z]{2}", c)] if isinstance(origins, list) else []
        for name in ("poster", "backdrop"):
            path = row.get(name)
            if isinstance(path, str) and re.fullmatch(r"/[a-zA-Z0-9_-]{1,160}\.(?:jpg|jpeg|png|webp)", path):
                movie[name + "_path"] = path
        score, overview = row.get("score"), row.get("overview")
        votes = row.get("votes")
        if type(votes) is int and 0 < votes <= 9007199254740991:
            movie["vote_count"] = votes
        if type(score) in (float, int) and 0 <= score <= 10:
            movie["vote_average"] = score
        if isinstance(overview, str):
            movie["overview"] = overview[:1200]
        # Keep features already fetched in this session when another tab edits a rating.
        if lists:
            item = dict(movie=movie, list=group, added=added)
        else:
            item = dict(previous.get(mid, {}), stars=stars, movie=movie, genres=movie["genre_ids"])
        result.pop(mid, None)
        result[mid] = item
    return result


def records(payload, section, key="results"):
    group = payload.get(section)
    rows = group.get(key) if isinstance(group, dict) else None
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def movie_signals(payload):
    """Keep credit IDs on the server. Never join on names alone."""
    people = {}
    for person in records(payload, "credits", "crew"):
        pid = person.get("id")
        if (person.get("job") == "Director" and type(pid) is int and pid > 0
                and isinstance(person.get("name"), str) and person["name"]):
            people["director", pid] = ("director", pid, person["name"], 1.0)
    leads = 0
    for person in records(payload, "credits", "cast"):
        pid = person.get("id")
        if (type(pid) is int and pid > 0 and ("actor", pid) not in people
                and isinstance(person.get("name"), str) and person["name"]):
            people["actor", pid] = ("actor", pid, person["name"], (1.0, 0.6, 0.4)[leads])
            leads += 1
            if leads == 3:
                break
    countries = payload.get("origin_country")
    return {"people": list(people.values()),
            "origin_country": countries if isinstance(countries, list) else []}


@st.cache_data(ttl=21600, max_entries=256, show_spinner=False)
def filmography(pid, today, _token):
    """Cache public acting and directing credits separately from viewer ratings."""
    payload = fetch_json(f"person/{pid}/movie_credits", {}, _token)
    if payload.get("id") != pid:
        raise requests.RequestException("Mismatched person credits")
    result = {}
    for role, field in (("actor", "cast"), ("director", "crew")):
        rows = payload.get(field)
        rows = rows if isinstance(rows, list) else []
        if role == "director":
            rows = [m for m in rows if isinstance(m, dict) and m.get("job") == "Director"]
        films = list(filtered(rows, today).values())
        films.sort(key=lambda m: -(m.get("vote_count") or 0))
        result[role] = films[:60]
    return result


def trailers(videos, language):
    """Use only trailer records with a valid provider ID, never a supplied URL."""
    options = {}
    for video in videos:
        if video.get("type") != "Trailer":
            continue
        site, key = video.get("site"), video.get("key")
        if not isinstance(key, str):
            continue
        if site == "YouTube" and re.fullmatch(r"[a-zA-Z0-9_-]{11}", key):
            url = "https://www.youtube.com/watch?v=" + key
        elif site == "Vimeo" and re.fullmatch(r"[0-9]{1,12}", key):
            url = "https://vimeo.com/" + key
        else:
            continue
        code = video.get("iso_639_1")
        if not isinstance(code, str):
            code = ""
        name = video.get("name") if isinstance(video.get("name"), str) else "Trailer"
        # Some Japanese promos are marked as trailers even though 特報 means teaser.
        promo = bool(re.search(r"特報|teaser|promo|festival|fest [0-9]", name, re.IGNORECASE))
        if promo:
            continue
        priority = (bool(video.get("official")), code == language, code == "en")
        options.setdefault(url, (priority, {"url": url, "site": site, "name": name,
                                           "language": LANGUAGES.get(code, "")}))
    ranked = sorted(options.values(), key=lambda item: item[0], reverse=True)
    return [item[1] for item in ranked[:4]]


WATCH_TYPES = (("free", "Free"), ("ads", "Free with ads"), ("flatrate", "Subscription"),
               ("rent", "Rent"), ("buy", "Buy"))


def india_watch(payload, mid):
    """Extract only India. None means a failed lookup, empty groups mean no listings."""
    if not isinstance(payload, dict) or payload.get("id", mid) != mid:
        return None
    results = payload.get("results")
    if not isinstance(results, dict):
        return None
    india = results.get("IN", {})
    if not isinstance(india, dict):
        return None
    link = india.get("link")
    if not isinstance(link, str) or not re.fullmatch(
            rf"https://www\.themoviedb\.org/movie/{mid}(?:-[\w%.-]+)?/watch\?locale=IN", link):
        link = ""
    groups = []
    incomplete = False
    for key, label in WATCH_TYPES:
        rows = india.get(key, [])
        if not isinstance(rows, list):
            incomplete = True
            continue
        offers, ids, names = [], set(), set()
        for row in rows:
            name = row.get("provider_name") if isinstance(row, dict) else None
            if not isinstance(name, str) or not name.strip():
                incomplete = True
                continue
            name = " ".join(name.split())
            pid = row.get("provider_id")
            if type(pid) is not int or pid <= 0:
                incomplete = True
                continue
            if pid in ids or name.casefold() in names:
                continue
            ids.add(pid)
            names.add(name.casefold())
            logo = row.get("logo_path")
            if not isinstance(logo, str) or not re.fullmatch(r"/[\w-]+\.(?:png|jpe?g|webp)", logo, re.I):
                logo = ""
            offer = {"name": name, "logo": logo}
            if key == "flatrate":
                offer["id"] = pid
            offers.append(offer)
        if offers:
            groups.append({"label": label, "offers": offers})
    if incomplete and not groups:
        return None
    return {"groups": groups, "link": link, "partial": incomplete}


@st.cache_data(ttl=21600, max_entries=1024, show_spinner=False)
def watch_providers(mid, _token):
    """Dedicated lookup for group picks and an omitted movie detail response."""
    payload = fetch_json(f"movie/{mid}/watch/providers", {}, _token)
    result = india_watch(payload, mid)
    if payload.get("id") != mid or result is None:
        raise requests.RequestException("Invalid availability response")
    return result


def add_watch(films, token, pool):
    """Limit the wait for the whole shortlist. Never delay voting for one slow service."""
    jobs = {m["id"]: pool.submit(watch_providers, m["id"], token)
            for m in films if m.get("watch") is None}
    if not jobs:
        return
    ready, pending = wait(jobs.values(), timeout=2.5)
    for job in pending:
        job.cancel()
    for film in films:
        job = jobs.get(film["id"])
        if job in ready:
            try:
                film["watch"] = job.result()
            except requests.RequestException:
                continue


@st.cache_data(ttl=21600, max_entries=512, show_spinner=False)
def film_details(mid, language, today, _token):
    """Cache public metadata only. Viewer-specific exclusions happen after lookup."""
    payload = fetch_json(f"movie/{mid}", {
        "append_to_response": "credits,videos,recommendations,similar,watch/providers",
        "include_video_language": ",".join(dict.fromkeys((language, "en", "null"))),
    }, _token)
    if payload.get("id") != mid:
        raise requests.RequestException("Mismatched movie details")
    directors = list(dict.fromkeys(
        person["name"] for person in records(payload, "credits", "crew")
        if person.get("job") == "Director" and isinstance(person.get("name"), str)
        and person["name"].strip()
    ))
    cast = []
    seen = set()
    for person in records(payload, "credits", "cast"):
        if not isinstance(person.get("name"), str) or not person["name"].strip():
            continue
        pid = person["id"] if type(person.get("id")) is int else person["name"]
        if pid in seen:
            continue
        seen.add(pid)
        cast.append({"name": person["name"], "role": person.get("character") or "",
                     "photo": person.get("profile_path")})
        if len(cast) == 10:
            break
    # Preserve TMDB ordering within each group, leading with same-language titles.
    related = filtered(records(payload, "recommendations") + records(payload, "similar"), today)
    related.pop(mid, None)
    candidates = sorted(related.values(), key=lambda m: m["original_language"] != language)
    minutes = payload.get("runtime")
    signals = movie_signals(payload)
    watch = india_watch(payload.get("watch/providers"), mid)
    return {
        "directors": directors, "cast": cast,
        **({"watch": watch} if watch is not None else {}),
        **({"overview": payload["overview"]} if isinstance(payload.get("overview"), str) else {}),
        **({"signals": signals} if any(signals.values()) else {}),
        "runtime": minutes if type(minutes) is int and minutes > 0 else None,
        "trailers": trailers(records(payload, "videos"), language),
        "related": candidates,
    }


@st.cache_data(ttl=21600, max_entries=256, show_spinner=False)
def search_movies(query, today, page, _token):
    """Search all countries so a browsing filter cannot hide a known title."""
    literal = query = query.strip()
    year = None
    match = re.fullmatch(r"(.+?)\s*\((\d{4})\)", query)
    explicit_year = bool(match)
    if not match:
        # Leave numbers in titles like Wonder Woman 1984 and Blade Runner 2049 intact.
        match = re.fullmatch(r"(.+?)\s+(\d{4})", query)
        if match and not FIRST_YEAR <= int(match[2]) <= today.year:
            match = None
    if match:
        query, year = match[1], int(match[2])
    if not query or (year is not None and not FIRST_YEAR <= year <= today.year):
        return {}, 0
    params = {"query": query, "page": page}
    if year is not None:
        params["primary_release_year"] = year
    movies, pages = fetch_page("search/movie", params, _token)
    if year is not None and not explicit_year and page == 1:
        # A trailing year can be part of a title. Include literal matches first.
        try:
            exact, _ = fetch_page("search/movie", {"query": literal, "page": 1}, _token)
        except requests.RequestException:
            exact = []
        matches = {mid: m for mid, m in filtered(exact, today).items()
                   if m["title"].casefold() == literal.casefold()}
        return {**matches, **filtered(movies, today, year)}, max(pages, int(bool(matches)))
    return filtered(movies, today, year), pages


@st.cache_data(ttl=21600, max_entries=512, show_spinner=False)
def discover(country, language, year, newest, page, today, _token, *, mood="", minutes="",
             providers=(), genre=0):
    start = date(year or FIRST_YEAR, 1, 1)
    end = min(today, date(year or today.year, 12, 31))
    params = {
        "primary_release_date.gte": start.isoformat(),
        "primary_release_date.lte": end.isoformat(),
        "include_video": "false", "page": page,
        "sort_by": "primary_release_date.desc" if newest else "popularity.desc",
    }
    # A release region can include re-releases of much older foreign films.
    if country:
        params["with_origin_country"] = country
    if language:
        params["with_original_language"] = language
    if providers:
        params.update(watch_region="IN", with_watch_monetization_types="flatrate",
                      with_watch_providers="|".join(map(str, providers)))
        if genre:
            params["with_genres"] = str(genre)
    if mood:
        spec = MOODS[mood]
        params["with_genres"] = "|".join(map(str, spec.include))
        if spec.exclude:
            params["without_genres"] = ",".join(map(str, spec.exclude))
    if minutes:
        # Narrow the list before checking each shortlisted title against its own record.
        params.update({"with_runtime.gte": 1, "with_runtime.lte": int(minutes)})
    movies, pages = fetch_page("discover/movie", params, _token)
    found = list(filtered(movies, today, year, language).values())
    if mood:
        found = [m for m in found if matches_mood(m, mood)]
    if minutes:
        found = [m for m in found if "runtime" not in m or
                 (type(m["runtime"]) is int and 0 < m["runtime"] <= int(minutes))]
    if country:
        found = [dict(movie, origin_country=[country]) for movie in found]
    return found, pages


def recommend(movies, ratings):
    """Rank a supplied list without making network requests."""
    return rank(movies, ratings, profile(ratings), {}, LABELS)


def interleave(groups, movie_of=lambda item: item[0]):
    """Alternate markets, skipping co-productions already shown."""
    seen = set()
    for row in zip_longest(*groups):
        for entry in row:
            if entry and movie_of(entry)["id"] not in seen:
                seen.add(movie_of(entry)["id"])
                yield entry
