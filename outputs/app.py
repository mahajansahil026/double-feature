"""Double Feature. Browser-owned ratings and lists, session scoring and server-side TMDB calls."""

import base64
import os
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date
from html import escape
from pathlib import Path

import requests
import streamlit as st

import discovery
import movie_finder
import movie_night
import release_calendar
import streaming
import taste_match
import wrapped
from personalization import profile, rank, selected_people, surprise_pick
from recent_movies import (
    COLLECTIONS, FEATURED, FIRST_YEAR, GENRES, LABELS, LANGUAGES, MARKETS, discover,
    add_watch, film_details, filmography, interleave, restored_ratings, restored_lists, search_movies,
    MOODS, LENGTHS, finder_settings, change_finder, verified_lengths,
)

HERE = Path(__file__).resolve().parent
UI = HERE / "ui"
SORTS = ["For you", "Newest first", "Most popular"]
OPTIONS = [FEATURED, *discovery.SECTIONS, *COLLECTIONS]
SHELVES = {"IN": "Indian cinema", "JP": "From Japan", "US": "Hollywood"}
# An editorial rotation drawn from the live catalog, with a landscape crop for Dune.
SPOTLIGHT = (693134, 579974, 129, 157336, 372058)
BACKDROPS = {693134: "/87IVlclAfWL6mdicU1DDuxdwXwe.jpg"}


@st.cache_resource
def discovery_pool():
    return ThreadPoolExecutor(max_workers=8, thread_name_prefix="movie-discovery")


@st.cache_resource
def calendar_pool():
    """A slow regional listing must not block discovery or OTT lookups."""
    return ThreadPoolExecutor(max_workers=6, thread_name_prefix="movie-calendar")


@st.cache_resource
def optional_pool():
    """Keep optional lookups bounded even if several viewers rate movies at once."""
    return ThreadPoolExecutor(max_workers=8, thread_name_prefix="movie-credits")


def filters(collection):
    country = COLLECTIONS.get(collection)
    return {"collection": collection, "language": dict(MARKETS).get(country, ""),
            "year": "", "sort": SORTS[0]}


