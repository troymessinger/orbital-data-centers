# 01 — Python port vs browser model

302 designs (27 of them infeasible in both models) were evaluated by the browser model (node, model.js)
and by this Python package. Designs span every discrete option (fluid, loop, inner loop, fin material, orientation,
orbit, eclipse strategy, ground power, objective) with random continuous inputs, plus both presets.

**Mismatches above 1e-9 relative: 0.** The largest relative difference per output:

| Output | Max relative difference |
|---|---|
| m_wet | 5.8e-16 |
| A_sa | 3.9e-16 |
| A_rad | 1.0e-15 |
| T_hbm | 1.6e-16 |
| dT_jc | 7.2e-16 |
| afr_eff | 4.0e-15 |
| avail | 8.4e-16 |
| launches | 0.0e+00 |
| usd_per_kWyr | 9.9e-16 |
| g_usd_per_kWyr | 0.0e+00 |
| usd_bus | 1.3e-15 |
| m_prop | 1.4e-14 |
| P_array | 3.7e-16 |
| npv_s | 2.1e-15 |
| npv_g | 0.0e+00 |
| lcoc_s | 5.0e-16 |
| lcoc_g | 0.0e+00 |
| nviol | 0.0e+00 |
| obj | 2.1e-15 |
| iters | 0.0e+00 |

Differences are floating-point round-off; the two implementations are the same model.
