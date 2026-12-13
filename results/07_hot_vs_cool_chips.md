# 07 — Hot vs cool chips

For each junction temperature, every other design variable is re-optimised (SLSQP, wing counts and the discrete
branch fixed from analysis 03, SpaceX-aligned cost inputs). The chip failure rate at the 90 °C reference is then
lowered to mimic faster replacement, in-orbit servicing or more robust chips.

| Failure rate at 90 °C | Cost-optimal Tj, °C | Optimal $/kW-yr | $/kW-yr at Tj 95 °C | Penalty for running at 95 °C | Radiator m²/kW at optimum | kW/sat at optimum |
|---|---|---|---|---|---|---|
| Chip failures 5 %/yr (preset) | 60 | 9,618 | 10,236 | 6.4 % | 1.53 | 111 |
| 2 %/yr | 70 | 9,195 | 9,387 | 2.1 % | 1.39 | 111 |
| 0.5 %/yr (≈ serviced) | 85 | 8,957 | 8,990 | 0.4 % | 1.16 | 112 |

![hot vs cool](../figures/07_hot_vs_cool.png)

## Detail, preset failure rate

| Tj °C | $/kW-yr | Radiator m²/kW | Failures %/yr | Availability | kg/kW | HBM °C | Violations |
|---|---|---|---|---|---|---|---|
| 55 | 9,628 | 1.62 | 3.0 | 0.866 | 16.9 | 48 | — |
| 60 | 9,618 | 1.53 | 3.1 | 0.864 | 16.6 | 53 | — |
| 65 | 9,620 | 1.47 | 3.2 | 0.861 | 16.1 | 58 | — |
| 70 | 9,641 | 1.43 | 3.4 | 0.857 | 16.0 | 63 | — |
| 75 | 9,686 | 1.29 | 3.7 | 0.851 | 15.8 | 68 | — |
| 80 | 9,758 | 1.25 | 4.1 | 0.843 | 15.7 | 72 | — |
| 85 | 9,863 | 1.15 | 4.6 | 0.833 | 15.6 | 77 | — |
| 90 | 10,026 | 1.12 | 5.2 | 0.819 | 15.5 | 82 | — |
| 95 | 10,236 | 1.07 | 6.1 | 0.802 | 15.5 | 86 | — |
| 100 | 10,534 | 1.03 | 7.2 | 0.780 | 15.5 | 91 | — |
| 105 | 10,932 | 1.00 | 8.7 | 0.753 | 15.6 | 95 | — |

## Reading it

* Hotter chips shrink the radiator (T⁴), but leakage power rises and wear-out accelerates (Arrhenius). Without
  repair, every failed chip is a stranded asset, so the cost optimum sits well below 95 °C.
* As the failure rate falls (or failed chips get replaced), the optimum moves hotter. The table shows how far it
  moves and how much running at 95 °C costs in each case.
