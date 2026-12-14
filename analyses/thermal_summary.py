"""Summarize and independently replay winning thermal configurations."""
from collections import Counter
from itertools import product
from pathlib import Path
import csv
import math
import sys
from .a11_thermal_lifecycle import BASE, ROOT, GRID, check
from odc.thermal import architectures, transient, lifecycle

KEYS = ['fluid','loop','cp_fluid','cp_loop','transport']
SETTINGS = [*GRID,'dT_cp_K','dT_loop','reserve_W']


def design(row):
    return {**BASE,**{k:row[k] for k in KEYS},**{k:int(row[k]) for k in SETTINGS}}


def replay(row):
    pair, reason = check(design(row))
    if not pair:
        raise ValueError(reason)
    r,t = pair
    if not math.isclose(lifecycle(r)['cost'],float(row['cost']),rel_tol=1e-6):
        raise ValueError('Cost mismatch')
    return r


def load(name):
    with (ROOT/f'11_{name}.csv').open(encoding='utf8') as f:
        rows = list(csv.DictReader(f))
    def key(row):
        return tuple(row[k] for k in KEYS)
    if len(rows)!=len(set(map(key,rows))) or set(map(key,rows))!=set(map(key,architectures())):
        raise ValueError('Missing or duplicate configuration')
    good = [row for row in rows if row['cost']]
    if not good or min(float(r['cost']) for r in good)!=float(rows[0]['cost']):
        raise ValueError('Ranking failure')
    for row in good:
        r = replay(row)
        stress = transient(r,idle_fraction=.05 if name=='standby_stress' else .02)
        if stress['freeze_margin_K']<0 or abs(stress['recovery_error_K'])>1:
            raise ValueError('Thermal replay failure')
    return rows,good


def main():
    rows,good = load('thermal_lifecycle')
    _,stress = load('standby_stress')
    r = replay(good[0])
    table = ['# 11 — Cooling lifecycle trade study','',
        f'{len(good)} of {len(rows)} configurations passed at least one nominal trial across '
        f'{sum(int(b["attempts"]) for b in rows):,} evaluations. '
        f'{len(stress)} also had an acceptable 5% standby case. '
        'Each row below is the best sampled design for that configuration. '
        'The metric discounts both satellite costs and useful reference IT output from commissioning. '
        'It includes reliability, eclipse duty, 85% utilization and 95% network efficiency. '
        'Do not compare it directly with the earlier undiscounted cost per delivered kW-year.',
        '', '| Radiator | Phase | Chip circuit | Transport | kg | m² | Pump W | $/useful kW-year |',
        '|---|---|---|---|---:|---:|---:|---:|']
    for b in good[:12]:
        chip = 'direct' if b['cp_fluid']=='same' else b['cp_fluid']+' '+b['cp_loop']
        table.append('| '+' | '.join([b['fluid'],b['loop'],chip,b['transport']]+
            [format(float(b[k]),',.0f') for k in ('kg','rad_m2','pump_W','cost')])+' |')
    table += ['', '## Leading design', '',
              f'{r.p.P_IT_kW} kW, {r.p.Tj_max_C} °C junction, {r.p.dT_loop} K coolant span, '
              f'{r.p.zones} zones, {r.p.spares} spare pump per train and {r.p.reserve_W} W heater reserve. '
              f'Expected cooling capacity at year {r.p.life_yr:g} is {float(good[0]["cooling_eol"]):.1%}.',
              '', '### Standby and failure tests', '',
              '| Scenario | Minimum cold end °C | Margin above operating floor K | Heater kWh | Capacity |',
              '|---|---:|---:|---:|---:|']
    for label,kw in [('Nominal',{}),('One isolated zone',dict(failed_zones=1)),
                     ('5% rejection',dict(idle_fraction=.05)),('8% rejection',dict(idle_fraction=.08))]:
        t = transient(r,**kw)
        table.append(f"| {label} | {t['min_K']-273.15:.1f} | {t['freeze_margin_K']:.1f} | {t['heater_kWh']:.2f} | {t['capacity']:.0%} |")
    table += ['', 'Negative margins indicate failure. After crossing the floor the simulated temperature is '
              'an extrapolation without ice physics. The operating floor includes a design margin.',
              '', '### Additional freeze protection at 8% residual rejection', '',
              'The two lowest-cost nominal configurations are resized for extra eclipse and recharge power. '
              'The heater runs only as needed. Shutdown assumes the bus remains powered. '
              'Costs on failed rows are diagnostic. This is a sensitivity test outside the main search.',
              '', '| Fluid | Heater kW | Battery kWh | Heater use kWh | Minimum margin K | $/useful kW-year |',
              '|---|---:|---:|---:|---:|---:|']
    for row in good[:2]:
        for watts in (0,3000,6000,8000):
            pair,_ = check(dict(design(row),reserve_W=watts))
            if pair:
                candidate = pair[0]
                case = transient(candidate,idle_fraction=.08)
                table.append(f"| {row['fluid']} | {watts/1000:g} | {candidate.E_batt_kWh:.2f} | "
                             f"{case['heater_kWh']:.2f} | {case['freeze_margin_K']:.1f} | {lifecycle(candidate)['cost']:,.0f} |")
    table += ['', '| Phase end | Elapsed s | Nominal cold end °C | 5% cold end °C |','|---|---:|---:|---:|']
    for (mode,s,temp,_),(_,_,cold,_) in zip(transient(r)['trace'],transient(r,idle_fraction=.05)['trace']):
        table.append(f'| {mode} | {s:.0f} | {temp:.2f} | {cold:.2f} |')
    table += ['', '### Reliability sensitivity', '',
              'Only zoning and redundancy are reselected below. Other variables stay at the winning values.',
              '', '| Assumptions | Zones | Spares | $/useful kW-year |','|---|---:|---:|---:|']
    for name,params in [('Nominal',{}),('Pump hazard 0.005/yr',dict(pump_rate=.005)),
                        ('Pump hazard 0.10/yr',dict(pump_rate=.10)),
                        ('Isolation succeeds 75%',dict(isolation=.75))]:
        candidates = []
        for z,s in product(GRID['zones'],GRID['spares']):
            pair,_ = check(dict(design(good[0]),zones=z,spares=s))
            if pair:
                candidates.append((lifecycle(pair[0],**params)['cost'],z,s))
        cost,z,s = min(candidates)
        table.append(f'| {name} | {z} | {s} | {cost:,.0f} |')
    table += ['', '## Configurations without a passing trial', '',
              'Most frequent rejection per configuration. A grid or pressure screen failure does not rule out redesigned channels.','']
    for reason,n in Counter(b['rejection'] for b in rows if not b['cost']).most_common():
        table.append(f'- {n} — {reason}')
    table += ['', '[Assumptions and limits](../docs/thermal-lifecycle.md) · [Nominal CSV](11_thermal_lifecycle.csv) · [Standby CSV](11_standby_stress.csv)']
    report = ROOT/'11_thermal_lifecycle.md'
    content = '\n'.join(table)+'\n'
    if '--check' in sys.argv:
        if content!=report.read_text(encoding='utf8'):
            raise ValueError('Regenerated thermal report differs')
    else:
        report.write_text(content,encoding='utf8')


if __name__=='__main__':
    main()
