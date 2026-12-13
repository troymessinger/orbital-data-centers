# 04 — Shadow prices: what each improvement is worth

Reference points: SpaceX-aligned preset $10,571/kW-yr; cost optimum $9,516/kW-yr (smoothed objective,
continuous launch packing). A saving of $1 per kW-yr is worth **$1 million per year for every GW** of orbital compute.
Negative numbers are savings.

| Improvement | Δ$/kW-yr, SpaceX design fixed | Δ$/kW-yr, optimum fixed | Δ$/kW-yr, optimum re-optimised | Saving, $M/yr per GW (re-optimised) | How the re-optimised design responds |
|---|---|---|---|---|---|
| Cold plate: junction-to-coolant drop −1 K | -16 | -9 | -12 | 12.0 | Tj 63→62 °C, radiator 1.26→1.26 m²/kW |
| Cold plate: junction-to-coolant drop −5 K | -44 | -51 | -52 | 51.7 | Tj 63→63 °C, radiator 1.26→1.17 m²/kW |
| HBM temperature limit +5 °C | 0 | 0 | -0 | 0.1 | Tj 63→63 °C, radiator 1.26→1.26 m²/kW |
| Chip failure rate −1 point (/yr) | -301 | -138 | -139 | 138.7 | Tj 63→64 °C, radiator 1.26→1.25 m²/kW |
| Launch −$50/kg | -197 | -193 | -194 | 194.1 | Tj 63→63 °C, radiator 1.26→1.26 m²/kW |
| Solar cells −$0.10/W | -33 | -27 | -27 | 27.3 | Tj 63→63 °C, radiator 1.26→1.26 m²/kW |
| Solar blanket −0.1 kg/m² | -79 | -30 | -32 | 32.1 | Tj 63→63 °C, radiator 1.26→1.26 m²/kW |
| Radiator panel core −0.1 kg/m² | -5 | -7 | -8 | 7.5 | Tj 63→63 °C, radiator 1.26→1.26 m²/kW |
| Radiator emissivity +0.02 | -16 | -7 | -11 | 11.4 | Tj 63→62 °C, radiator 1.26→1.26 m²/kW |
| Compute hardware −$1,000/kW | -249 | -232 | -232 | 231.6 | Tj 63→63 °C, radiator 1.26→1.26 m²/kW |

![shadow prices](../figures/04_shadow_prices.png)

Active constraints at the re-optimised optimum (SLSQP Lagrange multipliers, normalised units):
bus_voltage (0.0132), launch_fit (0.00401).

## Reading this for a cold-plate business

* One kelvin off the junction-to-coolant drop is worth about **$12 per kW-yr** at the
  optimum once the satellite is re-optimised around it ($16 per kW-yr on SpaceX's hot design held
  fixed). Per GW that is about $12.0 million a year, every year of the fleet's life.
* On the hot design the gain comes from a hotter coolant and smaller radiator at the same junction temperature. On
  the cool optimum the optimizer splits it between a smaller radiator and cooler, longer-lived chips.
* In the same units: launch −$50/kg is worth $194 per kW-yr, so roughly
  16 K of cold-plate improvement matches a $50/kg launch-price cut.
  One point off the chip failure rate is worth $139 ($301 on the hot design),
  so anything that keeps chips alive matters more than raw thermal margin.
* The two connect: a better cold plate lets the same radiator run cooler chips, which fail less. On the hot design,
  where Tj is held at 95 °C, the cold plate's value is mostly radiator area; a cold plate that let SpaceX run the
  same radiator with chips 10–15 °C cooler would cut chip failures by roughly 25–30 % in this model (half of failures thermally activated, 0.7 eV).
