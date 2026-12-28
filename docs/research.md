# Reproducing the MovieLens comparison

Use a fresh working copy. Keep the MovieLens data under the ignored `work/` directory and review the [dataset terms](https://grouplens.org/datasets/movielens/1m/) before use.

## Reference environment

The December 2026 Windows replay used Python 3.14, LightGBM 4.7.0, NumPy 2.5.5, SciPy 1.18.1 and pandas 3.1.2. Different native libraries can change serialized model bytes. The evaluation requires the original checksum. Keep the check enabled.

```sh
python -m pip install -r requirements-research.txt lightgbm==4.7.0 numpy==2.5.5 scipy==1.18.1 pandas==3.1.2
python -X utf8 outputs/reproduce.py all
git diff -- outputs/FINAL_RESULTS.md
```

For an offline data source, place the original GroupLens `ml-1m.zip` in `work/` before running. The runner checks the same archive digest for cached and downloaded data.

## What to verify

1. [Prepare the cohorts](../outputs/prepare_evaluation.py). The shared retrieval set has 428,100 early ratings from 2,837 viewers. The reserved groups stay out of this shared training set.
2. [Build candidates](../outputs/candidate_retrieval.py), [fit the rankers](../outputs/train_ranker.py) and [select features on validation data](../outputs/validation_review.py). The frozen ranker uses collaborative score, training popularity and profile size.
3. [Evaluate](../outputs/final_evaluation.py) the frozen ranker on 807 returning viewers and 101 viewers with five observed ratings. Compare all rows with the [committed report](../outputs/FINAL_RESULTS.md). An empty diff means the report matches.
4. The runner also evaluates [matrix retrieval](../outputs/matrix_retrieval.py) and [mixed ranking](../outputs/mixed_ranking.py). These additional experiments do not change the frozen comparison.

The paired seed-size experiment keeps the same 101 test viewers and the same five exclusions. Varying the visible rating count from one to three to five provides a within-viewer comparison. Comparing the two main cohorts alone cannot isolate the effect of history length.
