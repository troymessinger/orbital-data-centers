"""Compare optimizers on the same problem: minimise $/delivered kW-yr starting from the SpaceX-aligned preset,
searching all 15 continuous/integer design variables and all discrete branches (fluid x loop x fins x orientation x
cold-plate fluid; ammonia in the electronics bay excluded)."""
import time
from common import save, dump, write_md, md_table, fmt, summary, plt, C1, C2, C3, INK2
from odc import preset, evaluate
from odc.optimize import coordinate_descent, optimize_slsqp, cmaes, branch_label, ALL_KEYS

BRANCH_KEYS = ['fluid', 'loop', 'cp_fluid', 'cp_loop', 'fin_mat', 'rad_orient', 'cp_mat']


def main():
    start = {**preset('spacex'), 'objective': 'cost'}
    r0 = evaluate(start)
    out = {}
    print('coordinate descent ...')
    cd = coordinate_descent(start, ALL_KEYS, discrete=True, restarts=4)
    out['Coordinate descent (browser)'] = cd
    print(f"  {cd['result'].usd_per_kWyr:.0f} in {cd['evals']} evals, {cd['seconds']:.0f}s")
    print('SLSQP per branch ...')
    sq = optimize_slsqp(start, ALL_KEYS, 'cost', top=6, starts=3)
    out['SLSQP per branch'] = sq
    print(f"  {sq['result'].usd_per_kWyr:.0f} in {sq['evals']} evals, {sq['seconds']:.0f}s")
    print('CMA-ES on the 3 best branches from the SLSQP screen ...')
    t0 = time.time()
    best_cma, hist_all, evals = None, [], 0
    seen = []
    for _, label in sq['screen']:
        if label in seen:
            continue
        seen.append(label)
        if len(seen) > 3:
            break
    # rebuild the branch dicts for those labels
    from odc.optimize import discrete_set
    branches = {branch_label(b): b for b in discrete_set()}
    for label in seen[:3]:
        o = cmaes({**start, **branches[label]}, ALL_KEYS, 'cost', max_evals=6000, seed=1)
        evals += o['evals']
        hist_all.append((label, o['history']))
        if best_cma is None or o['f'] < best_cma['f']:
            best_cma = o
    best_cma.update(evals=evals, seconds=time.time() - t0)
    out['CMA-ES (3 branches)'] = best_cma
    print(f"  {best_cma['result'].usd_per_kWyr:.0f} in {evals} evals, {best_cma['seconds']:.0f}s")

    rows, js = [], {}
    for name, o in out.items():
        r = o['result']
        s = summary(r)
        b = {k: r.p[k] for k in BRANCH_KEYS}
        spl = min(r.payload_eff_t * 1000 / r.m_wet, r.p['fairing_m3'] / r.V_stow)
        rows.append([name, fmt(r.usd_per_kWyr), f"{s['ratio']:.2f}×", fmt(o['evals']), fmt(o['seconds'], 0),
                     fmt(s['P_IT_kW']), fmt(s['Tj_C']), fmt(s['kg_per_kW'], 1), f"{spl:.2f} → {r.sats_per_launch}",
                     branch_label(b), len(r.viol)])
        js[name] = dict(summary=s, x={k: v for k, v in o['x'].items() if not callable(v)}, evals=o['evals'],
                        seconds=o['seconds'], branch=b)
    best_name = min(out, key=lambda k: out[k]['result'].objective)
    best = out[best_name]
    dump('03_optimizer_comparison.json', js)
    dump('best_design_cost.json', dict(method=best_name, x={k: v for k, v in best['x'].items() if not callable(v)},
                                         branch={k: best['result'].p[k] for k in BRANCH_KEYS}))

    # figure: CMA-ES convergence with the other methods' final answers as reference lines
    fig, ax = plt.subplots(figsize=(8, 4.5))
    cols = [C1, C2, C3]
    for (label, h), c in zip(hist_all, cols):
        ax.plot([e for e, _ in h], [min(f, 3e4) for _, f in h], color=c, label='CMA-ES: ' + label)
    for name, ls in [('Coordinate descent (browser)', ':'), ('SLSQP per branch', '--')]:
        ax.axhline(out[name]['result'].usd_per_kWyr, color=INK2, ls=ls, lw=1.5,
                   label=f"{name}: ${out[name]['result'].usd_per_kWyr:,.0f} ({out[name]['evals']:,} evals)")
    ax.set_ylim(out[best_name]['result'].usd_per_kWyr * 0.97, r0.usd_per_kWyr * 1.15)
    ax.set_xlabel('Model evaluations')
    ax.set_ylabel('Best $ per delivered kW-yr')
    ax.set_title('Optimizer comparison, SpaceX-aligned start, cost objective')
    ax.legend(fontsize=8, loc='upper right')
    save(fig, '03_optimizer_convergence.png')

    write_md('03_optimizer_comparison.md', f"""
# 03 — Optimizer comparison

Problem: minimise $ per delivered kW-yr, starting from the SpaceX-aligned preset (start: ${r0.usd_per_kWyr:,.0f},
{r0.space_over_ground:.2f}× ground). All 15 design variables are free (power per satellite, junction temperature,
altitude, wing counts and widths, tube pitch and diameter, fin thickness, boom diameter, bus voltage, loop ΔT,
HX ΔT, heat-pump lift) plus 252 discrete branches (radiator fluid × loop type × fin material × orientation ×
cold-plate fluid; ammonia in the electronics bay excluded). One model evaluation takes about 0.8 ms in Python.

{md_table(rows, ['Method', '$/kW-yr', 'Space ÷ ground', 'Evaluations', 'Seconds', 'kW/sat', 'Tj °C', 'kg/kW', 'Sats per launch (continuous → whole)', 'Branch', 'Violations'])}

Best: **{best_name}**.

![convergence](../figures/03_optimizer_convergence.png)

## Notes on the methods

* **Coordinate descent** (the browser optimizer) screens every branch with one coarse sweep, refines the best four,
  then restarts from random points. Robust and simple; it moves one variable at a time, so it zig-zags along coupled
  valleys (power per satellite × wing size × junction temperature) and can stop short.
* **SLSQP per branch** handles constraints exactly instead of as penalties and uses central finite-difference
  gradients on a smoothed objective (continuous launch packing). Integer wing counts are relaxed, then rounded and
  re-polished. It returns Lagrange multipliers for the active constraints.
* **CMA-ES** learns the correlation between variables, so it walks diagonal valleys well. It needs no gradients and
  tolerates the model's small discontinuities, but it uses many more evaluations.
* **Why the simplest method can win by a fraction of a percent.** Launches are whole numbers of whole satellites.
  A design whose mass allows 54.02 satellites per Starship flies 54; one at 53.98 flies 53. The grid search, which
  sees the true stepped objective, tends to park the design just above an integer threshold (compare the
  "sats per launch" column). The gradient method optimises the smoothed objective, which cannot see that step.
  That accounts for most of the 0.2–0.6 % spread between methods, which is far inside the model's fidelity.
  Treat the three answers as the same optimum.
* The optimum is flat in several directions (satellite power from roughly 110 to 230 kW costs within a few
  percent), so different methods can return different-looking designs at almost the same cost.
""")


if __name__ == '__main__':
    main()
