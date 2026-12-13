"""Quick start: evaluate a design, change an input, and run an optimizer."""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding='utf-8')   # Windows consoles: allow °C, m², →
except Exception:
    pass
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from odc import evaluate, preset
from odc.optimize import slsqp_branch, ALL_KEYS

# 1. SpaceX AI1-aligned satellite (all other inputs from DEFAULTS)
r = evaluate(preset('spacex'))
print(f"SpaceX-aligned: {r.p['P_IT_kW']:.0f} kW, {r.m_wet:,.0f} kg wet, {r.A_sa:.0f} m² solar, {r.A_rad:.0f} m² radiator")
print(f"  ${r.usd_per_kWyr:,.0f} per delivered kW-yr = {r.space_over_ground:.2f}× ground; violations: {r.viol or 'none'}")

# 2. Change any input by keyword
r2 = evaluate(preset('spacex'), Tj_max_C=70, launch_usd_kg=100)
print(f"Tj 70 °C and $100/kg launch: ${r2.usd_per_kWyr:,.0f}/kW-yr, radiator {r2.A_rad:.0f} m²")

# 3. Mass breakdown
for k, v in sorted(r.sub.items(), key=lambda kv: -kv[1])[:6]:
    print(f"  {k:28s} {v:7.0f} kg")

# 4. Gradient-based optimisation on this discrete branch (about 1 s)
o = slsqp_branch({**preset('spacex'), 'objective': 'cost'}, ALL_KEYS, 'cost')
ro = o['result']
print(f"SLSQP optimum: {ro.p['P_IT_kW']:.0f} kW, Tj {ro.p['Tj_max_C']:.0f} °C, ${ro.usd_per_kWyr:,.0f}/kW-yr "
      f"({ro.space_over_ground:.2f}× ground), {o['evals']} evaluations")
