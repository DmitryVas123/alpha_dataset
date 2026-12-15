# Route groups against the log's trail names

- ALPHA `0.5.0`, algorithm `0.3.0`
- 131 eligible hikes on 5 named trails
- Pair precision: of the pairs ALPHA groups together, the share on the same trail. Pair recall: of the pairs on the same trail, the share ALPHA groups together.
- A trail can be walked as different loops, so splitting a trail is not by itself an error; a mixed group is.

| min_share | Groups | Mixed groups | Pair precision | Pair recall |
|---|---|---|---|---|
| 0.7 | 20 | 0 | 100% | 15% |
| 0.8 | 30 | 0 | 100% | 8% |
| 0.9 | 49 | 0 | 100% | 4% |

## Per trail at min_share 0.7

| Trail | Hikes | Groups | Largest group |
|---|---|---|---|
| Trail A | 126 | 15 | 33% |
| Trail B | 2 | 2 | 50% |
| Trail C | 1 | 1 | 100% |
| Trail D | 1 | 1 | 100% |
| Trail E | 1 | 1 | 100% |

## Per trail at min_share 0.8

| Trail | Hikes | Groups | Largest group |
|---|---|---|---|
| Trail A | 126 | 25 | 17% |
| Trail B | 2 | 2 | 50% |
| Trail C | 1 | 1 | 100% |
| Trail D | 1 | 1 | 100% |
| Trail E | 1 | 1 | 100% |

## Per trail at min_share 0.9

| Trail | Hikes | Groups | Largest group |
|---|---|---|---|
| Trail A | 126 | 44 | 13% |
| Trail B | 2 | 2 | 50% |
| Trail C | 1 | 1 | 100% |
| Trail D | 1 | 1 | 100% |
| Trail E | 1 | 1 | 100% |

Data: HikeAlong (2026). HikeAlong hiking log [data set]. https://hikealongtours.com/data/. Licensed CC BY 4.0.