def handle_action():
    state = st.session_state
    action = state.cinema.action
    if not isinstance(action, dict):
        return
    kind = action.get("kind")
    state.revision += 1
    state.notice = ""
    if state.view == "upcoming" and kind in ("rate", "lists"):
        return
    if kind == "night" and state.view == "home" and type(action.get("roundId")) is int:
        state.night_request = {k: action.get(k, []) for k in ("players", "omit", "roundId")}
        state.film_path = []
        state.surprise_id = None
        return
    if kind == "surprise" and state.view == "home":
        pool = state.catalog["finder"]["pool"]
        mid = surprise_pick(pool, state.ratings, state.surprises)
        if mid is not None and mid in state.catalog_movies:
            state.surprises = [i for i in state.surprises if i != mid][-59:] + [mid]
            state.surprise_id = mid
            state.film_path = [state.catalog_movies[mid]]
        else:
            state.film_path = []
            state.surprise_id = None
        return
    if kind == "details":
        mid = action.get("id")
        if type(mid) is not int or mid not in state.visible:
            return
        previous = state.film_path if action.get("fromDetail") else []
        if not previous:
            state.surprise_id = None
        state.film_path = [*previous[-9:], state.visible[mid]]
        return
    if kind == "back" and len(state.film_path) > 1:
        state.film_path.pop()
        return
    if kind == "retryDetails" and state.film_path:
        return
    state.film_path = []
    state.surprise_id = None
    if kind == "wrappedCard" and state.view == "wrapped":
        if state.ratings or any(item["list"] == "watched" for item in state.lists.values()):
            state.wrap_download = True
        return
    if kind == "navigate" and action.get("view") == "wrapped":
        state.wrap_from = "taste" if state.view == "taste" else "home"
        state.view = "wrapped"
        state.page = 1
        state.ask_text = state.query = ""
        return
    if kind == "finder" and state.view == "home":
        # A phone can send several changes before the first catalog request returns.
        settings = action.get("settings")
        if isinstance(settings, dict):
            for key in ("mood", "language", "minutes"):
                state.finder = change_finder(state.finder, key, settings.get(key))
        else:
            state.finder = change_finder(state.finder, action.get("key"), action.get("value"))
        return
    if kind in ("restore", "lists"):
        if kind == "restore" and "ratings" in action:
            rows = action.get("ratings")
            restored = restored_ratings(rows, date.today(), state.ratings)
            state.restore_warning = restored is None or len(restored) != len(rows)
            if restored is not None:
                state.ratings = restored
                state.refresh_favorites = True
        if "lists" in action:
            rows = action["lists"]
            restored = restored_lists(rows, date.today())
            state.list_warning = restored is None or len(restored) != len(rows)
            if restored is not None:
                state.lists = restored
            if kind == "lists" and not state.list_warning:
                mid = action.get("id")
                if action.get("status") == "stale":
                    state.notice = "Another tab changed this movie. Lists refreshed."
                elif action.get("status") == "limit":
                    state.notice = "Lists are full. Remove a film before saving another."
                elif type(mid) is int and mid in state.visible:
                    group = state.lists.get(mid, {}).get("list")
                    state.notice = {"watchlist": "Saved to watchlist", "watched": "Marked as watched",
                                    None: "Removed from list"}[group]
        return
    if kind == "clear" and state.view == "rated":
        state.ratings.clear()
        state.surprises = []
        state.restore_warning = False
        state.notice = "All ratings cleared"
        return
    if kind == "exportDate" and state.view == "upcoming":
        batch = state.get("release_batch")
        event = release_calendar.selected_event(batch, action)
        if event:
            state.export_event = (batch["films"][event["id"]]["title"], event, batch["params"]["market"])
        return
    if kind == "upcoming":
        raw = action.get("params")
        params = release_calendar.settings(raw)
        # During a month boundary, the selected month can be outside the other country's range.
        if (params is None and state.view == "upcoming" and isinstance(raw, dict)
                and raw.get("month") == state.calendar_params["month"] and raw.get("month")
                and str(raw.get("market")) in release_calendar.REGIONS):
            choices = release_calendar.months(release_calendar.local_day(raw["market"]))
            params = release_calendar.settings(dict(raw, month=min(max(raw["month"], choices[0]), choices[-1])))
        if params is not None:
            state.calendar_params = params
            state.pop("release_batch", None)
            state.view = "upcoming"
            state.ask_text = state.query = ""
            state.page = 1
        return
    if kind in ("moreDates", "retryDates") and state.view == "upcoming":
        state.date_action = kind
        return
    if kind == "streaming":
        params = streaming.settings(action.get("params"), date.today())
        if params is not None:
            state.ott = params
            state.view = "streaming"
            state.ask_text = ""
            state.query = ""
            state.page = 1
        return
    if kind == "match" and state.view == "match":
        code = action.get("code")
        state.pair_code = code if len(taste_match.decode(code)) == 2 else None
        state.pop("pair_picks", None)
        return
    if kind == "navigate" and action.get("view") in ("home", "explore", "rated", "watchlist", "watched", "taste", "match"):
        if action["view"] == "match":
            state.pair_code = ""
            state.pop("pair_picks", None)
        state.view = action["view"]
        state.ask_text = ""
        if state.view == "home":
            state.finder = finder_settings()
        if action.get("collection") in OPTIONS:
            state.filters = filters(action["collection"])
        state.page = 1
    elif kind == "ask" and isinstance(action.get("query"), str):
        state.ask_text = " ".join(action["query"][:300].split())
        state.view = "ask" if state.ask_text else "home"
        state.finder = finder_settings()
        state.query = ""
        state.page = 1
    elif kind == "search" and isinstance(action.get("query"), str):
        state.ask_text = ""
        query = str(action.get("query", ""))[:150].strip()
        state.query = query
        state.view = "search" if query else "home"
        if not query:
            state.finder = finder_settings()
        state.page = 1
    elif kind == "filter" and state.view == "explore":
        key, value = action.get("key"), action.get("value")
        if not isinstance(value, str):
            return
        if key == "collection" and value in OPTIONS:
            state.filters = filters(value)
        elif key == "language" and value in state.catalog["languages"]:
            state.filters[key] = value
        elif state.filters["collection"] in discovery.SECTIONS:
            return
        elif key == "year" and value in state.years:
            state.filters[key] = value
        elif key == "sort" and value in SORTS:
            state.filters[key] = value
        state.page = 1
    elif kind == "page" and type(action.get("step")) is int and action["step"] in (-1, 1):
        state.page = max(1, min(state.page + action["step"], state.pages))
    elif kind == "rate":
        mid = action.get("id")
        if type(mid) is not int or mid not in state.visible:
            return
        movie = state.visible[mid]
        stars = action.get("stars")
        if type(stars) is not int:
            return
        if stars == 0:
            state.ratings.pop(mid, None)
            state.notice = "Rating removed"
        elif 1 <= stars <= 5:
            # In a tie, prefer the film the viewer most recently rated.
            previous = state.ratings.pop(mid, {})
            rating = dict(previous, movie=movie, genres=movie.get("genre_ids") or [], stars=stars)
            state.ratings[mid] = rating
            # Reuse displayed metadata. If the dialog just timed out, don't block
            # Save rating by immediately retrying the same failing request.
            shown = state.get("shown_metadata")
            if shown and shown["id"] == mid and shown["day"] == state.catalog_day:
                rating.update(shown["features"])
            elif stars != 3 and "signals" not in rating:
                state.enrich_rating = mid
            state.notice = f"{movie['title']} rated {stars}/5"
            if state.view == "search":
                state.view = "home"
                state.finder = finder_settings()
                state.page = 1


