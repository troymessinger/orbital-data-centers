"""Run python -m analyses.a11_thermal_lifecycle at repository root."""
from collections import Counter
from itertools import product
import csv
import json
from pathlib import Path

from odc import evaluate
from odc.thermal import architectures, capillary_margin, lifecycle, transient

ROOT = Path(__file__).resolve().parents[1]/'results'
BASE = json.loads((ROOT/'best_design_cost.json').read_text())['x']
# Separate parameters for the physical grid and the reliability trade.
GRID = dict(Tj_max_C=(55,60,70,80,95), P_IT_kW=(95,111,130),
            zones=(1,4,8), spares=(0,1))


def check(x):
    r = evaluate(x,thermal_v2=True)
    if r.viol:
        return None,r.viol[0].split(':')[0]
    if capillary_margin(r.p.transport,r.T_rout) <= 0:
        return None,'Capillary head'
    t = transient(r)
    if t['freeze_margin_K'] < 0:
        return None,'Freeze'
    if abs(t['recovery_error_K']) > 1:
        return None,'Restart'
    return (r,t),''


def search(branch):
    best = None
    robust = None
    errors = Counter()
    attempts = 0
    def trial(settings):
        nonlocal best, attempts, robust
        attempts += 1
        x = {**BASE,**branch,**settings}
        result,reason = check(x)
        if result is None:
            errors[reason] += 1
            return
        r,t = result
        metrics = lifecycle(r)
        row = {**branch,**settings,**metrics,'kg':r.m_wet,'rad_m2':r.A_rad,
               'pump_W':r.P_pump,'UA_W_K':r.UA,'margin_K':t['freeze_margin_K'],
               'heater_kWh':t['heater_kWh'],'modules':r.modules,'Re':r.Re}
        if best is None or metrics['cost'] < best['cost']:
            best = row
        if robust is None or metrics['cost'] < robust['cost']:
            stress = transient(r,idle_fraction=.05)
            if stress['freeze_margin_K'] >= 0 and abs(stress['recovery_error_K']) <= 1:
                robust = dict(row,margin_K=stress['freeze_margin_K'],heater_kWh=stress['heater_kWh'])
    for values in product(*GRID.values()):
        trial(dict(zip(GRID,values),dT_cp_K=10,dT_loop=15,reserve_W=0))
    if not best:
        # Recover candidates missed by the coarse spans and hot plate geometry.
        for temp, span in product((60,80,95),(5,10)):
            trial(dict(Tj_max_C=temp,P_IT_kW=111,zones=4,spares=1,dT_cp_K=5,dT_loop=span,reserve_W=0))
    if best:
        # Local refinement of coolant spans and survival heater sizing.
        settings = {k:best[k] for k in GRID}
        for a,b,h in product((5,10) if branch['cp_fluid']!='same' and branch['cp_loop']=='single' else (10,),
                             (5,8,15) if branch['loop']=='single' else (15,), (0,1500,6000)):
            trial(dict(settings,dT_cp_K=a,dT_loop=b,reserve_W=h))
    return [dict(item or branch,attempts=attempts,passing_nominal=attempts-sum(errors.values()),
                 rejection='' if item else (errors.most_common(1)[0][0] if not best else 'Standby scenario'))
            for item in (best,robust)]


def main():
    rows = []
    for i,branch in enumerate(architectures()):
        rows.append(search(branch))
        if i%30==0:
            print(i+1,'architectures',flush=True)
    for case,name in enumerate(('thermal_lifecycle','standby_stress')):
        ordered = sorted((pair[case] for pair in rows),key=lambda b:b.get('cost',float('inf')))
        with (ROOT/f'11_{name}.csv').open('w',newline='',encoding='utf8') as f:
            w = csv.DictWriter(f,fieldnames=list(ordered[0]))
            w.writeheader()
            w.writerows(ordered)
        print(name,sum('cost' in row for row in ordered),ordered[0])


if __name__=='__main__':
    main()
