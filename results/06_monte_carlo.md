# 06 — Monte Carlo: the odds that orbit beats ground

Each design is held fixed while 13 uncertain inputs vary independently over wide ranges
(3,000 samples, same samples for both designs). The ground NPV includes the permitting and power-interconnect delay,
so "beats ground on NPV" captures the time-to-power argument as well as cost.

| Design | P10 | Median | P90 | P(cheaper per kW-yr) | P(space NPV > 0) | P(space NPV > ground NPV) |
|---|---|---|---|---|---|---|
| SpaceX-aligned (hot, Tj 95 °C) | 1.42× | 1.60× | 1.85× | 0.0 % | 45 % | 0 % |
| Cost optimum (cool) | 1.30× | 1.43× | 1.63× | 0.0 % | 58 % | 0 % |

![monte carlo](../figures/06_monte_carlo.png)

Inputs that move the answer most (rank correlation with space ÷ ground, cool design):
launch_usd_kg (+0.64), gnd_usd_kWh (-0.42), afr_compute (+0.35), compute_usd_per_kW (-0.33).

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

* On cost per kW-yr alone, orbit almost never beats ground in these ranges: the chips cost the same in both places,
  and orbit adds bus and launch while losing failed chips.
* Orbit's case therefore rests on time to power, but with today's technology the delays sampled here (24–84-month
  interconnect, plus the permitting-block risk) are not enough: orbit's NPV is positive about half the time, yet it
  never beats the ground NPV. Space has its own lead time too (licensing, build, slip: 4 years in the preset).
  Analysis 08 shows how much extra ground delay orbit needs, and how that shrinks by 2030–2035.
* Launch price is the biggest single uncertainty in this range (it is sampled from $50 to $600/kg), then ground
  electricity price, chip failure rate and chip cost.
