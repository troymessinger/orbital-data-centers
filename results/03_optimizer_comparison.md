# 03 — Optimizer comparison

Problem: minimise $ per delivered kW-yr, starting from the SpaceX-aligned preset (start: $10,577,
1.59× ground). All 15 design variables are free (power per satellite, junction temperature,
altitude, wing counts and widths, tube pitch and diameter, fin thickness, boom diameter, bus voltage, loop ΔT,
HX ΔT, heat-pump lift) plus 252 discrete branches (radiator fluid × loop type × fin material × orientation ×
cold-plate fluid; ammonia in the electronics bay excluded). One model evaluation takes about 0.8 ms in Python.

| Method | $/kW-yr | Space ÷ ground | Evaluations | Seconds | kW/sat | Tj °C | kg/kW | Sats per launch (continuous → whole) | Branch | Violations |
|---|---|---|---|---|---|---|---|---|---|---|
| Coordinate descent (browser) | 9,603 | 1.45× | 38,806 | 38 | 111 | 60 | 16.6 | 51.02 → 51 | ammonia/twophase, al fins, ram, inner water/single | 0 |
| SLSQP per branch | 9,643 | 1.45× | 120,876 | 122 | 159 | 61 | 15.1 | 39.02 → 39 | r1233/twophase, cfrp fins, ram, inner water/single | 0 |
| CMA-ES (3 branches) | 9,632 | 1.45× | 18,000 | 20 | 112 | 63 | 16.5 | 51.00 → 51 | water/single, al fins, ram, direct | 0 |

Best: **Coordinate descent (browser)**.

![convergence](../figures/03_optimizer_convergence.png)

## Notes on the methods

* **Coordinate descent** (the browser optimizer) screens every branch with one coarse sweep, refines the best four,
  then restarts from random points. Robust and simple; it moves one variable at a time, so it zig-zags along coupled
  valleys (power per satellite × wing size × junction temperature) and can stop short.
* **SLSQP per branch** handles constraints exactly instead of as penalties and uses central finite-difference
  gradients on a smoothed objective (continuous launch packing). Integer wing counts are relaxed, then rounded and
  re-polished. It returns Lagrange multipliers for the active constraints.
* **CMA-ES** learns the correlation between variables, so it walks diagonal valleys well. It needs no gradients and
  tolerates the model's small discontinuities, but it uses many more evaluations.
* **Why the simplest method can win by a fraction of a percent.** Launches are whole numbers of whole satellites.
  A design whose mass allows 54.02 satellites per Starship flies 54; one at 53.98 flies 53. The grid search, which
  sees the true stepped objective, tends to park the design just above an integer threshold (compare the
  "sats per launch" column). The gradient method optimises the smoothed objective, which cannot see that step.
  That accounts for most of the 0.2–0.6 % spread between methods, which is far inside the model's fidelity.
  Treat the three answers as the same optimum.
* The optimum is flat in several directions (satellite power from roughly 110 to 230 kW costs within a few
  percent), so different methods can return different-looking designs at almost the same cost.
