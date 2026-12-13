# Thermal audit and coupled fleet study

CoolProp 8.1.0. The hot preset applies 222.0 kW/m² over wetted area.
The comparison holds temperature and geometry fixed and applies the same 0.5 screen and 0.8 operating factor to both estimates.

| °C | Model bar | EOS bar | Model limit kW/m² | EOS limit kW/m² |
|---:|---:|---:|---:|---:|
| 50.00 | 9.57 | 9.97 | 140.1 | 153.3 |
| 60.00 | 12.26 | 12.77 | 155.8 | 151.5 |
| 70.00 | 15.50 | 16.11 | 172.1 | 144.5 |
| 77.31 | 18.23 | 18.94 | 184.3 | 135.4 |

At the hot point the [independent equation of state](https://coolprop.org/fluid_properties/fluids/R1234ze%28E%29.html) gives latent heat 114.1 kJ/kg and surface tension 2.57 mN/m. The model uses 150 and 6 respectively. Both screens reject this point. This isolates property error at the original operating temperature. It does not refit the heat transfer coefficient or solve for a new coolant temperature.

## Same-fluid terrestrial check

A [copper microchannel study](https://www.sciencedirect.com/science/article/pii/S0017931021009455) reports maximum R-1234ze(E) footprint CHF of 644.0 and 528.4 W/cm² in geometries F and D. The study reports wall CHF separately. A footprint flux and an enhanced wetted-area flux cannot be compared directly.
The modeled chip applies 88.8 W/cm² on its footprint and 22.2 W/cm² on its enhanced surface. Different channel geometry, saturation temperature, subcooling, mass flux and gravity preclude using either laboratory maximum as an allowable load.

## ISS comparison

The [ISS FBCE saturated-inlet study, Table 1](https://engineering.purdue.edu/mudawar/files/articles-all/2024/2024-14.pdf#page=8) reports n-perfluorohexane heated-wall CHF. Conversion from W/cm² to kW/m² multiplies by ten.
The table below sweeps inlet pressure at 21 equally spaced values. CoolProp lacks surface tension for this fluid, so the sensitivity uses 5–10 mN/m as an assumed bracket around the [NASA FC-72 proxy](https://ntrs.nasa.gov/api/citations/20150004092/downloads/20150004092.pdf#page=16). The bracket is illustrative, with no statistical coverage implied.

| Heating | Tests | Inlet kPa | ISS CHF kW/m² | Raw pool estimate | After 0.5 factor |
|---|---:|---:|---:|---:|---:|
| Single | 30 | 120.4–173.9 | 79–286 | 127.1–171.7 | 63.6–85.9 |
| Double | 45 | 124.5–200.4 | 61–278 | 128.6–180.0 | 64.3–90.0 |

The fixed-gravity expression ignores mass velocity, inlet quality and heated sides. It cannot reproduce the observed spread. These are unpaired ranges, so they cannot establish bias, conservatism or a safety factor. The ISS fluid, pressure, area convention and channel differ from the preset. No ISS threshold is transferred to the spacecraft.

For pointwise validation, obtain matched R-1234ze(E) microgravity runs with pressure, mass flux, inlet quality, channel dimensions, heated perimeter and local wall temperatures. Reserve independent runs for prediction errors and count overpredicted CHF cases. Check the boiling coefficient separately against pre-CHF wall superheat.

## Coupled ring study

Generic baseline, 64 spacecraft per ring, 1 GB gradient, 1 s compute, 85% utilization, 10% packing reserves. The assumed additional 25 pJ/bit applies continuously to both directions. Each fixed beta represents a separate design case. Cost includes reserve packing. No annual orbit weighting or fleet replacement is applied.

| Beta ° | Gbps each way | Terminals | Switch W | Heat kW | Radiator m² | Solar m² | Duty | Useful $/kW-year |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 100 | 4 | 5.0 | 107.48 | 100.6 | 328.4 | 63.8% | 27,220 |
| 0 | 1000 | 4 | 50.0 | 107.65 | 100.8 | 329.2 | 63.8% | 24,272 |
| 0 | 4000 | 10 | 200.0 | 108.67 | 101.7 | 334.2 | 63.8% | 26,877 |
| 75 | 100 | 4 | 5.0 | 107.48 | 100.6 | 326.1 | 100.0% | 17,198 |
| 75 | 1000 | 4 | 50.0 | 107.64 | 100.8 | 326.6 | 100.0% | 15,334 |
| 75 | 4000 | 10 | 200.0 | 108.67 | 101.7 | 329.7 | 100.0% | 16,871 |
