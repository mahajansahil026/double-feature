# Double Feature

Find a film, see why it fits your taste and check where to stream it in India. Rate a few films to personalize the next set of picks. The app keeps ratings in your browser and needs no viewer account.

[Open the app](https://double-feature-sahil.streamlit.app/) · [Explore the user guide](docs/guide.md) · [Compare five ranking methods](outputs/FINAL_RESULTS.md)

**Try it.** Search for **Jailer (2023)**, rate it, then open **My taste**. If Streamlit is asleep, choose the wake-up button. Here is the dashboard with a sample viewing history.

![Double Feature dashboard with eight ratings and favorites grouped by genre, language and release decade](docs/taste.jpg)

## How the live app makes a pick

The Streamlit app uses TMDB metadata. It scores films against your ratings using genres, languages, cast, directors and related films. A second pass reduces repetition. Open **Why this pick?** to see a reason for a recommendation. Availability comes from JustWatch via TMDB and can change.

```mermaid
flowchart LR
  A[Browser ratings] --> B[Preference weights]
  C[TMDB film metadata] --> D[Score candidates]
  B --> D
  D --> E[Diversify top picks]
  E --> F[Explain the match]
```

[Personalization code](outputs/personalization.py) · [Streaming filters](outputs/streaming.py) · [Storage and privacy](docs/guide.md#saved-ratings-and-browser-storage)

## Offline study • Which model ranks future favorites highest?

The separate **MovieLens 1M** experiment compares five methods on a chronological split. The live app uses its own content-based ranking. A future favorite is an eligible, previously unseen movie that the viewer later rated four or five stars.

**NDCG@10** rewards putting favorites near the top. Higher is better. A **hit** counts a viewer once if any favorite appears in the first ten.

| Ranking method | Returning viewers (807) | Five ratings (101) |
| --- | ---: | ---: |
| Popularity | 0.20581 | **0.10112** |
| Genre similarity | 0.06847 | 0.04321 |
| Collaborative filtering | **0.23310** | 0.07999 |
| Equal blend | 0.21703 | 0.07462 |
| LightGBM | 0.21325 | 0.09436 |

**The metric changes the decision.** Collaborative filtering won on NDCG@10 for returning viewers. LightGBM reached four more viewers with at least one hit (528 vs. 524). With five ratings, popularity led on NDCG@10, while LightGBM reached 46 viewers versus 39 for popularity. These are results for this split. The two groups contain different people.

[Full results and Recall@10](outputs/FINAL_RESULTS.md) · [Cohort construction](outputs/prepare_evaluation.py) · [Ranking code](outputs/train_ranker.py) · [Held-out evaluation](outputs/final_evaluation.py)

## Run locally

Use a fresh Python environment. The app and the offline study have separate dependencies.

**App** — Set `TMDB_READ_TOKEN` in the server environment or put your TMDB read token in the ignored file `work/tmdb-token.txt`. Keep credentials out of Git.

```sh
python -m pip install -r requirements.txt
python -m streamlit run outputs/app.py
```

**App tests** — Run from the repository root with the app dependencies and Node.js 24 or later. No TMDB token is required.

```sh
python -m unittest discover -s tests
node --test "tests/*.test.cjs"
```

**Research** — Use another fresh environment. The runner downloads [MovieLens 1M](https://grouplens.org/datasets/movielens/1m/), verifies the archive and stores intermediate data under `work/`. It regenerates reports in `outputs/`, including `FINAL_RESULTS.md`. Use a clean checkout to compare them.

```sh
python -m pip install -r requirements-research.txt
python -X utf8 outputs/reproduce.py all
git diff -- outputs/FINAL_RESULTS.md
```

Use `demo-data` instead of `all` to prepare the evaluation groups and collaborative demo only. The full evaluation checks the frozen model file and feature order before scoring. For a reference environment, see [research setup](docs/research.md).

Dataset credit • F. Maxwell Harper and Joseph A. Konstan, [The MovieLens Datasets](https://doi.org/10.1145/2827872), 2015.
