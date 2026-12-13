# 07 — Hot vs cool chips

For each junction temperature, every other design variable is re-optimised (SLSQP, wing counts and the discrete
branch fixed from analysis 03, SpaceX-aligned cost inputs). The chip failure rate at the 90 °C reference is then
lowered to mimic faster replacement, in-orbit servicing or more robust chips.

| Failure rate at 90 °C | Cost-optimal Tj, °C | Optimal $/kW-yr | $/kW-yr at Tj 95 °C | Penalty for running at 95 °C | Radiator m²/kW at optimum | kW/sat at optimum |
|---|---|---|---|---|---|---|
| Chip failures 5 %/yr (preset) | 60 | 9,516 | 10,124 | 6.4 % | 1.35 | 111 |
| 2 %/yr | 70 | 9,103 | 9,284 | 2.0 % | 1.18 | 111 |
| 0.5 %/yr (≈ serviced) | 80 | 8,867 | 8,890 | 0.3 % | 1.06 | 111 |

![hot vs cool](../figures/07_hot_vs_cool.png)

## Detail, preset failure rate

| Tj °C | $/kW-yr | Radiator m²/kW | Failures %/yr | Availability | kg/kW | HBM °C | Violations |
|---|---|---|---|---|---|---|---|
| 55 | 9,530 | 1.44 | 2.9 | 0.867 | 16.0 | 53 | — |
| 60 | 9,516 | 1.35 | 3.0 | 0.865 | 15.8 | 58 | — |
| 65 | 9,526 | 1.29 | 3.2 | 0.862 | 15.5 | 64 | — |
| 70 | 9,546 | 1.19 | 3.4 | 0.858 | 15.3 | 70 | — |
| 75 | 9,588 | 1.13 | 3.6 | 0.852 | 15.2 | 75 | — |
| 80 | 9,657 | 1.07 | 4.0 | 0.845 | 15.1 | 81 | — |
| 85 | 9,759 | 0.98 | 4.5 | 0.835 | 15.0 | 86 | — |
| 90 | 9,917 | 0.92 | 5.1 | 0.821 | 15.0 | 92 | — |
| 95 | 10,124 | 0.90 | 6.0 | 0.804 | 14.9 | 97 | — |
| 100 | 10,416 | 0.86 | 7.1 | 0.782 | 14.9 | 103 | — |
| 105 | — | 0.82 | 8.5 | 0.755 | 15.0 | 108 | HBM at 108 °C exceeds 105 °C limit |

## Reading it

* Hotter chips shrink the radiator (T⁴), but leakage power rises and wear-out accelerates (Arrhenius). Without
  repair, every failed chip is a stranded asset, so the cost optimum sits well below 95 °C.
* As the failure rate falls (or failed chips get replaced), the optimum moves hotter. The table shows how far it
  moves and how much running at 95 °C costs in each case.