def error_message(error):
    status = error.response.status_code if error.response is not None else None
    if status == 429:
        return "The movie service is busy. Try again in a minute."
    if status in (401, 403):
        return "The site owner needs to check the TMDB access token."
    return "The movie service didn’t respond. Please try again."


def features(info):
    return {"signals": info.get("signals", {}), "related": info["related"][:16]}


def enrich_rating(state, today, token):
    mid = state.pop("enrich_rating", None)
    if mid is None or mid not in state.ratings:
        return
    rating = state.ratings[mid]
    pending = optional_pool().submit(film_details, mid, rating["movie"]["original_language"],
                                     today, token)
    try:
        rating.update(features(pending.result(timeout=2.5)))
    except (TimeoutError, requests.RequestException):
        pending.cancel()


def refresh_favorites(ratings, today, token):
    """Recover richer matches without one request for every film ever rated."""
    ranked = sorted(reversed(list(ratings.values())), key=lambda r: -r["stars"])
    candidates = [r for r in ranked if r["stars"] >= 4][:3]
    candidates.extend([r for r in reversed(ranked) if r["stars"] <= 2][:1])
    jobs = {}
    for item in candidates:
        if "signals" in item:
            continue
        movie = item["movie"]
        job = optional_pool().submit(film_details, movie["id"], movie["original_language"], today, token)
        jobs[job] = item
    if jobs:
        ready, pending = wait(jobs, timeout=2.5)
        for job in pending:
            job.cancel()
        for job in ready:
            try:
                jobs[job].update(features(job.result()))
            except requests.RequestException:
                continue


def matching_credits(weights, today, token):
    people = selected_people(weights)
    if not people:
        return {}
    credits = {}
    pool = optional_pool()
    futures = {pid: pool.submit(filmography, pid, today, token)
               for pid in dict.fromkeys(pid for _, pid in people)}
    done, waiting = wait(futures.values(), timeout=2.0)
    for future in waiting:
        future.cancel()
    for role, pid in people:
        if futures[pid] in done:
            try:
                credits[role, pid] = futures[pid].result()[role]
            except requests.RequestException:
                continue
    return credits


