"""Regional TMDB discovery and local genre-based recommendations."""

import os
import re
from collections import Counter
from datetime import date
from math import sqrt

import requests
import streamlit as st


LANGUAGES = {"English": "en", "Hindi": "hi", "Tamil": "ta", "Telugu": "te", "Malayalam": "ml",
             "Kannada": "kn", "Bengali": "bn", "Marathi": "mr", "Punjabi": "pa", "Gujarati": "gu",
             "Japanese": "ja", "Korean": "ko", "Spanish": "es", "French": "fr", "Mandarin Chinese": "zh"}
REGIONS = {"India": "IN", "United States": "US", "United Kingdom": "GB", "Canada": "CA",
           "Australia": "AU", "United Arab Emirates": "AE", "Singapore": "SG", "Japan": "JP",
           "South Korea": "KR", "Spain": "ES", "France": "FR", "Germany": "DE", "China": "CN"}
GENRES = {28: "Action", 12: "Adventure", 16: "Animation", 35: "Comedy", 80: "Crime",
          99: "Documentary", 18: "Drama", 10751: "Children's", 14: "Fantasy", 27: "Horror",
          10402: "Musical", 9648: "Mystery", 10749: "Romance", 878: "Sci-Fi",
          53: "Thriller", 10752: "War", 37: "Western"}


def window_start(today):
    try:
        return today.replace(year=today.year-4)
    except ValueError:  # Leap day when crossing a non-leap century.
        return today.replace(year=today.year-4, day=28)


@st.cache_data(ttl=21600, max_entries=128, show_spinner=False)
def discover(language, region, today, _token):
    start = window_start(today)
    params = {"with_original_language": language, "region": region, "with_release_type": "2|3|4",
              "primary_release_date.gte": start.isoformat(), "primary_release_date.lte": today.isoformat(),
              "release_date.gte": start.isoformat(), "release_date.lte": today.isoformat(),
              "include_adult": "false", "include_video": "false", "language": "en-US"}
    movies = {}
    for order, pages in (("popularity.desc", 3), ("primary_release_date.desc", 2)):
        for page in range(1, pages + 1):
            response = requests.get("https://api.themoviedb.org/3/discover/movie",
                                    params=dict(params, sort_by=order, page=page),
                                    headers={"Authorization": "Bearer " + _token}, timeout=(4, 10))
            response.raise_for_status()
            data = response.json()
            for movie in data["results"]:
                released = movie.get("release_date") or ""
                if (start.isoformat() <= released <= today.isoformat() and movie.get("title")
                        and movie.get("original_language") == language and not movie.get("adult")):
                    movies[movie["id"]] = movie
            if page >= data["total_pages"]:
                break
    return list(movies.values())


@st.cache_data(ttl=21600, max_entries=256, show_spinner=False)
def search_movies(query, language, region, today, _token):
    year = re.fullmatch(r"(.+?)\s+\(?(\d{4})\)?", query)
    params = {"query": year[1] if year else query, "region": region, "include_adult": "false",
              "language": "en-US"}
    if year:
        params["primary_release_year"] = year[2]
    found = {}
    for page in range(1, 4):
        response = requests.get("https://api.themoviedb.org/3/search/movie",
                                params=dict(params, page=page),
                                headers={"Authorization": "Bearer " + _token}, timeout=(4, 10))
        response.raise_for_status()
        data = response.json()
        for movie in data["results"]:
            if (movie.get("original_language") == language and not movie.get("adult")
                    and movie.get("title") and window_start(today).isoformat()
                    <= (movie.get("release_date") or "") <= today.isoformat()):
                found[movie["id"]] = movie
        if page >= data["total_pages"]:
            break
    return found


