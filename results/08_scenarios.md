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

| Scenario | Design | Screening | $/kW-yr | Space ÷ ground | Space NPV $/kW | Ground NPV $/kW | Ground delay to break even | Tj °C | kW/sat |
|---|---|---|---|---|---|---|---|---|---|
| Today (SpaceX-aligned) | Hot preset design | Cold-plate heat flux 222 kW/m² is above 80% of estimated CHF 230 kW/m² | 10,577 | 1.59× | -2,213 | 7,176 | > 40 yr | 95 | 150 |
| Today (SpaceX-aligned) | Re-optimised design | Pass | 9,632 | 1.45× | 58 | 7,176 | 25.2 yr | 60 | 110 |
| 2030 | Hot preset design | Cold-plate heat flux 222 kW/m² is above 80% of estimated CHF 230 kW/m² | 9,827 | 1.48× | 8,502 | 16,903 | 6.8 yr | 95 | 150 |
| 2030 | Re-optimised design | Pass | 9,004 | 1.36× | 11,202 | 16,903 | 4.1 yr | 59 | 110 |
| 2035 | Hot preset design | Cold-plate heat flux 222 kW/m² is above 80% of estimated CHF 230 kW/m² | 7,974 | 1.38× | 14,904 | 21,816 | 3.9 yr | 95 | 150 |
| 2035 | Re-optimised design | Pass | 7,290 | 1.26× | 17,881 | 21,816 | 2.0 yr | 59 | 111 |

![scenarios](../figures/08_scenarios.png)