def featured_rows(today, token, errors, year=None, order="For you", finder=None):
    groups = {}
    markets = MARKETS
    extra = {}
    if finder:
        if finder["language"]:
            markets = (("", finder["language"]),)
        extra = {"mood": finder["mood"], "minutes": finder["minutes"]}
    with ThreadPoolExecutor(max_workers=len(markets)) as pool:
        pending = {country: pool.submit(discover, country, language, year, order == "Newest first",
                                        1, today, token, **extra)
                   for country, language in markets}
        for country, future in pending.items():
            try:
                movies, _ = future.result()
                groups[country] = movies
            except requests.RequestException as error:
                errors.append(SHELVES.get(country, "Movie picks") + " · " + error_message(error))
    return groups


def card(movie, ratings, full=False):
    mid = movie["id"]
    code = movie["original_language"]
    return {
        "id": mid, "title": movie["title"], "language": LANGUAGES.get(code, code.upper()),
        "year": movie["release_date"][:4],
        "date": movie["release_date"], "lang": code,
        "minutes": movie.get("verified_minutes"),
        "genreIds": movie.get("genre_ids") or [], "countries": movie.get("origin_country") or [],
        **({"overview": movie.get("overview") or ""} if full else {}),
        "genres": [GENRES[g] for g in movie.get("genre_ids") or [] if g in GENRES],
        "poster": movie.get("poster_path"),
        "backdrop": BACKDROPS.get(mid, movie.get("backdrop_path")),
        "score": round(movie.get("vote_average") or 0, 1),
        "votes": movie.get("vote_count", 0), "chartPosition": movie.get("chart_position"),
        "stars": ratings.get(mid, {}).get("stars", 0),
    }


