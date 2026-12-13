# Engineering review upgrades

Status: draft, not a flight-qualified design. All existing results/figures and reference cases predate these changes.

| Phase | Implemented | Remaining |
|---|---|---|
| 1 | Coupled residual and nonconvergence rejection, harness heat, CHF area basis, power fleet cost/launch accounting, optimizer constraints and feasibility-separated Monte Carlo | Execute complete analyses, examine infeasible presets, recompute parity data, audit all economic boundaries |
| 2 | Independent circular-orbit eclipse, multiloop radiation and Euler buckling screening functions | Temperature-dependent fluid data, forced-flow microgravity CHF, nonlinear fins, orbital propagation, launch loads, pointing, radiation transport and independent benchmarks |
| 3 | Ring all-reduce efficiency, useful compute and hazard functions | Integrated network topology, workload calibration, link geometry, hardware-specific radiation and maintenance architecture |
| 4 | Explicit joint-scenario scoring, empirical CVaR, chance threshold, candidate ranking and mass/volume reserve packing | Continuous/discrete robust search, calibrated joint uncertainty, sensitivity and convergence studies |
| 5 | Monthly production/launch cohort simulation and discounted useful output | Shared power infrastructure, replacements by component, disposal, commissioning, manufacturing cost learning and comparison with ground |
| Browser | Restyled dashboard, matching onboard heat/CHF/convergence changes, interactive beta angle, network and packing sensitivity | Browser execution/accessibility check, Python parity rerun, full power-satellite and fleet UI integration |

## Decisions

- CHF is a terrestrial pool-boiling screening surrogate, derated by 0.5; the wetted-area factor is only in applied heat flux. This is not a microgravity forced-flow correlation. Use validated experimental data before interpreting failure of the screen as impossibility.
- Harness loss is conservatively allocated to the managed thermal loop; spatial allocation and battery charging losses remain unmodeled.
- Power satellites are assumed identical, serving ps_clients clients. Power launch count assumes separate mass-limited launches without stowed-volume or orbit-transfer validation; it is a lower bound. Capital is prorated over asset life as before. Compute-only launch counts remain available separately.
- The solver checks seven relative residuals with floor scales; this is numerical convergence, not physical validation.
- Architecture functions are independent screening utilities, not automatically coupled to evaluate(). Ring communication assumes effective bottleneck bandwidth and no overlap. Beta angle is a fixed circular-orbit geometry, not an annual attitude solution.
- Robust scenario inputs must be supplied jointly; probability estimates are conditional on scenario calibration. Infinite failure cost is conservative; finite penalties must be justified.
- Fleet simulation uses expected constant-hazard survival, integer launch opportunities, an imposed production rate and monthly discounting. It is not a detailed industrial or servicing model.
- Browser is intentionally onboard-solar only at this stage. Historical JS reference cases are not regenerated and should not be treated as corrected regression truth.

## Verification

Run from repository root:
```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
node -e "const m=require('./reference/model.js'); console.log(m.evaluate(m.PRESETS.spacex))"
```

Run the existing analysis suite only after updating its historical parity test to compare the corrected Python and JS implementations. Reassess saved designs for feasibility and rerun optimization before publishing numerical findings. No hardware validation is implied.
