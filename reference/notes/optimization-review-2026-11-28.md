# Orbital data center model — review & optimization search (2026-11-28)


## Correction (later on 2026-11-28)
The ground comparison had amortized the $12k/kW facility over the 5-year compute life. Facilities last ~15 years, so ground cost was overstated. With a 15-year facility life (now an input, default 15):

| Scenario | Ground $/kW-yr | Space ÷ ground | Orbit wins if ground power late by |
|---|---|---|---|
| 2026 | 6.6k (was 8.25k) | 1.82× (was 1.46×) | never |
| 2030, $16k/kW-yr | 6.6k | 1.61× (was 1.29×) | 10.1 yr (was 7.3) |
| 2030, $25k/kW-yr | 6.6k | 1.63× | 4.5 yr (was 3.3) |
| 2035 | 5.8k | 1.49× (was 1.23×) | 5.3 yr (was 3.5) |

The tables below are pre-correction; the design optima are unaffected (ground terms don't change the satellite design).

## Review
- 3,000 random designs: energy and mass balances close exactly; no NaNs; 0.5% of points do not fully converge; 13% diverge (wings too long to stiffen and control — flagged as infeasible).
- Fixed: duplicate launch-fit penalty; cold-plate fluid limits were not checked when it differs from the radiator fluid; optimizer exploited a near-zero heat-exchanger ΔT between separate loops (now ≥ 3 K); ammonia in the electronics bay is now a constraint unless allowed; added "maximize space NPV" objective and multi-start restarts.

## Optimum designs (all constraint-free; ground figures pre-correction)
| Scenario | Objective | IT kW/sat | Tj °C | Coolant | kg/kW | $/kW-yr | Space ÷ ground | Space NPV/kW | Orbit wins if ground delayed by |
|---|---|---|---|---|---|---|---|---|---|
| 2026: $500/kg, 25 launches/yr, $12k/kW-yr | cost/NPV | 207 | 66–67 | R-1234ze(E) two-phase, one loop | 16.8–17.1 | 12.1k | 1.46× | −$5.1k | never |
| 2026 | mass | 386 | 93 | same | 16.1 | 12.8k | 1.55× | −$6.3k | never |
| 2030: $200/kg, 100/yr, $16k/kW-yr | cost/NPV | 207 | 63–65 | same | 17.0 | 10.6k | 1.29× | +$6.2k | 7.1 yr |
| 2035: $100/kg, 300/yr, $16k/kW-yr, 6-yr life | cost/NPV | 158 | 60 | same | 18.6 | 8.5k | 1.21× | +$13.5k | 3.1 yr |

## Findings
1. One R-1234ze(E) two-phase loop through cold plates and radiator beats the two-loop (refrigerant + ammonia) layout once the HX costs ≥ 3 K.
2. Cost/NPV optimum: ~150–210 kW satellites, chips at 60–67 °C. Mass optimum: ~350–390 kW, chips at 93 °C. The optimum is flat: 100–450 kW is within 3% on cost.
3. Mass floor ≈ 16 kg/kW; compute boards (5 kg/kW) are the largest single item.
4. Binding limits: 9 m wing width (fairing), 400 V bus cap, minimum boom size, no heat pump, no HX.
5. Orbit has positive NPV only from the 2030 scenario on.

## Robotic servicing (estimate)
- Repairing failed boards alone barely helps: replacements cost about as much as the lost capacity was worth.
- Value comes from a 15-year power/thermal platform with robotic compute-module swaps every 5 years: about $8.0–8.9k/kW-yr vs $10.8k disposable, but still ~1.2–1.35× a fairly amortized ground facility ($6.6k).