def make_catalog(today, token):
    state = st.session_state
    enrich_rating(state, today, token)
    ratings = state.ratings
    watched = {mid for mid, item in state.lists.items() if item["list"] == "watched"}
    watchlist = [item["movie"] for item in reversed(state.lists.values()) if item["list"] == "watchlist"]
    if state.pop("refresh_favorites", False):
        refresh_favorites(ratings, today, token)
    tastes = profile(ratings)
    section = state.filters["collection"]
    home_feeds = state.view == "home" and not any(state.finder.values())
    exploring_feed = state.view == "explore" and section in discovery.SECTIONS
    jobs = {}
    if home_feeds:
        jobs = discovery.start(discovery_pool(), discovery.SECTIONS, today, token)
    elif exploring_feed:
        jobs = discovery.start(discovery_pool(), [section], today, token, state.filters["language"])
    personal = state.view == "home" or (
        state.view == "explore" and (section == discovery.GEMS if exploring_feed
                                     else state.filters["sort"] == "For you"))
    if state.view == "streaming":
        personal = bool(state.ott["ids"]) and state.ott["sort"] == "For you"
    credits = matching_credits(tastes[0], today, token) if personal else {}
    reasons = {}
    rated = [item["movie"] for item in sorted(reversed(list(ratings.values())),
                                             key=lambda item: -item["stars"])]
    visible = {}
    shelves = []
    errors = []
    hero = []
    items = []
    taste_watched = []
    pair = None
    ott = None
    schedule = None
    recap = None
    finder = None
    ask = {"filters": [], "mode": "", "warning": ""}
    languages = LANGUAGES
    state.pages = 1

    def ordered(movies, *, expand=False, diversify=False):
        if not personal:
            return [m for m in movies if m["id"] not in ratings and m["id"] not in watched]
        entries = rank(movies, ratings, tastes, credits, LABELS,
                       expand=expand, diversify=diversify)
        for movie, _, reason in entries:
            if reason:
                reasons.setdefault(str(movie["id"]), reason)
        # Apply history after expansion so a cast or similar-film match cannot add it back.
        return [movie for movie, _, _ in entries if movie["id"] not in watched]

    def mixed_list(groups, *, expand):
        base = list(interleave(groups.values(), movie_of=lambda movie: movie))
        return ordered(base, expand=expand, diversify=True)

    shown = set()

    def add_shelf(title, movies, collection=None, limit=None):
        # A title may appear in both the mixed list and multiple country feeds.
        movies = [m for m in movies if m["id"] not in shown][:limit]
        if movies:
            shown.update(m["id"] for m in movies)
            visible.update({m["id"]: m for m in movies})
            shelves.append({"title": title, "items": [m["id"] for m in movies],
                            "collection": collection})

    def load_sections():
        feeds, failed = discovery.finish(jobs)
        if failed:
            errors.append("Some movies couldn’t load in " + ", ".join(failed) + ".")
        for name, candidates in feeds.items():
            if name == discovery.GEMS:
                # Match preferences only within qualifying films.
                feeds[name] = ordered(candidates, diversify=True)
            else:
                feeds[name] = [m for m in candidates if m["id"] not in ratings and m["id"] not in watched]
        return feeds

    try:
        if state.view == "home":
            personalized = bool(tastes[0])
            active = any(state.finder.values())
            spec = MOODS.get(state.finder["mood"])
            if active:
                # Never expand this pool with unrelated actors' films or similar titles.
                matches = featured_rows(today, token, errors, finder=state.finder)
                picks = mixed_list(matches, expand=False)[:18]
                if state.finder["minutes"]:
                    picks, incomplete = verified_lengths(
                        picks, int(state.finder["minutes"]), token, optional_pool())
                    if incomplete and not picks:
                        errors.append("Couldn’t verify running times. Try again or choose Any length.")
                visible.update({m["id"]: m for m in picks})
            else:
                groups = featured_rows(today, token, errors)
                feeds = load_sections()
                mixed = mixed_list(groups, expand=True)
                # Keep a small, session-only pool for Wrapped, even if the viewer leaves Home.
                state.wrap_pool = mixed[:60]
                available = {m["id"]: m for m in mixed if m.get("backdrop_path")}
                featured = [] if personalized else [available[mid] for mid in SPOTLIGHT if mid in available]
                if rated and ratings[rated[0]["id"]]["stars"] >= 4:
                    featured.insert(0, rated[0])
                for movie in available.values():
                    if len(featured) >= 5:
                        break
                    if movie not in featured:
                        featured.append(movie)
                featured = featured[:5] or mixed[:1]
                hero = [m["id"] for m in featured]
                visible.update({m["id"]: m for m in featured})
                picks = mixed[:18]
                saved = {m["id"] for m in watchlist[:18]}
                # Keep the chart leaders together for new viewers. Returning viewers' picks come first.
                reserved = set() if personalized else {m["id"] for m in feeds[discovery.TRENDING][:12]}
                excluded = saved | reserved
                primary = [m for m in mixed if m["id"] not in excluded][:18]
                add_shelf("Picked for you" if personalized else "Popular now", primary, FEATURED)
                add_shelf("My watchlist", watchlist[:18], "watchlist")
                if len(rated) > 1 or (rated and ratings[rated[0]["id"]]["stars"] < 4):
                    label = "Your top ratings" if ratings[rated[0]["id"]]["stars"] >= 4 else "Your ratings"
                    add_shelf(label, rated[:18], "rated")
                for name, movies in feeds.items():
                    add_shelf(name, movies, name, limit=12)
                for country, movies in groups.items():
                    name = next(key for key, code in COLLECTIONS.items() if code == country)
                    add_shelf(SHELVES[country], ordered(movies), name)
            finder = {
                **state.finder, "active": active, "pool": [m["id"] for m in picks],
                "moods": {key: value.name for key, value in MOODS.items()}, "lengths": LENGTHS,
                "title": spec.title if spec else "Your matches",
                "description": spec.description if spec else "",
            }
        elif state.view == "wrapped":
            recap = wrapped.summary(ratings, state.lists)
            recap["from"] = state.get("wrap_from", "home")
            recap["picks"] = []
            for mid in set(recap["covers"] + recap["top"] + recap["gems"]):
                visible[mid] = (ratings.get(mid) or state.lists[mid])["movie"]
            if recap["total"]:
                # Rerank existing candidates after edits. Never fetch a second catalog for a recap.
                saved = set(state.lists)
                for film, score, reason in rank(state.get("wrap_pool", []), ratings, tastes, {}, LABELS,
                                                 diversify=True):
                    mid = film["id"]
                    if mid in saved or score < 0 or (recap["favorites"] and not reason):
                        continue
                    recap["picks"].append(mid)
                    visible[mid] = film
                    if reason:
                        reasons[str(mid)] = reason
                    if len(recap["picks"]) == 3:
                        break
        elif state.view == "upcoming":
            batch = state.get("release_batch")
            market_day = release_calendar.local_day(state.calendar_params["market"])
            action = state.pop("date_action", None)
            if not batch or batch["today"] != market_day.isoformat() or action:
                batch = release_calendar.load(state.calendar_params, token, calendar_pool(),
                                              batch if action else None, day=market_day, retry=action == "retryDates")
                state.release_batch = batch
                state.calendar_params = batch["params"]
            schedule = {k: v for k, v in batch.items() if k not in ("films", "unverified")}
            visible.update(batch["films"])
        elif state.view == "streaming":
            ott = {"params": state.ott, "services": [
                {"id": pid, "name": name, "logo": logo}
                for pid, (name, logo) in streaming.SERVICES.items()],
                "genres": GENRES, "sorts": streaming.SORTS, "listSorts": streaming.LIST_SORTS,
                "matches": {}, "missing": 0}
            films, state.page, state.pages, ott["matches"], ott["missing"] = streaming.browse(
                state.ott, today, token, optional_pool(), state.page, watchlist, watched | ratings.keys())
            # Keep the catalog restricted to verified subscription offers, even for favorites.
            items = ordered(films, expand=False) if personal else films
        elif state.view == "match":
            people = taste_match.decode(state.pair_code)
            pair = {"genres": GENRES, "people": people, "code": state.pair_code if people else "",
                    "invalid": state.pair_code != "" and not people}
            if len(people) == 2:
                pair.update(taste_match.compare(people))
                # Preserve the shared order when this viewer edits a rating or bookmark.
                if state.get("pair_day") != today or "pair_picks" not in state:
                    state.pair_picks = taste_match.recommend(people, today, token, discovery_pool())
                    state.pair_day = today
                items, pair["partial"] = state.pair_picks
                reasons = {str(movie["id"]): taste_match.reason(movie, people) for movie in items}
        elif state.view in ("rated", "taste"):
            items = rated
            if state.view == "taste":
                # Use only validated session cards. An ID can be both watched and rated.
                history = [entry["movie"] for entry in reversed(state.lists.values())
                           if entry["list"] == "watched"]
                taste_watched = [movie["id"] for movie in history]
                visible.update({movie["id"]: movie for movie in history})
        elif state.view in ("watchlist", "watched"):
            items = [item["movie"] for item in reversed(state.lists.values()) if item["list"] == state.view]
        elif state.view == "ask":
            try:
                items, reasons, ask = movie_finder.find(
                    state.ask_text, today, token, discovery_pool(), ratings, watched)
            except movie_finder.Guidance as error:
                ask["message"] = str(error)
        elif state.view == "search":
            found, state.pages = search_movies(state.query, today, state.page, token)
            items = list(found.values())
        else:
            params = state.filters
            year = int(params["year"]) if params["year"] else None
            if exploring_feed:
                items = load_sections()[section]
                if section == discovery.TRENDING:
                    # Only offer languages present in the weekly chart. Keep an active
                    # selection available if the last matching film was just rated.
                    lang = params["language"]
                    codes = {m["original_language"] for m in items} | {"", lang}
                    languages = {key: name for key, name in LANGUAGES.items() if key in codes}
                    for code in sorted(codes - languages.keys()):
                        if code.isascii() and code.isalpha() and 2 <= len(code) <= 3:
                            languages[code] = code.upper()
                    items = [m for m in items if not lang or m["original_language"] == lang]
            elif params["collection"] == FEATURED:
                groups = featured_rows(today, token, errors, year, params["sort"])
                items = mixed_list(groups, expand=year is None)
                if params["sort"] == "Newest first":
                    items.sort(key=lambda m: m["release_date"], reverse=True)
                elif params["sort"] == "Most popular":
                    items.sort(key=lambda m: m.get("popularity", 0), reverse=True)
            else:
                movies, state.pages = discover(COLLECTIONS[params["collection"]], params["language"],
                                               year, params["sort"] == "Newest first", state.page, today, token)
                items = ordered(movies)
    except requests.RequestException as error:
        errors.append(error_message(error))

    visible.update({m["id"]: m for m in items})
    if personal and tastes[0]:
        # Distinguish general discovery from a verified link to a specific favorite.
        for mid in visible.keys() - ratings.keys():
            reasons.setdefault(str(mid), ("", "A catalog pick for variety. It has no strong match to your ratings yet."))
    state.catalog_movies = visible
    return {
        "view": state.view, "filters": state.filters,
        "collections": OPTIONS, "languages": languages, "sorts": SORTS,
        "sections": discovery.SECTIONS,
        "ask": {**ask, "query": state.ask_text, "examples": movie_finder.EXAMPLES},
        "years": state.years, "query": state.query, "page": state.page, "pages": state.pages,
        "items": [m["id"] for m in items], "hero": hero, "shelves": shelves,
        "finder": finder, "tasteWatched": taste_watched, "pair": pair, "ott": ott,
        "schedule": schedule, "wrapped": recap,
        "ratedCount": len(rated), "errors": errors,
        "watchCount": len(watchlist), "watchedCount": len(watched),
        "listOrder": ",".join(f"{mid}:{item['list']}:{item['added']}" for mid, item in state.lists.items()),
        "listWarning": state.get("list_warning", False),
        "ratingOrder": ",".join(f"{mid}:{item['stars']}" for mid, item in ratings.items()),
        "restoreWarning": state.get("restore_warning", False),
        "reasons": {str(mid): reasons[str(mid)] for mid in visible if str(mid) in reasons},
        "personalized": personal and bool(tastes[0]),
    }


