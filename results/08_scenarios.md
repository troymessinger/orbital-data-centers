# 08 — When does orbit make sense?

Scenario inputs on top of the SpaceX-aligned preset:

| Scenario | Overrides |
|---|---|
| Today (SpaceX-aligned) | preset values |
| 2030 | launch_usd_kg=100, launch_cadence_yr=300, value_usd_kWyr=16000, afr_compute=0.04, learning_rate=0.83 |
| 2035 | launch_usd_kg=50, launch_cadence_yr=1000, value_usd_kWyr=16000, afr_compute=0.03, learning_rate=0.8, life_yr=6 |

The re-optimised design maximises space NPV per kW (SLSQP). Ground NPV includes permitting, build and power
interconnection time (preset: 48-month interconnect, 30 % chance of a 24-month block). "Ground delay to break even"
is the extra delay on the ground at which ground and orbit have equal NPV.

| Scenario | Design | $/kW-yr | Space ÷ ground | Space NPV $/kW | Ground NPV $/kW | Ground delay to break even | Tj °C | kW/sat |
|---|---|---|---|---|---|---|---|---|
| Today (SpaceX-aligned) | Hot preset design | 10,574 | 1.59× | -2,205 | 7,176 | > 40 yr | 95 | 150 |
| Today (SpaceX-aligned) | Re-optimised design | 9,527 | 1.44× | 346 | 7,176 | 21.6 yr | 62 | 111 |
| 2030 | Hot preset design | 9,823 | 1.48× | 8,511 | 16,903 | 6.8 yr | 95 | 150 |
| 2030 | Re-optimised design | 8,920 | 1.34× | 11,459 | 16,903 | 3.9 yr | 63 | 111 |
| 2035 | Hot preset design | 7,971 | 1.38× | 14,913 | 21,816 | 3.9 yr | 95 | 150 |
| 2035 | Re-optimised design | 7,230 | 1.25× | 18,124 | 21,816 | 1.9 yr | 59 | 111 |

![scenarios](../figures/08_scenarios.png)
