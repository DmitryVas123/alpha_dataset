# Steep Alpine Synthetic Stress-Test --- Built-in vs Munter & Campbell (2019)

Synthetic stress-test evaluating how ALPHA's four built-in methods (`din33466`, `naismith_langmuir`, `tobler`, `swiss`) and three experimental candidates (`munter`, `campbell_2019_10`, `campbell_2019_50`) diverge on steep alpine terrain (up to 40% / ~22 deg slopes), asymmetric loops, and pure climbs/descents.

- **ALPHA version:** `0.6.0` (algorithm `0.3.0`)
- **Generated (UTC):** 2026-12-17T10:27:32Z
- **Synthetic suite:** 18 routes (2%--40% slopes), noise_sd=`0.05`, seed=`42`

## 1. Canonical alpine archetypes (predicted moving time in minutes, and ratio vs DIN)

| Archetype | Profile | `din33466` | `naismith_langmuir` | `tobler` | `swiss` | `munter` | `campbell_2019_10` | `campbell_2019_50` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Flat valley | 10 km, 0% slope | 150 min | 120 (0.80x) | 119 (0.79x) | 150 (1.00x) | 150 (1.00x) | 126 (0.84x) | 65 (0.44x) |
| Rolling trail (HikeAlong-like) | 10 km, +/-250 m (5% / 2.9 deg) | 190 min | 145 (0.76x) | 121 (0.64x) | 206 (1.09x) | 188 (0.99x) | 130 (0.69x) | 69 (0.36x) |
| Moderate mountain loop | 12 km, +/-800 m (13.3% / 7.6 deg) | 346 min | 197 (0.57x) | 194 (0.56x) | 360 (1.04x) | 350 (1.01x) | 182 (0.53x) | 106 (0.31x) |
| Steep alpine summit | 10 km, +/-1200 m (24% / 13.5 deg) | 459 min | 280 (0.61x) | 235 (0.51x) | 420 (0.92x) | 425 (0.93x) | 195 (0.42x) | 125 (0.27x) |
| Very steep alpine ridge | 6 km, +/-1200 m (40% / 21.8 deg) | 429 min | 232 (0.54x) | 247 (0.58x) | 360 (0.84x) | 375 (0.87x) | 155 (0.36x) | 104 (0.24x) |
| Pure steep climb | 4 km, +1000 m (+25% / +14.0 deg) | 230 min | 148 (0.64x) | 114 (0.50x) | 210 (0.91x) | 210 (0.91x) | 89 (0.39x) | 59 (0.26x) |
| Pure steep descent | 4 km, -1000 m (-25% / -14.0 deg) | 150 min | 81 (0.54x) | 81 (0.54x) | 135 (0.90x) | 140 (0.93x) | 71 (0.47x) | 43 (0.29x) |

## 2. Cross-model LOO shape matrix (18 alpine routes, 2%--40% slopes)

Each column generates true moving times from one pace law (plus 5% log-normal hike noise) and evaluates all 7 methods via route-grouped leave-one-out validation after fitting a single speed multiplier. Off-diagonal cells isolate pure **slope-curve disagreement** (bias is absorbed by the multiplier).

| Candidate method | True hiker = `din33466` (LOO MedAE / MaxAE) | True hiker = `tobler` (LOO MedAE / MaxAE) | True hiker = `campbell_2019_10` (LOO MedAE / MaxAE) |
|---|---:|---:|---:|
| `din33466` | 4.3% / 10.4% | 9.0% / 31.8% | 17.3% / 43.0% |
| `naismith_langmuir` | 9.1% / 39.9% | 10.9% / 23.9% | 16.9% / 52.4% |
| `tobler` | 8.8% / 38.8% | 3.3% / 9.6% | 11.9% / 38.1% |
| `swiss` | 8.2% / 23.3% | 6.3% / 28.9% | 9.5% / 40.5% |
| `munter` | 4.0% / 19.8% | 7.8% / 28.3% | 12.4% / 40.0% |
| `campbell_2019_10` | 18.0% / 73.3% | 10.9% / 29.7% | 2.8% / 8.4% |
| `campbell_2019_50` | 12.7% / 46.6% | 6.2% / 21.1% | 6.0% / 20.2% |

## 3. Running on local held-out `owner_heldout` tracks

Once local `.gpx`/`.fit` files are placed in `data/raw/owner_heldout/` (git-ignored), run (writing to git-ignored `reports/local/`):

```bash
alpha-dataset experiment-methods owner_heldout --elevation both --group-routes --report-out reports/local/owner_heldout_experiment.md
```