def make_view(today, token):
    state = st.session_state
    request = state.pop("night_request", None)
    # Keep the underlying list stable while hopping between related films.
    if (not state.film_path and request is None) or state.get("catalog_day") != today:
        state.catalog = make_catalog(today, token)
        state.catalog_day = today
    visible = state.catalog_movies.copy()
    full = set(state.catalog["hero"])
    detail = None
    state.shown_metadata = None
    if state.film_path:
        film = state.film_path[-1]
        mid = film["id"]
        full.add(mid)
        visible[mid] = film
        surprise = state.surprise_id == mid and len(state.film_path) == 1
        detail = {"id": mid, "canBack": len(state.film_path) > 1, "surprise": surprise,
                  "another": surprise and len(state.catalog["finder"]["pool"]) > 1}
        state.shown_metadata = {"id": mid, "day": today, "features": {}}
        try:
            info = film_details(mid, film["original_language"], today, token)
            state.shown_metadata["features"] = features(info)
            related = [] if state.view == "upcoming" else [m for m in info["related"] if m["id"] not in state.ratings
                       and state.lists.get(m["id"], {}).get("list") != "watched"][:10]
            if not film.get("overview") and info.get("overview"):
                visible[mid] = dict(film, overview=info["overview"])
            visible.update({m["id"]: m for m in related})
            detail.update({k: v for k, v in info.items() if k not in ("signals", "related", "overview")},
                          related=[m["id"] for m in related])
            if state.view == "upcoming":
                detail.pop("watch", None)
            elif "watch" not in detail:
                add_watch([detail], token, optional_pool())
        except requests.RequestException:
            detail["error"] = ("Extra details couldn’t load." if state.view == "upcoming"
                               else "Extra details couldn’t load. You can still rate this movie.")
    night_result = None
    if request is not None:
        night_result = dict(movie_night.build(request, today, token, discovery_pool(), card),
                            roundId=request["roundId"])
        add_watch(night_result.get("films", []), token, optional_pool())
    state.visible = visible
    return {
        **state.catalog, "detail": detail, "revision": state.revision,
        "nightGenres": GENRES if state.view == "home" else {},
        "platformIds": list(streaming.SERVICES),
        "nightResult": night_result,
        "movies": {str(mid): card(movie, state.ratings, mid in full)
                   for mid, movie in visible.items()},
        "notice": state.get("notice", ""),
    }


