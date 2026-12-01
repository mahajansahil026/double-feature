"""Local Streamlit interface for Double Feature."""

import hashlib
import json
from collections import Counter
from pathlib import Path

import lightgbm as lgb
import pandas as pd
import streamlit as st

from final_evaluation import MODEL_HASH, rankings
from genre_recommender import load_genres
from movielens_step1 import load_movie_titles
from popularity_baseline import fit_popularity, read_rows


HERE = Path(__file__).resolve().parent
WORK = HERE.parent / "work"
st.set_page_config(page_title="Double Feature", page_icon="🎬", layout="wide")


@st.cache_resource
def load_demo():
    assets = HERE.parent / "assets"
    path = assets / "collaborative_no_genre.txt"
    if hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_HASH:
        raise ValueError("Model checksum differs from the final experiment.")
    model = lgb.Booster(model_file=str(path))
    from reproduce import prepare_data
    prepare_data()
    totals = json.loads((assets / "popularity.json").read_text())
    popularity = [movie for movie, _ in totals]
    votes = Counter(dict(totals))
    neighbors = dict(read_rows(assets / "neighbors.jsonl.gz"))
    movies = WORK / "ml-1m/movies.dat"
    return load_movie_titles(movies), (popularity, votes, neighbors, load_genres(movies), model)


titles, inputs = load_demo()
if st.query_params.get("study") == "1":
    from viewer_study import render
    render(titles, inputs)
    st.stop()
popularity, votes, neighbors, genres, model = inputs
ratings = st.session_state.setdefault("ratings", {})
with st.sidebar:
    st.header("Your ratings")
    movie = st.selectbox("Find a movie", popularity, format_func=titles.__getitem__)
    # The movie ID in the widget key restores the saved score when editing a title.
    stars = st.radio("Stars", [1, 2, 3, 4, 5], index=ratings.get(movie, 4) - 1,
                     horizontal=True, key=f"stars_{movie}")
    if st.button("Save rating", type="primary"):
        ratings[movie] = stars
    if ratings:
        st.caption(f"{len(ratings)} rated · Ratings stay in this browser session.")
        st.dataframe([{"Movie": titles[m], "Stars": s} for m, s in ratings.items()], hide_index=True)
        if movie in ratings and st.button("Remove selected rating"):
            del ratings[movie]
            st.rerun()

st.title("Double Feature")
view = st.sidebar.radio("Browse", ["MovieLens demo", "Recent picks"],
                        index=int(st.query_params.get("recent") == "1"))
if view == "Recent picks":
    from recent_movies import render
    render(WORK, ratings, genres)
    st.stop()
if not ratings:
    st.write("Search for a movie in the sidebar and save a rating. Try five films to compare your personal picks.")
    st.subheader("Popular movies")
    st.table(pd.DataFrame({"Movie": [titles[m] for m in popularity[:10]],
                          "Positive training ratings": [votes[m] for m in popularity[:10]]},
                         index=range(1, 11)))
elif len(ratings) == len(popularity):
    st.info("You have rated every movie in the catalog.")
else:
    profile = [(m, s, 0) for m, s in ratings.items()]
    lists, _ = rankings(profile, set(ratings), *inputs)
    personal, comparison = st.tabs(["Personalized top 10", "Compare models"])
    with personal:
        st.caption("The frozen LightGBM model ranks movies using collaborative similarity, training popularity, and your profile size.")
        liked = {m: dict(neighbors.get(m, ())) for m, s in ratings.items() if s >= 4}
        picks = []
        for candidate in lists["Frozen LightGBM"]:
            similar = [(scores[candidate], m) for m, scores in liked.items() if candidate in scores]
            signal = ("Shares an audience with " + titles[max(similar)[1]] if similar
                      else f"{votes[candidate]:,} positive training ratings")
            picks.append({"Movie": titles[candidate], "Genres": ", ".join(genres[candidate]), "Model signal": signal})
        st.table(pd.DataFrame(picks, index=range(1, len(picks) + 1)))
    with comparison:
        columns = {name: [titles[m] for m in lists[key]] for name, key in
                   [("Personalized", "Frozen LightGBM"), ("Popularity", "Popularity"), ("Collaborative", "Collaborative")]}
        st.table(pd.DataFrame(columns, index=range(1, len(columns["Personalized"]) + 1)))

with st.expander("Held-out test results"):
    report = (HERE / "FINAL_RESULTS.md").read_text(encoding="utf-8")
    st.markdown("\n".join(line for line in report.split("## Paired seed-size")[0].splitlines() if line.startswith("|")))