def rate_recent(language, region, today, token):
    saved = st.session_state.setdefault("recent_movie_ratings", {})
    with st.form("recent_title_search"):
        title = st.text_input("Search for a recent movie", placeholder="Jailer (2023)", max_chars=150)
        if st.form_submit_button("Search movies"):
            st.session_state["recent_query"] = title.strip()
    query = st.session_state.get("recent_query")
    if query:
        try:
            found = search_movies(query, language, region, today, token)
        except requests.RequestException:
            st.warning("Movie search is unavailable. Try again in a moment.")
            found = None
        if found:
            def label(mid):
                film = found[mid]
                return f"{film['title']} ({film['release_date'][:4]})"
            mid = st.selectbox("Movie to rate", list(found), format_func=label)
            stars = st.radio("Your rating", [1, 2, 3, 4, 5], horizontal=True,
                             index=saved.get(mid, {}).get("stars", 4) - 1, key=f"recent_stars_{mid}")
            if st.button("Save movie rating"):
                saved[mid] = {"title": label(mid), "genres": found[mid].get("genre_ids", []), "stars": stars}
                st.success(f"Saved {stars}/5 for {label(mid)}.")
        elif found == {}:
            st.info("No recent title matched. Check the spelling, year, or original language.")
    if saved:
        with st.expander("Your recent movie ratings"):
            for mid, film in list(saved.items()):
                st.write(f"{film['title']} · {film['stars']}/5")
                if st.button("Remove rating", key=f"remove_recent_{mid}"):
                    del saved[mid]
                    st.rerun()
    return saved


def recommend(movies, ratings, catalog_genres, recent_ratings=None):
    recent_ratings = recent_ratings or {}
    tastes = Counter(g for m, stars in ratings.items() if stars >= 4 for g in catalog_genres[m])
    for film in recent_ratings.values():
        if film["stars"] >= 4:
            tastes.update(GENRES[g] for g in film["genres"] if g in GENRES)
    def match(movie):
        ids = set(movie.get("genre_ids", []))
        common = [GENRES[g] for g in ids if g in GENRES and tastes[GENRES[g]]]
        common.sort(key=lambda g: (-tastes[g], g))
        score = sum(tastes[g] for g in common) / sqrt(max(1, len(ids)))
        return score, common
    scored = [(movie, *match(movie)) for movie in movies if movie["id"] not in recent_ratings]
    return sorted(scored, key=lambda item: (item[1], item[0].get("popularity", 0),
                                            item[0]["release_date"], -item[0]["id"]), reverse=True)[:10]


def render(work, ratings, genres):
    st.subheader("Recent picks for you")
    today = date.today()
    st.caption(f"Theatrical and digital releases from {window_start(today):%d %b %Y} to {today:%d %b %Y}.")
    left, right = st.columns(2)
    language = left.selectbox("Original language", LANGUAGES)
    region = right.selectbox("Release region", REGIONS)
    st.image("https://upload.wikimedia.org/wikipedia/commons/8/89/Tmdb.new.logo.svg", width=55)
    st.caption("This product uses the TMDB API but is not endorsed or certified by TMDB.")
    token = os.environ.get("TMDB_READ_TOKEN", "").strip()
    path = work / "tmdb-token.txt"
    if not token and path.is_file():
        token = path.read_text(encoding="utf-8-sig").strip()
    if not token:
        st.info("To enable recent picks, save your free TMDB API Read Access Token in work/tmdb-token.txt, then refresh.")
        st.link_button("Open TMDB API settings", "https://www.themoviedb.org/settings/api")
        return
    recent_ratings = rate_recent(LANGUAGES[language], REGIONS[region], today, token)
    try:
        with st.spinner("Finding recent releases…"):
            movies = discover(LANGUAGES[language], REGIONS[region], today, token)
    except requests.RequestException as error:
        status = error.response.status_code if error.response is not None else None
        message = {401: "Check your API Read Access Token.", 403: "TMDB denied access for these credentials.",
                   429: "TMDB is rate-limiting requests. Try again later."}
        st.warning(message.get(status, "Could not reach TMDB. Check your connection and try again."))
        return
    if not movies:
        st.info("No matching releases found. Try another language or region.")
        return
    st.caption(f"Found {len(movies)} candidates. Four- and five-star ratings personalize your picks. Rated recent movies are hidden.")
    for movie, _, matches in recommend(movies, ratings, genres, recent_ratings):
        st.markdown("**" + movie["title"] + "**")
        reason = "Matches your taste in " + ", ".join(matches[:2]) if matches else "Popular or recent in this selection"
        st.caption(f"{movie['release_date']} · {reason}")
        if movie.get("overview"):
            st.write(movie["overview"])
        st.link_button("Movie details", f"https://www.themoviedb.org/movie/{movie['id']}")
