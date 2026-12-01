"""Issue anonymous invitations, run blinded ballots, and summarize saved responses."""

import argparse
import hashlib
import json
import secrets
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "work/study/responses.sqlite3"
OPTIONS = ("List A", "List B", "No preference")


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS invitations (
        token TEXT PRIMARY KEY, personal_first INTEGER NOT NULL,
        choice TEXT, discovery TEXT, shown_lists TEXT)""")
    return db


def token_key(code):
    return hashlib.sha256(code.strip().encode()).hexdigest()


def issue(db):
    code = secrets.token_hex(6)
    with db:
        db.execute("INSERT INTO invitations(token,personal_first) VALUES(?,?)",
                   (token_key(code), secrets.randbelow(2)))
    return code


def save_lists(db, token, lists):
    with db:
        db.execute("UPDATE invitations SET shown_lists=? WHERE token=? AND shown_lists IS NULL AND choice IS NULL",
                   (json.dumps(lists), token))


def submit(db, token, choice, discovery, lists):
    if choice not in OPTIONS or discovery not in (*OPTIONS, "Neither list"):
        raise ValueError("Invalid ballot choice")
    with db:
        result = db.execute("""UPDATE invitations SET choice=?, discovery=?
                            WHERE token=? AND choice IS NULL AND shown_lists=?""",
                            (choice, discovery, token, json.dumps(lists)))
    return result.rowcount == 1


def decode(choice, first):
    if choice == "List A":
        return "Personalized" if first else "Popular"
    if choice == "List B":
        return "Popular" if first else "Personalized"
    return choice


def summarize(db):
    rows = db.execute("SELECT personal_first, choice, discovery FROM invitations WHERE choice IS NOT NULL").fetchall()
    total = db.execute("SELECT COUNT(*) FROM invitations").fetchone()[0]
    print(f"Invitations: {total}. Completed ballots: {len(rows)}.")
    for title, column in (("Would watch", 1), ("Discovery", 2)):
        counts = Counter(decode(r[column], r[0]) for r in rows)
        print(title, dict(counts))
        if column == 1 and rows:
            print(f"Personalized preference among all completed ballots: {counts['Personalized']/len(rows):.1%}")
    print("Completed ballots with personalized on A:", sum(r[0] for r in rows))


def render(titles, inputs, path=DB):
    import pandas as pd
    import streamlit as st
    from final_evaluation import rankings

    st.title("Movie preference study")
    st.write("Rate five movies you have seen, then compare two lists. Showing the lists saves them under your "
             "study code so you can resume. Submitting saves your answers. Your star ratings stay in this session.")
    code = st.text_input("Study code", type="password")
    if not code:
        return
    token = token_key(code)
    with closing(connect(path)) as db:
        row = db.execute("SELECT personal_first,choice,shown_lists FROM invitations WHERE token=?", (token,)).fetchone()
    if not row:
        st.warning("Check your study code.")
        return
    if row[1] is not None:
        st.success("Your response is recorded. Thank you.")
        return
    if row[2] is None:
        selection = st.multiselect("Choose five movies you have seen", sorted(inputs[0], key=titles.get),
                                   format_func=titles.__getitem__, max_selections=5, key="films_"+token)
        stars = [st.radio(titles[m], [1, 2, 3, 4, 5], index=None, horizontal=True, key=f"{token}_{m}")
                 for m in selection]
        ready = st.button("Show both lists", key="show_"+token)
        if ready:
            if len(selection) != 5 or None in stars:
                st.warning("Select five movies and give each a rating.")
                return
            recs, _ = rankings(list(zip(selection, stars, [0]*5)), set(selection), *inputs)
            lists = [recs["Frozen LightGBM"], recs["Popularity"]]
            with closing(connect(path)) as db:
                save_lists(db, token, lists if row[0] else lists[::-1])
            st.rerun()
        return
    lists = json.loads(row[2])
    st.table(pd.DataFrame({label: [titles[m] for m in ids] for label, ids in zip(OPTIONS[:2], lists)},
                          index=range(1, 11)))
    with st.form("vote_"+token):
        choice = st.radio("Which list has more movies you would choose to watch?", OPTIONS, index=None)
        discovery = st.radio("Which list helped you discover a movie you would like to watch?",
                             (*OPTIONS, "Neither list"), index=None)
        save = st.form_submit_button("Submit anonymous response")
    if save:
        if choice is None or discovery is None:
            st.warning("Answer both questions before submitting.")
            return
        with closing(connect(path)) as db:
            submit(db, token, choice, discovery, lists)
        st.rerun()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["issue", "summary"])
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--db", type=Path, default=DB)
    args = parser.parse_args()
    with closing(connect(args.db)) as db:
        if args.action == "issue":
            for _ in range(args.count):
                print(issue(db))
        else:
            summarize(db)
