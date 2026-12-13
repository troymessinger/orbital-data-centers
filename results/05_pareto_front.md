# 05 — Pareto front: cost vs mass vs reliability (NSGA-II)

Three objectives minimised together: $ per delivered kW-yr, wet kg per kW, and compute failure rate. Branch fixed
to the best from analysis 03 (r1234ze twophase, al fins, ram); all 15 design variables free;
SpaceX-aligned cost and technology inputs. Population 100, 80 generations (8,100 evaluations,
22 s). 100 feasible non-dominated designs on the final front.

| Design | $/kW-yr | kg/kW | Failures %/yr | Tj °C | kW/sat |
|---|---|---|---|---|---|
| Cheapest | 9,518 | 15.8 | 3.1 | 62 | 112 |
| Lightest | 10,239 | 14.5 | 5.9 | 95 | 221 |
| Most reliable | 10,232 | 24.7 | 2.9 | 55 | 111 |
| SpaceX-aligned preset | 10,574 | 15.1 | 6.0 | 95 | 150 |

![pareto](../figures/05_pareto_front.png)

## Reading it

* Junction temperature is the main knob along the front: hot designs are light, cool designs are reliable, and
  the cheapest designs sit in between, nearer the cool end, because unrepaired chip failures are expensive.
* The SpaceX-aligned preset sits off the front: with the same inputs there are designs that are cheaper and no
  heavier, mostly by choosing a different power per satellite and wing layout.
* If failed chips are replaced (servicing, fast satellite turnover) or simply fail less, the cost optimum moves
  toward the hot, light end. Analysis 07: at 0.5 %/yr the cost-optimal Tj rises to about 80 °C and running at 95 °C
  costs only 0.3 % more.