@st.dialog("Add to calendar")
def export_release(title, event, market):
    name, content = release_calendar.calendar_file(title, event, market)
    day = date.fromisoformat(event["date"])
    country = release_calendar.REGIONS[market]
    st.html(f'<div style="font:600 18px/1.4 DM Sans,sans-serif;overflow-wrap:anywhere">'
            f'{escape(title)}<br><span style="font-size:15px;color:#ffc142">'
            f'{day:%A, %d %B %Y}</span></div>')
    st.caption(f'{country} · {event["format"]} · All-day event')
    st.download_button("Download calendar file (.ics)", content, file_name=name,
                       mime="text/calendar", on_click="ignore", key="release_export", width="stretch")
    st.caption("Open the file in your calendar app to save the date. Release dates can change. "
               "This event won’t update automatically.")


@st.dialog("Your Wrapped card")
def wrapped_card(stats):
    image = wrapped.portrait(stats)
    st.download_button("Save card as PNG", image, file_name="Double-Feature-Wrapped.png",
                       mime="image/png", key="release_export", on_click="ignore", width="stretch")
    st.caption("Share the saved picture on WhatsApp or Instagram. Film titles stay off the card.")
    st.image(image, width=228)


@st.fragment
def render_catalog(cinema, token):
    # Keep the application shell and embedded font outside interactive reruns.
    state = st.session_state
    today = date.today()
    if "view" not in state:
        links = st.query_params.get_all("match")
        state.view = "match" if links else "home"
        state.pair_code = ""
        if links:
            state.pair_code = links[0] if len(links) == 1 and taste_match.decode(links[0]) else None
    state.setdefault("revision", 0)
    state.setdefault("query", "")
    state.setdefault("ask_text", "")
    state.setdefault("filters", filters("India"))
    state.setdefault("page", 1)
    state.setdefault("ratings", {})
    state.setdefault("lists", {})
    state.setdefault("film_path", [])
    state.setdefault("finder", finder_settings())
    state.setdefault("surprise_id", None)
    state.setdefault("surprises", [])
    state.years = [""] + [str(y) for y in range(today.year, FIRST_YEAR - 1, -1)]
    if "catalog" in state:
        data = make_view(today, token)
    else:
        with st.spinner("Loading movies…"):
            data = make_view(today, token)
    cinema(data=data, key="cinema", on_action_change=handle_action)
    event = state.pop("export_event", None)
    if event:
        export_release(*event)
    elif state.pop("wrap_download", False) and data.get("wrapped", {}):
        wrapped_card(data["wrapped"])


