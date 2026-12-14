# 11 — Cooling lifecycle trade study

57 of 324 configurations passed at least one nominal trial across 31,554 evaluations. 57 also had an acceptable 5% standby case. Each row below is the best sampled design for that configuration. The metric discounts both satellite costs and useful reference IT output from commissioning. It includes reliability, eclipse duty, 85% utilization and 95% network efficiency. Do not compare it directly with the earlier undiscounted cost per delivered kW-year.

| Radiator | Phase | Chip circuit | Transport | kg | m² | Pump W | $/useful kW-year |
|---|---|---|---|---:|---:|---:|---:|
| water | single | direct | pumped | 1,903 | 173 | 1,046 | 15,487 |
| pgw | single | direct | pumped | 1,756 | 179 | 1,205 | 15,960 |
| water | single | direct | heat_pipe | 1,834 | 157 | 1,430 | 16,084 |
| water | single | direct | loop_heat_pipe | 1,824 | 166 | 823 | 16,171 |
| ammonia | single | water single | pumped | 1,912 | 169 | 881 | 16,318 |
| ammonia | twophase | water single | pumped | 1,984 | 201 | 425 | 16,358 |
| r1234ze | single | water single | pumped | 2,020 | 196 | 935 | 16,378 |
| r1234ze | twophase | water single | pumped | 1,940 | 179 | 443 | 16,382 |
| r1233 | twophase | water single | pumped | 1,940 | 178 | 448 | 16,382 |
| r1233 | single | water single | pumped | 2,027 | 197 | 972 | 16,384 |
| water | single | water single | pumped | 1,934 | 170 | 637 | 16,442 |
| hfe | single | water single | pumped | 1,995 | 180 | 998 | 16,461 |

## Leading design

111 kW, 60 °C junction, 5 K coolant span, 4 zones, 1 spare pump per train and 0 W heater reserve. Expected cooling capacity at year 5 is 92.5%.

### Standby and failure tests

| Scenario | Minimum cold end °C | Margin above operating floor K | Heater kWh | Capacity |
|---|---:|---:|---:|---:|
| Nominal | 27.7 | 22.9 | 0.00 | 100% |
| One isolated zone | 27.7 | 22.9 | 0.00 | 75% |
| 5% rejection | 7.2 | 2.3 | 0.00 | 100% |
| 8% rejection | -8.6 | -13.5 | 0.00 | 100% |

Negative margins indicate failure. After crossing the floor the simulated temperature is an extrapolation without ice physics. The operating floor includes a design margin.

### Additional freeze protection at 8% residual rejection

The two lowest-cost nominal configurations are resized for extra eclipse and recharge power. The heater runs only as needed. Shutdown assumes the bus remains powered. Costs on failed rows are diagnostic. This is a sensitivity test outside the main search.

| Fluid | Heater kW | Battery kWh | Heater use kWh | Minimum margin K | $/useful kW-year |
|---|---:|---:|---:|---:|---:|
| water | 0 | 1.60 | 0.00 | -13.5 | 15,487 |
| water | 3 | 3.49 | 2.34 | -1.6 | 15,527 |
| water | 6 | 5.39 | 2.97 | 2.0 | 15,538 |
| water | 8 | 6.66 | 2.97 | 2.0 | 15,545 |
| pgw | 0 | 1.62 | 0.00 | 27.0 | 15,960 |
| pgw | 3 | 3.52 | 0.00 | 27.0 | 16,001 |
| pgw | 6 | 5.41 | 0.00 | 27.0 | 16,012 |
| pgw | 8 | 6.68 | 0.00 | 27.0 | 16,020 |

| Phase end | Elapsed s | Nominal cold end °C | 5% cold end °C |
|---|---:|---:|---:|
| sun | 300 | 27.75 | 27.75 |
| eclipse | 1500 | 27.75 | 20.68 |
| shutdown | 5100 | 27.75 | 7.17 |
| startup | 5400 | 27.75 | 25.79 |
| recovery | 6000 | 27.75 | 27.75 |

### Reliability sensitivity

Only zoning and redundancy are reselected below. Other variables stay at the winning values.

| Assumptions | Zones | Spares | $/useful kW-year |
|---|---:|---:|---:|
| Nominal | 4 | 1 | 15,487 |
| Pump hazard 0.005/yr | 4 | 1 | 15,344 |
| Pump hazard 0.10/yr | 4 | 1 | 16,116 |
| Isolation succeeds 75% | 4 | 1 | 15,640 |

## Configurations without a passing trial

Most frequent rejection per configuration. A grid or pressure screen failure does not rule out redesigned channels.

- 141 — Boiling pressure loss exceeds 25% of saturation pressure
- 111 — Chip outlet outside property grid
- 15 — Condenser pressure drop exceeds 10% of saturation pressure

[Assumptions and limits](../docs/thermal-lifecycle.md) · [Nominal CSV](11_thermal_lifecycle.csv) · [Standby CSV](11_standby_stress.csv)
