"""Hot vs cool chips. Fix the junction temperature, re-optimise everything else (SLSQP, best branch from 03),
and see what each Tj costs. Repeat with lower chip failure rates (a proxy for faster replacement or servicing,
or more robust chips) to find when SpaceX's hot design becomes the cost optimum."""
import numpy as np
from common import save, write_md, md_table, fmt, load, dump, plt, C1, C2, C3, INK2
from odc import evaluate
from odc.optimize import slsqp_branch, smooth_metric, ALL_KEYS, VAR_BY_KEY

KEYS = [k for k in ALL_KEYS if not VAR_BY_KEY[k].get('int') and k != 'Tj_max_C']
TJS = list(range(55, 106, 5))
CASES = [('Chip failures 5 %/yr (preset)', 0.05, C1), ('2 %/yr', 0.02, C2), ('0.5 %/yr (≈ serviced)', 0.005, C3)]


def main():
    x0 = {**load('best_design_cost.json')['x'], 'objective': 'cost'}
    res = {}
    for label, afr, _ in CASES:
        rows, x = [], dict(x0)
        for tj in TJS:
            o = slsqp_branch({**x, 'Tj_max_C': tj, 'afr_compute': afr}, KEYS, 'cost', maxiter=80)
            r = o['result']
            ok = not r.viol
            rows.append(dict(Tj=tj, usd=smooth_metric(r, 'cost') if ok else None, rad=r.A_rad / r.p['P_IT_kW'],
                             afr=r.afr_eff, avail=r.avail, kgkw=r.kg_per_kW, P=r.p['P_IT_kW'], hbm=r.T_hbm - 273.15,
                             viol=r.viol))
            x = o['x']
        res[label] = rows
        print(label, [(d['Tj'], round(d['usd']) if d['usd'] else None) for d in rows])
    dump('07_hot_vs_cool.json', res)

    fig, axs = plt.subplots(1, 2, figsize=(11, 4.3))
    for label, afr, col in CASES:
        rows = [d for d in res[label] if d['usd']]
        axs[0].plot([d['Tj'] for d in rows], [d['usd'] for d in rows], marker='o', color=col, label=label)
        best = min(rows, key=lambda d: d['usd'])
        axs[0].scatter([best['Tj']], [best['usd']], s=140, facecolors='none', edgecolors=col, linewidths=2)
    axs[0].axvline(95, color=INK2, ls='--', lw=1.2)
    axs[0].text(94, axs[0].get_ylim()[1], 'SpaceX-aligned Tj', ha='right', va='top', color=INK2, fontsize=8.5)
    axs[0].set_xlabel('Junction temperature, °C'); axs[0].set_ylabel('Optimised $ per delivered kW-yr')
    axs[0].set_title('Cost at each junction temperature (circles: optimum)'); axs[0].legend(fontsize=8.5)
    rows = [d for d in res[CASES[0][0]] if d['usd']]
    axs[1].plot([d['Tj'] for d in rows], [d['rad'] for d in rows], marker='o', color=C1, label='Radiator m² per kW')
    axs[1].set_xlabel('Junction temperature, °C'); axs[1].set_ylabel('Radiator m² per kW')
    axs[1].set_title('Radiator area falls as chips run hotter')
    save(fig, '07_hot_vs_cool.png')

    table = []
    for label, afr, _ in CASES:
        rows = [d for d in res[label] if d['usd']]
        b = min(rows, key=lambda d: d['usd'])
        hot = next((d for d in rows if d['Tj'] == 95), None)
        table.append([label, fmt(b['Tj']), fmt(b['usd']), fmt(hot['usd']) if hot else 'infeasible',
                      f"{100 * (hot['usd'] / b['usd'] - 1):.1f} %" if hot else '—', fmt(b['rad'], 2), fmt(b['P'])])
    detail = [[d['Tj'], fmt(d['usd']), fmt(d['rad'], 2), f"{100 * d['afr']:.1f}", f"{d['avail']:.3f}", fmt(d['kgkw'], 1),
               fmt(d['hbm']), '; '.join(d['viol']) or '—'] for d in res[CASES[0][0]]]
    write_md('07_hot_vs_cool_chips.md', f"""
# 07 — Hot vs cool chips

For each junction temperature, every other design variable is re-optimised (SLSQP, wing counts and the discrete
branch fixed from analysis 03, SpaceX-aligned cost inputs). The chip failure rate at the 90 °C reference is then
lowered to mimic faster replacement, in-orbit servicing or more robust chips.

{md_table(table, ['Failure rate at 90 °C', 'Cost-optimal Tj, °C', 'Optimal $/kW-yr', '$/kW-yr at Tj 95 °C', 'Penalty for running at 95 °C', 'Radiator m²/kW at optimum', 'kW/sat at optimum'])}

![hot vs cool](../figures/07_hot_vs_cool.png)

## Detail, preset failure rate

{md_table(detail, ['Tj °C', '$/kW-yr', 'Radiator m²/kW', 'Failures %/yr', 'Availability', 'kg/kW', 'HBM °C', 'Violations'])}

## Reading it

* Hotter chips shrink the radiator (T⁴), but leakage power rises and wear-out accelerates (Arrhenius). Without
  repair, every failed chip is a stranded asset, so the cost optimum sits well below 95 °C.
* As the failure rate falls (or failed chips get replaced), the optimum moves hotter. The table shows how far it
  moves and how much running at 95 °C costs in each case.
""")
    print('a07 done')


if __name__ == '__main__':
    main()