def main():
    st.set_page_config(page_title="Double Feature 3.0", page_icon="🎬", layout="wide")
    token = os.environ.get("TMDB_READ_TOKEN", "").strip()
    path = HERE.parent / "work" / "tmdb-token.txt"
    if not token and path.is_file():
        token = path.read_text(encoding="utf-8-sig").strip()
    if not token:
        st.info("The site owner needs to configure the TMDB Read Access Token to enable the catalog.")
        return

    font = base64.b64encode((UI / "dm-sans.woff2").read_bytes()).decode("ascii")
    shell = (UI / "shell.css").read_text(encoding="utf-8").replace("FONT_DATA", font)
    st.html(f"<style>{shell}</style>")
    cinema = st.components.v2.component(
        "double_feature", html='<div id="df"></div>',
        css="\n".join((UI / name).read_text(encoding="utf-8")
                      for name in ("cinema.css", "night.css", "watch.css", "taste.css", "match.css", "streaming.css",
                                   "releases.css", "wrapped.css")),
        js="\n".join((UI / name).read_text(encoding="utf-8")
                     for name in ("ratings.js", "watch.js", "night.js", "taste.js", "match.js", "streaming.js",
                                  "releases.js", "wrapped.js", "cinema.js")),
    )
    render_catalog(cinema, token)


main()
