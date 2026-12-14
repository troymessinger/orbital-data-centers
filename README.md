# Orbital AI Data Center — conceptual design & optimization model (Python)

**[Thermal lifecycle study](results/11_thermal_lifecycle.md)** · [Equations, assumptions and reproduction](docs/thermal-lifecycle.md)

Study 11 adds a Python-only design search with counterflow exchanger sizing, variable fluid properties, failure-aware lifecycle cost and a shutdown test. The browser and studies 01–10 retain their historical equations.

A first-principles, multidisciplinary model of an AI data center built from many identical free-flying satellites,
ported from the interactive browser model (`reference/index.html`) and extended with better optimizers and
uncertainty analysis.

**[Try the interactive model in your browser](https://troymessinger.github.io/orbital-data-centers/reference/)**

For one satellite the model sizes the solar array, radiator, coolant loops, cold plates, structure and deployable
booms, attitude control, propulsion, comms, radiation shielding, launch packing and a bottom-up cost. Then it solves
the coupled loop to a fixed point: pumps, thrusters and ADCS add load, which adds array, which adds heat, which adds
radiator, and so on. It also computes constellation totals, time to power and NPV against a ground data center that
has permitting and grid-interconnect delays.

## Quick start

```bash
pip install -r requirements.txt        # numpy, scipy, matplotlib
python examples/quickstart.py          # evaluate a design, change inputs, run an optimizer
python run_all.py                      # all analyses, ~10 min; writes results/ and figures/
```

```python
from odc import evaluate, preset
r = evaluate(preset('spacex'), Tj_max_C=70)    # any input by keyword; others from DEFAULTS
r.usd_per_kWyr, r.space_over_ground, r.m_wet, r.A_rad, r.sub, r.viol, r.time.npv_s
```

Power delivery (`power_mode`, Python only): `'onboard'` (default; each compute satellite has its own array),
`'laser'` or `'microwave'` (separate long-lived power satellites beam power to a receiver on each compute satellite),
or `'mirror'` (thin-film mirror satellites put extra suns on the compute satellite's own array). All their inputs are
in `BEAM_DEFAULTS` in `odc/constants.py`; `r.ps` holds the power-satellite sizing and efficiency chain.

```python
r = evaluate(preset('spacex'), power_mode='laser', ps_life_yr=15, beam_range_km=1)
r.ps['eta_chain'], r.ps['A_ps_array'], r.ps['m_kg'], r.usd_power_capex
```

Presets: `baseline` (the generic inputs) and `spacex` (aligned to SpaceX's published AI1 figures: 150 kW,
600 km, ~250 W/m² silicon cells, hot pumped-liquid radiator, GB300-class chips, Starship). See
`analyses/a02_spacex_vs_baseline.py` for which values are published and which are our reading of SpaceX's choices.

## Layout

| Path | What it is |
|---|---|
| `odc/model.py` | The physics and cost model (`evaluate`, `sensitivity`, `preset`) |
| `odc/constants.py` | Fluids, fin and cold-plate materials, every default input, presets, design-variable bounds |
| `odc/optimize.py` | Coordinate descent (browser method), SLSQP per discrete branch, CMA-ES, NSGA-II |
| `analyses/a01…a09` | One script per analysis; each writes `results/NN_*.md` (+ JSON) and `figures/NN_*.png` |
| `results/` | Written results, one markdown report per analysis |
| `figures/` | Charts |
| `reference/index.html` | The interactive browser model; open it in any browser |
| `reference/model.js` | Browser model source (onboard mode; cross-language parity must be reverified) |
| `reference/js_reference_cases.json` | 302 designs evaluated by the browser model, used by analysis 01 |
| `reference/notes/` | Earlier written findings: optimization review, literature comparison |

## Historical results at a glance (SpaceX-aligned inputs)

**These results predate the engineering review upgrades and must be regenerated.** The original 302-case parity dataset is historical; corrected onboard physics intentionally changes its outputs. See [engineering review status](docs/engineering-review.md).

| | Finding | Report |
|---|---|---|
| Port | Python matches the browser model to ~1e-14 on 302 designs, 0 mismatches | `01_validation.md` |
| SpaceX check | Preset reproduces 150 kW, 248 W/m² array, 70 m span, 66 kW/t (SpaceX: 70). Radiator is 130 m² vs SpaceX's 110 m²: the model's net flux at Tj 95 °C is ~1,250 W/m², not 1,400 | `02` |
| Cost | SpaceX-aligned design: $10.6k per delivered kW-yr, **1.59× ground**. Re-optimised: $9.5k, **1.43×** | `02`, `03` |
| Optimizers | Coordinate descent, SLSQP and CMA-ES agree within 0.6 %; the optimum is flat. Grid search "wins" by parking the satellite mass just above a whole-number-per-launch threshold | `03` |
| Cold-plate value | 1 K off junction-to-coolant ΔT ≈ **$12–16 per kW-yr ≈ $12–16 M/yr per GW**. About 16 K of cold-plate gain matches a $50/kg launch-price cut. One point off chip failure rate is worth $139–301 per kW-yr | `04` |
| Pareto | Junction temperature is the knob between light (hot) and reliable (cool). SpaceX-aligned preset is dominated: same Tj, cheaper and lighter designs exist | `05` |
| Uncertainty | Median space ÷ ground 1.43× (cool) / 1.60× (hot); P(cheaper than ground) ≈ 0. Space NPV > 0 in ~45–58 % of samples, but never above the ground NPV with today's inputs | `06` |
| Hot vs cool chips | With no repair the cost-optimal Tj is ~60 °C and 95 °C costs 6.4 % more. If failures drop to 0.5 %/yr (servicing), the optimum is ~80 °C and 95 °C costs only 0.3 % more. SpaceX's hot design makes sense only if failed chips are cheap to replace | `07` |
| When | Orbit needs ground power to be ~22 yr later today, ~4 yr by 2030 and ~2 yr by 2035 to win on NPV (re-optimised design) | `08` |
| Power satellites | Beaming electricity loses: laser $12.0k and microwave $11.3k per kW-yr vs $9.5k onboard. The beam chain wastes 50–75 % of the DC, so power satellites need 2–4.5× the array plus transmitter radiators; faster chip refresh narrows but never closes the gap. Mirrors reflecting ~2 suns onto bifacial arrays are the exception: $9.3k, ~3 % cheaper than onboard | `09` |

## The optimization problem

The problem is nonlinear (T⁴ radiation, exponential leakage and Arrhenius wear-out, L⁴ boom mass, power-law boiling
and learning curves), mixed-integer (wing counts; categorical fluid, loop, fin material, orientation, inner-loop
fluid), mildly nonsmooth (whole launches, max() wall sizing, laminar/turbulent switch), probably nonconvex, and
constrained. It is small (15 continuous/integer variables, 252 discrete branches) and cheap (~0.8 ms per evaluation).

| Method | Use it for |
|---|---|
| `coordinate_descent` | Robust baseline; sees the true stepped objective |
| `slsqp_branch` / `optimize_slsqp` | Fast local optimum per branch (~900 evaluations), exact constraints, Lagrange multipliers; re-optimisation for shadow prices |
| `cmaes` | Global check on a branch; handles coupled valleys and small discontinuities |
| `nsga2` | Pareto fronts across cost, mass, reliability |

Constraint margins (`optimize.margins`) cover HBM temperature, thermal runaway, boiling limit, boom stiffness, tube
velocity, deployed area, bus voltage, coolant temperature limits, inner-loop limits and launch fit. Ammonia in the
electronics bay is excluded at the branch level.

Natural next steps: automatic differentiation (JAX) for exact gradients, treating the coupling variables as
optimizer variables so the inner fixed-point loop disappears, and a robust objective such as the 80th-percentile cost
under the Monte Carlo ranges.

## Caveats

This is a conceptual model. Property data, correlations and cost rates are approximate and stated in
`odc/constants.py`; the cost model prices each line on its physical driver with a Wright learning curve. SpaceX
has not published its coolant, junction temperature, margins or internal costs; the `spacex` preset fills those
with judgement. Results are for comparing designs and finding what matters, not for quoting a price.

## Sources for the SpaceX AI1 figures

- Tom's Hardware, "SpaceX details its AI1 compute satellite" — https://www.tomshardware.com/uk/tech-industry/spacex-details-its-ai1-compute-satellite
- TechSpot — https://www.techspot.com/news/112710-elon-musk-reveals-spacex-230-foot-wide-orbital.html
- DatacenterDynamics (250 W/m² array, ~1,400 W/m² radiator assumptions) — https://www.datacenterdynamics.com/es/noticias/spacex-el-centro-de-datos-del-satelite-ai1-alcanza-una-potencia-de-calculo-maxima-de-150-kw/
- SpaceX Starmind page — https://new.spacex.com/spacexai/starmind
- Starmind spec summary (110 m² double-sided radiators) — https://optimusk.blog/blog/starmind-satellite-specs/
- SpaceX–Singulus HJT solar equipment order — https://interestingengineering.com/energy/spacex-singulus-hjt-solar-cell-production-line

## Sources for the power-beaming assumptions

- Star Catcher orbital power grid (laser power nodes, concentrated light onto clients' existing panels) — https://singularityhub.com/2026/10/01/star-catcher-is-about-to-beam-power-between-two-satellites-for-the-first-time/ and https://www.photonics.com/Articles/Star-Catcher-Industries-Reports-Wireless-Power/a71627
- Aetherflux "Galactic Brain" orbital data center — https://www.theregister.com/2025/12/10/aetherflux_space_datacenter_2027/
- 65 % multijunction GaAs laser power converters (2026) — https://www.mdpi.com/2304-6732/13/3/246
- Fraunhofer ISE 68.9 % GaAs cell under laser light — https://www.materials.fraunhofer.de/en/press/ise---record-efficiency-of-68-9--for-gaas-thin-film-photovoltaic.html
- DARPA POWER record (800 W over 8.6 km; ~20 % receiver efficiency; >50 % wall-plug industrial lasers) — https://spectrum.ieee.org/darpa-optical-wireless-power

## Local power comparison

After installing requirements, run `python serve_model.py` in the repository root and open
http://127.0.0.1:8765/. Under **Compare power architectures**, set separation and clients
per power satellite, then select **Compare four designs**. The local server evaluates
the current spacecraft inputs in all four modes. Editing the design clears the previous table.
The static page keeps its onboard-only behavior. Stop the local server with Ctrl+C.

The table uses the spacecraft model's lifetime cost and launch assumptions. It excludes
fleet replacements, workload utilization and additional packing reserves. Analysis 09
optimizes each architecture separately, so its results can differ from this fixed-input comparison.

## Thermal audit and coupled fleet sizing

[Study 10](results/10_thermal_audit.md) compares refrigerant properties and published ISS
ranges. Reproduce it from the repository root with the optional dependency
`python -m pip install CoolProp==8.1.0`, then `python -m analyses.a10_thermal_audit`.
The audit leaves the historical screening equations intact.

In **Workload & orbit**, choose **Coupled ring** under Fleet sizing to resize the
spacecraft used for fleet economics. Effective link is the provisioned rate in each
direction. Paired terminals round up to whole units. Set switch energy for electronics
beyond the optical terminals. Zero excludes this incremental load. The model assumes
continuous full line rate for power sizing and a fixed beta angle for every orbit.
The overview and optimizer keep the original spacecraft assumptions.

In Python use `evaluate_system` from `odc.study` with `size_ring=True`, `nodes`,
`link_Gbps`, `switch_pJ_bit` and `beta_deg`. The fleet model uses expected
available capacity and does not simulate individual link outages or routing.
