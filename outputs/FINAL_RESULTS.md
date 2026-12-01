# Double Feature — Final held-out test

Checked the frozen model SHA-256 and feature order before inference. Used the saved Phase 3 cohorts and full eligible favorite sets. Recall and binary NDCG are means over viewers. A hit means at least one eligible future favorite in the top ten.

| Viewers | Model | N | Recall@10 | NDCG@10 | Viewers with hits |
|---|---|---:|---:|---:|---:|
| Returning | Popularity | 807 | 5.4151% | 0.20581 | 504 |
| Returning | Genre | 807 | 1.8058% | 0.06847 | 264 |
| Returning | Collaborative | 807 | 6.2471% | 0.23310 | 524 |
| Returning | Equal blend | 807 | 5.8507% | 0.21703 | 518 |
| Returning | Frozen LightGBM | 807 | 6.2071% | 0.21325 | 528 |
| Five-rating | Popularity | 101 | 3.4590% | 0.10112 | 39 |
| Five-rating | Genre | 101 | 1.3253% | 0.04321 | 23 |
| Five-rating | Collaborative | 101 | 2.9440% | 0.07999 | 31 |
| Five-rating | Equal blend | 101 | 2.2513% | 0.07462 | 30 |
| Five-rating | Frozen LightGBM | 101 | 2.9825% | 0.09436 | 46 |

## Paired seed-size experiment

Every run uses the same reserved test viewers, the same held-out favorites, and all five seed movie exclusions. Only the visible profile prefix changes. The blend and the learned ranker use the collaborative 200-candidate pool; genre enters the blend only.

| Visible ratings | Viewers | Candidate Recall@200 | Frozen Recall@10 | Frozen NDCG@10 | Viewers with hits |
|---:|---:|---:|---:|---:|---:|
| 1 | 101 | 31.8170% | 3.1778% | 0.09626 | 44 |
| 3 | 101 | 32.2010% | 3.0933% | 0.09602 | 42 |
| 5 | 101 | 30.7224% | 2.9825% | 0.09436 | 46 |

```mermaid
xychart-beta
    title "Frozen ranker on the same new viewers"
    x-axis "Seed ratings" [1, 3, 5]
    y-axis "Mean NDCG@10" 0 --> 1
    line [0.09626, 0.09602, 0.09436]
```
