# 06 — Monte Carlo: the odds that orbit beats ground

Each design is held fixed while 13 uncertain inputs vary independently over wide ranges
(3,000 samples, same samples for both designs). The ground NPV includes the permitting and power-interconnect delay,
so "beats ground on NPV" captures the time-to-power argument as well as cost.

| Design | P10 | Median | P90 | P(feasible) | P(cheaper given feasible) | P(feasible and cheaper) | P(space NPV > 0) | P(space NPV > ground NPV) |
|---|---|---|---|---|---|---|---|---|
| SpaceX-aligned (hot, Tj 95 °C) | — | — | — | 0.0 % | — | 0.0 % | 0 % | 0 % |
| Cost optimum (cool) | 1.31× | 1.45× | 1.65× | 100.0 % | 0.0 % | 0.0 % | 57 % | 0 % |

![monte carlo](../figures/06_monte_carlo.png)

Inputs that move the answer most (rank correlation with space ÷ ground, cool design):
launch_usd_kg (+0.65), gnd_usd_kWh (-0.41), compute_usd_per_kW (-0.33), afr_compute (+0.33).

## Input ranges

| Input | Low | High | Sampling |
|---|---|---|---|
| afr_compute | 0.02 | 0.1 | log-uniform |
| Ea_eV | 0.5 | 0.9 | uniform |
| launch_usd_kg | 50 | 600 | log-uniform |
| cell_usd_W | 0.25 | 2 | log-uniform |
| compute_usd_per_kW | 18000 | 35000 | uniform |
| blanket_kg_m2 | 0.4 | 1 | uniform |
| core_kg_m2 | 0.4 | 1.2 | uniform |
| learning_rate | 0.8 | 0.92 | uniform |
| ops_usd_sat_yr | 2000 | 30000 | log-uniform |
| gnd_usd_kWh | 0.04 | 0.12 | uniform |
| gnd_facility_usd_kW | 8000 | 16000 | uniform |
| gnd_interconnect_months | 24 | 84 | uniform |
| value_usd_kWyr | 9000 | 18000 | uniform |

## Reading it

* Percentiles and rank correlations are conditional on engineering feasibility.
* All unconditional success probabilities count infeasible samples as failures.
* A dash indicates no feasible sample or undefined conditional statistic. Re-optimize the designs before drawing conclusions.
