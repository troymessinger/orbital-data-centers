# Engineering review upgrades

Status: draft, not a flight-qualified design. All existing results/figures and reference cases predate these changes.

| Phase | Implemented | Remaining |
|---|---|---|
| 1 | Coupled residual and nonconvergence rejection, harness heat, CHF area basis, power fleet cost/launch accounting, optimizer constraints and feasibility-separated Monte Carlo | Execute complete analyses, investigate thermal screening failures, run live Python/JS parity in CI, audit all economic boundaries |
| 2 | Independent circular-orbit eclipse, multiloop radiation and Euler buckling screening functions | Temperature-dependent fluid data, forced-flow microgravity CHF, nonlinear fins, orbital propagation, launch loads, pointing, radiation transport and independent benchmarks |
| 3 | Ring all-reduce efficiency, useful compute and hazard functions | Topology-aware network model, workload calibration, link geometry, hardware-specific radiation and maintenance architecture |
| 4 | Explicit joint-scenario scoring, empirical CVaR, chance threshold, candidate ranking and mass/volume reserve packing | Continuous/discrete robust search, calibrated joint uncertainty, sensitivity and convergence studies |
| 5 | Monthly production/launch cohort simulation and discounted useful output | Shared power infrastructure, replacements by component, disposal, commissioning, manufacturing cost learning and comparison with ground |
| Browser | Restyled dashboard, matching onboard heat/CHF/convergence changes, interactive beta angle, network and packing sensitivity | DOM/visual/accessibility tests, Python parity run, full power-satellite UI integration |

## Decisions

- CHF is a terrestrial pool-boiling screening surrogate, derated by 0.5; the wetted-area factor is only in applied heat flux. This is not a microgravity forced-flow correlation. Use validated experimental data before interpreting failure of the screen as impossibility.
- Harness loss is conservatively allocated to the managed thermal loop; spatial allocation and battery charging losses remain unmodeled.
- Power satellites are assumed identical, serving ps_clients clients. Power launch count assumes separate mass-limited launches without stowed-volume or orbit-transfer validation; it is a lower bound. Capital is prorated over asset life as before. Compute-only launch counts remain available separately.
- The solver checks seven relative residuals with floor scales; this is numerical convergence, not physical validation.
- Architecture functions are independent screening utilities, not automatically coupled to evaluate(). Ring communication assumes effective bottleneck bandwidth and no overlap. Beta angle is a fixed circular-orbit geometry, not an annual attitude solution.
- Robust scenario inputs must be supplied jointly; probability estimates are conditional on scenario calibration. Infinite failure cost is conservative; finite penalties must be justified.
- Fleet simulation uses expected constant-hazard survival, integer launch opportunities, an imposed production rate and monthly discounting. It is not a detailed industrial or servicing model.
- Browser is intentionally onboard-solar only at this stage. The historical input cases now drive a live Python/JS comparison; old numerical outputs remain archival. The browser contains a monthly fleet simulation and useful-capacity chart. Beta angle in the browser remains an independent explorer; in Python evaluate_system it can explicitly set eclipse fraction.

## Verification

Run from repository root:
```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
node -e "const m=require('./reference/model.js'); console.log(m.evaluate(m.PRESETS.spacex))"
```

The historical parity test now compares current Python with current JS. Run python analyses/a01_validate_against_js.py before python run_all.py. Reassess saved designs for feasibility and rerun optimization before publishing numerical findings. No hardware validation is implied.

## Follow-up implementation

- `odc.study.evaluate_system` connects an optional fixed-beta eclipse, ring communication efficiency, utilization and packing growth to the coupled spacecraft analysis. It returns a distinct useful reference IT kW-year measure, not a FLOP or token benchmark. An optional monthly fleet analysis is available for feasible onboard systems.
- `rank_system_designs` evaluates a finite design set under joint system/spacecraft scenarios. Infinite costs penalize any infeasible scenario.
- Make-to-demand fleet production caps manufacturing at current unmet expected demand, rather than charging for indefinitely accumulating inventory.
- Browser and standalone JS computational models were evaluated directly over all 302 historical inputs: 274 converged, 48 passed all implemented constraints, 226 converged with violations and 28 were rejected. No JavaScript execution exceptions. Exact inline-vs-standalone output agreement was observed on all 302 inputs.
- Generic baseline passed screening; SpaceX-aligned preset converged with a CHF screening violation (222 kW/m² applied versus about 184 kW/m² allowable). These are JS computational results, not a validated flight envelope.
- GitHub Actions configuration runs unit tests, inline parity, current Python/JS comparison and script syntax checks. Local verification passed 12 Python tests and the 302-case cross-language comparison. The inline test samples the delay function at 0, 1, 12, 60 and 120 months. Browser DOM rendering and visual inspection remain unverified.
