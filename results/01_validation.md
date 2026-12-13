# 01 — Python port vs browser model

302 designs (28 of them infeasible in both models) were evaluated by the browser model (node, model.js)
and by this Python package. Designs span every discrete option (fluid, loop, inner loop, fin material, orientation,
orbit, eclipse strategy, ground power, objective) with random continuous inputs, plus both presets.

**Mismatches above 1e-9 relative: 0.** The largest relative difference per output:

| Output | Max relative difference |
|---|---|
| m_wet | 2.0e-15 |
| A_sa | 6.9e-16 |
| A_rad | 1.4e-15 |
| T_hbm | 1.7e-16 |
| dT_jc | 3.3e-16 |
| afr_eff | 4.0e-15 |
| avail | 5.2e-16 |
| launches | 0.0e+00 |
| usd_per_kWyr | 9.6e-16 |
| g_usd_per_kWyr | 0.0e+00 |
| usd_bus | 2.2e-15 |
| m_prop | 3.9e-15 |
| P_array | 7.0e-16 |
| npv_s | 2.2e-15 |
| npv_g | 0.0e+00 |
| lcoc_s | 1.1e-15 |
| lcoc_g | 0.0e+00 |
| nviol | 0.0e+00 |
| obj | 2.0e-15 |
| iters | 0.0e+00 |

This checks agreement between current implementations, not flight validity. Nonzero mismatch counts require investigation.
