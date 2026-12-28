"""Prepare a fresh MovieLens workspace or reproduce the frozen experiment."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.request import urlretrieve
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "outputs" if (ROOT / "outputs/app.py").is_file() else ROOT
WORK = SOURCE.parent / "work"
DATA = WORK / "ml-1m"
EVAL = WORK / "evaluation"
MODELS = WORK / "models"
URL = "https://files.grouplens.org/datasets/movielens/ml-1m.zip"
DIGEST = "a6898adb50b9ca05aa231689da44c217cb524e7ebd39d264c56e2832f2c54e20"


def prepare_data():
    WORK.mkdir(exist_ok=True)
    archive = WORK / "ml-1m.zip"
    if not archive.exists():
        partial = archive.with_suffix(".part")
        urlretrieve(URL, partial)
        if hashlib.sha256(partial.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Downloaded archive failed SHA-256 verification.")
        partial.replace(archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError(f"Download the original MovieLens 1M archive again: {archive}")
    DATA.mkdir(exist_ok=True)
    with ZipFile(archive) as zipped:
        for name in ("ratings.dat", "users.dat", "movies.dat", "README"):
            with zipped.open("ml-1m/" + name) as src, (DATA / name).open("wb") as dest:
                shutil.copyfileobj(src, dest)


def run(script, *arguments):
    subprocess.run([sys.executable, "-B", SOURCE / (script + ".py"), *arguments], check=True)


def main(mode):
    prepare_data()
    data = ["--data-dir", DATA]
    evaluation = ["--evaluation-dir", EVAL]
    models = ["--model-dir", MODELS]
    if mode == "all":
        run("movielens_step1", *data)
        run("audit_movielens", *data)
    run("prepare_evaluation", *data, "--output-dir", EVAL)
    if mode == "all":
        run("popularity_baseline", *evaluation)
        run("genre_recommender", *evaluation, *data)
    run("collaborative_recommender", *evaluation, *data)
    if mode == "all":
        run("candidate_retrieval", *evaluation, *data)
        run("train_ranker", *evaluation, *data, *models)
        run("validation_review", *evaluation, *data, *models)
        run("final_evaluation", *evaluation, *data, "--model", MODELS / "collaborative_no_genre.txt")
        run("matrix_retrieval", *evaluation, *models)
        run("mixed_ranking", *evaluation, *models)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["demo-data", "all"])
    mode = parser.parse_args().mode
    main(mode)
