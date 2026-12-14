# Thermal lifecycle model

[Study 11](../results/11_thermal_lifecycle.md) ranks cooling configurations for a free-flying compute satellite. Use it to choose validation experiments. A passing design satisfies the implemented screens only.

## Reproduction

From the repository root with Python 3.12, Node and the project requirements installed, run

```sh
python -m unittest discover -s tests
python -m analyses.a11_thermal_lifecycle
python -m analyses.thermal_summary
```

The Python study uses the saved study 03 design for inherited geometry and economics. It leaves the browser, original optimization API defaults and historical studies on their reference equations. Run the new study separately after regenerating 03. Use `evaluate(inputs, thermal_v2=True)` with onboard power and zero heat-pump lift. An explicit chip fluid selects a separate circuit even when the same fluid is used outside. Set `cp_fluid='same'` for a shared circuit. Use `analyses.a11_thermal_lifecycle.check` for capillary, freeze and restart checks before calling `odc.thermal.lifecycle`. The core evaluator retains its legacy objective for compatibility. The study minimizes the lifecycle metric.

## Design space and constraints

- Eleven external fluid/phase choices and nine internal choices span the six repository fluid families. Ammonia stays out of the electronics bay. The glycol mixture is single phase. Nine direct circuits plus 99 isolated pairs times three transport layouts give 324 configurations.
- Each starts with 55, 60, 70, 80 and 95 °C junction limits, 95, 111 and 130 kW reference IT power, 1, 4 and 8 zones, and zero or one spare pump per train. Failed branches receive a shorter-span retry. Passing candidates receive local refinement of liquid spans and heater reserves of 0, 1.5 and 6 kW. Both standby cases use this same set of trials, refined around the nominal winner. This is a discrete search. Geometry, launch economics, thermal interfaces and orbit inherited from study 03 may favor particular fluids. No global optimum or universal fluid rejection is implied.
- A counterflow heat exchanger requires positive approach at both ends. Hot-end difference is at least the minimum plus any excess of inner temperature drop over outer temperature rise. Cold-end difference equals the hot-end difference plus outer rise minus inner drop. Conductance UA equals heat divided by the logarithmic mean of these end differences. At 10 K inner drop, isothermal evaporation and 3 K minimum, the differences are 13 and 3 K. The study prices this required conductance at $5 per W/K and assumes 1,500 W/K per kg. Real exchangers need geometry, fouling and pressure-loss data.

## Properties and hydraulics

[CoolProp](https://coolprop.org/fluid_properties/) 8.1.0 generates the committed property grid. To rebuild, install that version and run `python analyses/build_thermal_data.py`. The Linux workflow checks regeneration. Liquid density, heat capacity, viscosity and conductivity interpolate from 5 to 95 °C at 5 K intervals between saturation and 1 MPa overpressure. The glycol base is 0.2 MPa. The single-phase outer circuit uses mean temperature and a pressure 0.2 MPa above hot-end saturation, the plate uses local liquid temperature plus the same pressure allowance. Two-phase properties follow the saturation curve. Transient capacitance is fixed at the design condition. Table limits are screening boundaries.

- The hfe key represents [Novec 649](https://multimedia.3m.com/mws/media/569865O/3m-novec-engineered-fluid-649.pdf), with assumed critical scaling exponent 1.26 from 10.8 mN/m at 25 °C. Its cost, compatibility and limits inherit the generic dielectric assumptions. R1233 uses the [Nagasaki surface tension fit](https://nagasakiuniv-mech.org/wp/wp-content/uploads/2019/06/R1233zdE.pdf). PGW uses 50% propylene glycol by mass.
- The [Lockhart–Martinelli / Chisholm method](https://archive.mu.ac.in/4.66%20heat_exchanger_databook%20Mechanical.pdf#page=39) integrates liquid and vapor friction at 12 quality midpoints with constant heat per unit length. A homogeneous acceleration term is added for boiling plates, with wetted perimeter inferred from hydraulic diameter and package length. A fixed manifold allowance remains. Condenser acceleration recovery is ignored.
- The [Shah 1979 expression](https://www.mmshah.org/publications/condensation%20corr%2009.pdf#page=2) uses a harmonic mean film coefficient over quality. The liquid-only reference correlation can be extrapolated at low Reynolds number. Check the CSV Re column. Condenser pressure losses above 10% of saturation pressure and boiling plate losses above 25% reject the candidate. These are study assumptions. The core still uses the derated pool-boiling CHF screen. Neither these correlations nor their multipliers have been qualified for the selected microgravity channels. See [study 10](../results/10_thermal_audit.md).

## Hardware, operation and risk

Heat pipes and loop heat pipes are separate ammonia spreader options coupled to a pumped header. They retain the chip-side pump. See [NASA thermal architecture overview](https://www.nasa.gov/smallsat-institute/sst-soa/thermal-control/). The model checks capillary pressure against Darcy wick and vapor friction at rated module power under perfect wetting. Geometry is in `capillary_margin`. It omits sonic, entrainment, wick boiling, dryout and distribution limits. Hardware figures below are assumed trade parameters.

| Option | Rated W/module | Added K | kg/module | $/module | Pumped tube coverage |
|---|---:|---:|---:|---:|---:|
| Pumped | — | 0 | — | — | 100% |
| Heat pipe | 500 | 3 | 0.12 | 600 | 60% |
| Loop heat pipe | 2,500 | 5 | 0.65 | 3,500 | 40% |

Each extra zone costs $3,500 and 1.2 kg. The hydraulic system adds one full pump assembly per additional train and spare. Mass and heat load feed back through pressure sizing, deployables, battery, solar, propulsion and launch packing. Incremental hardware uses a 500 kg/m³ stowage assumption.

The one-node model follows 300 s of sun, the longest design eclipse, a one-hour compute shutdown, a 300 s ramp and 600 s recovery. Housekeeping power stays on, with sunlight available again after eclipse. Eclipse absorption is assumed to be 70% of nominal. A 90 s rejection controller can turn down to 2% or 5% of available net rejection. This requires a functioning heat-rejection control system. The heater aims 2 K above the operating floor and reserves power in eclipse battery and recharge sizing. It does not model dead-bus survival, local stagnant legs, restart nucleation, ice formation or a physically demonstrated louver. Partial loss curtails output in proportion to remaining zones. Shutdown is a survival check, not a scheduled recurring outage.

The lifecycle calculation integrates discounted output and operations monthly over the compute life. Hardware and launch are paid at commissioning, with no servicing, replacement or salvage. Compute and bus survival multiply cooling capacity. Each train requires one surviving pump with independent constant hazard 0.04/year per pump and perfect switching. A common hazard of 0.002/year is added. Leak hazard is 0.004/year per zone plus the penetration hazard inferred from the design PNP. Successful isolation (98%) loses one equal share, unsuccessful isolation loses the spacecraft. Passive module degradation adds 0.005/year locally. These are illustrative independent hazards. The expected fraction is an analytic mean, not a prediction of fleet tail risk. Reassess with flight or supplier reliability data before selecting hardware.
