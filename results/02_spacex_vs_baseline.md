# 02 — SpaceX AI1-aligned preset vs the generic baseline

## How well the preset reproduces SpaceX's published AI1 numbers

| Quantity | SpaceX (published) | Model, SpaceX-aligned preset |
|---|---|---|
| Compute power | 150 kW peak / 120 kW average | 150 kW |
| Solar array specific power | ~250 W/m² | 248 W/m² |
| Radiator flux | ~1,400 W/m² (110 m²) | 1,248 W/m² |
| Radiator area | 110 m² (later reports 160–230 m²) | 130 m² |
| Deployed span | 70 m | 70 m |
| Power per mass | 70 kW/t | 66 kW/t |

The preset uses SpaceX's published values where they exist (150 kW, 600 km, ~250 W/m² silicon cells, a hot
pumped-liquid radiator, GB300-class chips, Starship). Where SpaceX has said nothing (coolant, junction temperature,
HBM limit, margins, costs) it uses our best reading of their choices: Tj 95 °C, HBM limit 105 °C, a single
two-phase R-1234ze(E) loop, 5 % system margin, $0.50/W in-house cells, $200/kg internal launch cost, no
space-qualification premium on the chips, Starlink-style operations. The model matches the power, array output and
span closely, comes out about 6 % short of the 70 kW/t claim (on a peak-power basis), and needs about 18 % more
radiator than SpaceX's original 110 m². At Tj 95 °C the model's net radiator flux is about 1,250 W/m², not 1,400;
reaching 1,400 W/m² needs about Tj 105 °C, which puts HBM at about 108 °C, past even a 105 °C limit. SpaceX's later reported growth to
160–230 m² for a larger satellite is consistent with a flux closer to the model's figure.

## Side by side

| Metric | Generic baseline (defaults) | SpaceX AI1-aligned preset | Cost-optimised (from SpaceX preset) |
|---|---|---|---|
| $ per delivered kW-yr | 13,634 | 10,574 | 9,503 |
| Space ÷ ground | 2.06 | 1.59 | 1.43 |
| IT power per satellite, kW | 100 | 150 | 111 |
| Junction temperature, °C | 90 | 95 | 63 |
| Wet mass, kg | 2,155 | 2,272 | 1,736 |
| kg per kW | 21.6 | 15.1 | 15.7 |
| kW per tonne | 46 | 66 | 64 |
| Solar array, m² | 329 | 664 | 470 |
| Array W/m² (end of life) | 330 | 248 | 242 |
| Radiator, m² | 100 | 130 | 139 |
| Radiator net W/m² | 1,068 | 1,248 | 807 |
| Radiator m² per kW | 1.00 | 0.87 | 1.25 |
| Span, m | 44 | 70 | 35 |
| HBM temperature, °C | 91 | 97 | 61 |
| Compute failure rate, %/yr | 5.1 | 6.0 | 3.1 |
| Average availability over life | 0.822 | 0.804 | 0.864 |
| Space NPV, $/kW | -7,318 | -2,205 | 411 |
| Ground NPV, $/kW | 7,176 | 7,176 | 7,176 |

Ground ($/kW-yr) is the same in every column because the ground assumptions are the same: $6,633.

![cost breakdown](../figures/02_cost_breakdown.png)

## What the comparison says

* With SpaceX-style launch and cell costs, orbit falls from about 2.1× ground (generic baseline) to about 1.6×.
* The hot design (Tj 95 °C) keeps the radiator small, but chips fail at about
  6.0 %/yr. With no repair, average availability over life is
  80 %.
* Re-optimising from the SpaceX preset runs the chips cooler (about 63 °C), spends more on radiator
  (1.25 vs 0.87 m²/kW) and
  lands at about 1.43× ground. With no in-orbit repair, the model prefers keeping chips alive over saving radiator area.
