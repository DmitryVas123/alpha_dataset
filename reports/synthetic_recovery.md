# Recovery of known speeds on generated hikes

- ALPHA `0.5.0`, algorithm `0.3.0`
- 12 invented routes, each walked 2 times; seeds 0, 1, 2, 3, 4
- Each hike's moving time is ALPHA's DIN 33466 time at the true speeds, times log-normal noise (sd 0.05 of ln time); climbs at 3-15 % with flat between, no stops.
- Errors are |fitted / true - 1|, median and maximum over the seeds.

| Truth | Groups found / routes | One factor: median, max error | Truth in 95 % interval | Flat factor: median, max | Vertical factor: median, max |
|---|---|---|---|---|---|
| flat x1, vertical x1 | 12 / 12 | 0.6%, 1.4% | 100% | 1.2%, 2.7% | 6.1%, 11.9% |
| flat x0.8, vertical x0.8 | 12 / 12 | 0.6%, 1.4% | 100% | 1.3%, 2.7% | 6.4%, 11.9% |
| flat x1.3, vertical x1.3 | 12 / 12 | 0.6%, 1.4% | 100% | 1.3%, 2.8% | 6.2%, 11.9% |
| flat x1.2, vertical x0.8 | 12 / 12 | not one factor | - | 0.9%, 4.6% | 2.3%, 6.2% |
| flat x0.9, vertical x1.25 | 12 / 12 | not one factor | - | 1.9%, 6.4% | 8.0%, 24.9% |

Rejected hikes: none

Generated data only: this checks that the pipeline returns the speeds it was given, not that DIN describes real hikers.
