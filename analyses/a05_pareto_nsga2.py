"""NSGA-II Pareto front: cost vs mass vs chip failure rate, on the best discrete branch from analysis 03.
Shows where SpaceX's hot, light design and the cool, reliable cost optimum sit on the same trade-off surface."""
import numpy as np
from common import save, write_md, md_table, fmt, load, dump, plt, C1, C2, INK, INK2
from odc import evaluate, preset
from odc.optimize import nsga2, encode, ALL_KEYS


def main():
    best = load('best_design_cost.json')
    branch = best['branch']
    base = {**preset('spacex'), **branch}
    seeds = [encode(best['x'], ALL_KEYS), encode(preset('spacex'), ALL_KEYS)]
    objs = [lambda r: r.usd_per_kWyr, lambda r: r.kg_per_kW, lambda r: 100 * r.afr_eff]
    res = nsga2(base, objs, ALL_KEYS, pop=100, gens=80, seed=3, seeds_u=seeds)
    F, R = res['F'], res['R']
    front = res['front']
    pts = sorted(((F[i][0], F[i][1], F[i][2], R[i].p['Tj_max_C'], R[i].p['P_IT_kW']) for i in front))
    dump('05_pareto_front.json', [dict(usd_per_kWyr=a, kg_per_kW=b, afr_pct=c, Tj_C=d, P_IT_kW=e) for a, b, c, d, e in pts])

    sx, opt = evaluate(preset('spacex')), evaluate(best['x'])
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.6))
    P = np.array(pts)
    for ax, j, ylab in [(axs[0], 1, 'Wet kg per kW'), (axs[1], 2, 'Chip failure rate, %/yr')]:
        sc = ax.scatter(P[:, 0], P[:, j], c=P[:, 3], cmap='Blues', vmin=40, vmax=105, s=28,
                        edgecolors='#fcfcfb', linewidths=0.8, label='Pareto-optimal designs')
        for r, col, mk, lab in [(sx, C2, 'D', 'SpaceX-aligned preset'), (opt, INK, '*', 'Cost optimum (03)')]:
            y = r.kg_per_kW if j == 1 else 100 * r.afr_eff
            ax.scatter([r.usd_per_kWyr], [y], color=col, marker=mk, s=110 if mk == '*' else 60, zorder=5, label=lab,
                       edgecolors='#fcfcfb', linewidths=1)
        ax.set_xlabel('$ per delivered kW-yr')
        ax.set_ylabel(ylab)
    axs[0].set_title('Cost vs mass (colour: junction temperature)')
    axs[1].set_title('Cost vs chip failure rate')
    axs[1].legend(fontsize=8.5, loc='upper right')
    cb = fig.colorbar(sc, ax=axs, shrink=0.85, pad=0.01)
    cb.set_label('Junction temperature, °C', color=INK2)
    import os
    from common import FIGURES
    fig.savefig(os.path.join(FIGURES, '05_pareto_front.png'), dpi=150, bbox_inches='tight')
    plt.close(fig)

    # Summarise the front at a few cost levels
    lo = P[np.argmin(P[:, 0])]
    light = P[np.argmin(P[:, 1])]
    reliable = P[np.argmin(P[:, 2])]
    rows = [['Cheapest', fmt(lo[0]), fmt(lo[1], 1), fmt(lo[2], 1), fmt(lo[3]), fmt(lo[4])],
            ['Lightest', fmt(light[0]), fmt(light[1], 1), fmt(light[2], 1), fmt(light[3]), fmt(light[4])],
            ['Most reliable', fmt(reliable[0]), fmt(reliable[1], 1), fmt(reliable[2], 1), fmt(reliable[3]), fmt(reliable[4])],
            ['SpaceX-aligned preset', fmt(sx.usd_per_kWyr), fmt(sx.kg_per_kW, 1), fmt(100 * sx.afr_eff, 1), fmt(sx.p['Tj_max_C']), fmt(sx.p['P_IT_kW'])]]
    write_md('05_pareto_front.md', f"""
# 05 — Pareto front: cost vs mass vs reliability (NSGA-II)

Three objectives minimised together: $ per delivered kW-yr, wet kg per kW, and compute failure rate. Branch fixed
to the best from analysis 03 ({branch['fluid']} {branch['loop']}, {branch['fin_mat']} fins, {branch['rad_orient']}); all 15 design variables free;
SpaceX-aligned cost and technology inputs. Population 100, 80 generations ({res['evals']:,} evaluations,
{res['seconds']:.0f} s). {len(front)} feasible non-dominated designs on the final front.

{md_table(rows, ['Design', '$/kW-yr', 'kg/kW', 'Failures %/yr', 'Tj °C', 'kW/sat'])}

![pareto](../figures/05_pareto_front.png)

## Reading it

* Junction temperature is the main knob along the front: hot designs are light, cool designs are reliable, and
  the cheapest designs sit in between, nearer the cool end, because unrepaired chip failures are expensive.
* The SpaceX-aligned preset sits off the front: with the same inputs there are designs that are cheaper and no
  heavier, mostly by choosing a different power per satellite and wing layout.
* If failed chips are replaced (servicing, fast satellite turnover) or simply fail less, the cost optimum moves
  toward the hot, light end. Analysis 07: at 0.5 %/yr the cost-optimal Tj rises to about 80 °C and running at 95 °C
  costs only 0.3 % more.
""")
    print('a05 done', len(front))


if __name__ == '__main__':
    main()
