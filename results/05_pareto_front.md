# 05 — Pareto front: cost vs mass vs reliability (NSGA-II)

Three objectives minimised together: $ per delivered kW-yr, wet kg per kW, and compute failure rate. Branch fixed
to the best from analysis 03 (ammonia twophase, al fins, ram); all 15 design variables free;
SpaceX-aligned cost and technology inputs. Population 100, 80 generations (8,100 evaluations,
21 s). 100 feasible non-dominated designs on the final front.

| Design | $/kW-yr | kg/kW | Failures %/yr | Tj °C | kW/sat |
|---|---|---|---|---|---|
| Cheapest | 9,608 | 15.9 | 3.2 | 64 | 144 |
| Lightest | 10,373 | 15.2 | 6.3 | 96 | 175 |
| Most reliable | 10,862 | 30.6 | 3.0 | 55 | 79 |
| SpaceX-aligned preset | 10,577 | 15.2 | 6.0 | 95 | 150 |

![pareto](../figures/05_pareto_front.png)

## Reading it

* Junction temperature is the main knob along the front: hot designs are light, cool designs are reliable, and
  the cheapest designs sit in between, nearer the cool end, because unrepaired chip failures are expensive.
* The SpaceX-aligned preset sits off the front: with the same inputs there are designs that are cheaper and no
  heavier, mostly by choosing a different power per satellite and wing layout.
* If failed chips are replaced (servicing, fast satellite turnover) or simply fail less, the cost optimum moves
  toward the hot, light end. See [analysis 07](07_hot_vs_cool_chips.md) for the temperature sweep.
