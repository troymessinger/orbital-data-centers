"""Check current Python against current JavaScript using the historical input cases.
The historical outputs remain untouched; this is implementation verification, not physical validation."""
import json
import math
import os
import subprocess
from common import ROOT, write_md, md_table
from odc import evaluate

KEYS = ['m_wet', 'A_sa', 'A_rad', 'T_hbm', 'dT_jc', 'afr_eff', 'avail', 'launches', 'usd_per_kWyr', 'g_usd_per_kWyr',
        'usd_bus', 'm_prop', 'P_array', 'npv_s', 'npv_g', 'lcoc_s', 'lcoc_g', 'nviol', 'obj', 'iters']


def num(x):
    return {'Infinity': math.inf, '-Infinity': -math.inf, 'NaN': math.nan}[x] if isinstance(x, str) else x


def main():
    with open(os.path.join(ROOT, 'reference', 'js_reference_cases.json'), encoding='utf-8') as file:
        cases = [entry['c'] for entry in json.load(file)]
    result = subprocess.run(['node', os.path.join(ROOT, 'reference', 'evaluate_cases.js')],
                            input=json.dumps(cases), text=True, capture_output=True, check=True)
    ref = json.loads(result.stdout)
    worst, bad, infeas = {}, 0, 0
    for e in ref:
        r = evaluate(e['c'])
        if 'inf' in e:
            infeas += 1
            bad += 0 if r.get('infeasible') else 1
            continue
        if r.get('infeasible'):
            bad += 1
            continue
        t = r.time
        py = dict(m_wet=r.m_wet, A_sa=r.A_sa, A_rad=r.A_rad, T_hbm=r.T_hbm, dT_jc=r.dT_jc, afr_eff=r.afr_eff,
                  avail=r.avail, launches=r.launches, usd_per_kWyr=r.usd_per_kWyr, g_usd_per_kWyr=r.g_usd_per_kWyr,
                  usd_bus=r.usd_bus, m_prop=r.m_prop, P_array=r.P_array, npv_s=t.npv_s, npv_g=t.npv_g,
                  lcoc_s=t.lcoc_s, lcoc_g=t.lcoc_g, nviol=len(r.viol), obj=r.objective, iters=r.iters)
        bad += t.be_delay['kind'] != e['o']['be']
        for k in KEYS:
            jv, pv = num(e['o'][k]), py[k]
            if math.isnan(jv) or math.isnan(pv):
                bad += 1
                continue
            if math.isinf(jv) or math.isinf(pv):
                bad += jv != pv
                continue
            rel = abs(pv - jv) / abs(jv) if abs(jv) > 1e-6 else abs(pv - jv)
            worst[k] = max(worst.get(k, 0), rel)
            bad += rel > 1e-9
    rows = [[k, f'{v:.1e}'] for k, v in worst.items()]
    write_md('01_validation.md', f"""
# 01 — Python port vs browser model

{len(ref)} designs ({infeas} of them infeasible in both models) were evaluated by the browser model (node, model.js)
and by this Python package. Designs span every discrete option (fluid, loop, inner loop, fin material, orientation,
orbit, eclipse strategy, ground power, objective) with random continuous inputs, plus both presets.

**Mismatches above 1e-9 relative: {bad}.** The largest relative difference per output:

{md_table(rows, ['Output', 'Max relative difference'])}

This checks agreement between current implementations, not flight validity. Nonzero mismatch counts require investigation.
""")
    print('validation mismatches:', bad)
    if bad:
        raise AssertionError(f'{bad} Python / JavaScript mismatches')


if __name__ == '__main__':
    main()
