"""Monte Carlo over uncertain inputs: the odds that orbit beats ground, for the SpaceX-aligned (hot) design and
the cool cost-optimised design, both held fixed while the world varies."""
import numpy as np
from scipy.stats import spearmanr
from common import save, write_md, md_table, fmt, load, dump, plt, C1, C2, INK2
from odc import evaluate, preset

N = 3000
# name: (low, high, log-uniform?)  -- ranges are judgement, wide on purpose
UNCERTAIN = {
    'afr_compute': (0.02, 0.10, True),          # chip failure rate at reference Tj, /yr
    'Ea_eV': (0.5, 0.9, False),                 # wear-out activation energy
    'launch_usd_kg': (50, 600, True),           # Starship internal cost now ... later
    'cell_usd_W': (0.25, 2.0, True),            # in-house HJT ... space-grade
    'compute_usd_per_kW': (18000, 35000, False),
    'blanket_kg_m2': (0.4, 1.0, False),
    'core_kg_m2': (0.4, 1.2, False),
    'learning_rate': (0.80, 0.92, False),
    'ops_usd_sat_yr': (2000, 30000, True),
    'gnd_usd_kWh': (0.04, 0.12, False),
    'gnd_facility_usd_kW': (8000, 16000, False),
    'gnd_interconnect_months': (24, 84, False),
    'value_usd_kWyr': (9000, 18000, False),
}


def sample(rng):
    s = {}
    for k, (lo, hi, lg) in UNCERTAIN.items():
        u = rng.random()
        s[k] = float(np.exp(np.log(lo) + u * (np.log(hi) - np.log(lo)))) if lg else lo + u * (hi - lo)
    return s


def main():
    rng = np.random.default_rng(11)
    samples = [sample(rng) for _ in range(N)]
    designs = {'SpaceX-aligned (hot, Tj 95 °C)': preset('spacex'),
               'Cost optimum (cool)': load('best_design_cost.json')['x']}
    out, stats = {}, {}
    for name, x in designs.items():
        ratio, npv_s, npv_g, feasible_samples = [], [], [], []
        for s in samples:
            r = evaluate({**x, **s})
            if r.get('infeasible') or r.viol:
                continue
            ratio.append(r.space_over_ground)
            npv_s.append(r.time.npv_s); npv_g.append(r.time.npv_g)
            feasible_samples.append(s)
        ratio, npv_s, npv_g = map(np.array, (ratio, npv_s, npv_g))
        out[name] = ratio
        nf = len(ratio)
        def conditional(event):
            return float(np.mean(event)) if nf else float('nan')
        stats[name] = dict(p10=float(np.percentile(ratio, 10)) if nf else float('nan'),
                           p50=float(np.percentile(ratio, 50)) if nf else float('nan'),
                           p90=float(np.percentile(ratio, 90)) if nf else float('nan'),
                           P_cheaper=float(np.sum(ratio < 1) / N),
                           P_cheaper_given_feasible=conditional(ratio < 1),
                           P_npv_pos=float(np.sum(npv_s > 0) / N),
                           P_beats_ground_npv=float(np.sum(npv_s > npv_g) / N),
                           P_feasible=nf / N, frac_violating=1 - nf / N,
                           spearman={k: float(spearmanr([s[k] for s in feasible_samples], ratio)[0])
                                     if nf > 1 else float('nan') for k in UNCERTAIN})
    dump('06_monte_carlo.json', dict(N=N, ranges=UNCERTAIN, stats=stats))

    fig, axs = plt.subplots(1, 2, figsize=(11, 4.3))
    bins = np.linspace(0.6, 3.0, 49)
    for (name, rr), col in zip(out.items(), [C2, C1]):
        axs[0].hist(rr, bins=bins, histtype='step', lw=2, color=col, label=name)
    axs[0].axvline(1.0, color=INK2, ls='--', lw=1.2)
    axs[0].text(0.98, axs[0].get_ylim()[1] * 0.92, 'cost parity', ha='right', color=INK2, fontsize=8.5)
    axs[0].set_xlabel('Space ÷ ground, $ per delivered kW-yr'); axs[0].set_ylabel('Samples')
    axs[0].set_title(f'Spread of outcomes ({N:,} samples)'); axs[0].legend(fontsize=8.5)
    sp = stats['Cost optimum (cool)']['spearman']
    keys = sorted(sp, key=lambda k: abs(sp[k]))
    axs[1].barh(range(len(keys)), [sp[k] for k in keys], color=[C1 if sp[k] > 0 else C2 for k in keys], height=0.6)
    axs[1].set_yticks(range(len(keys)), keys, fontsize=8.5)
    axs[1].axvline(0, color=INK2, lw=1)
    axs[1].set_xlabel('Rank correlation with space ÷ ground (cool design)')
    axs[1].set_title('Which uncertainty matters')
    save(fig, '06_monte_carlo.png')

    rows = [[n, f"{s['p10']:.2f}×", f"{s['p50']:.2f}×", f"{s['p90']:.2f}×", f"{100 * s['P_feasible']:.1f} %", f"{100 * s['P_cheaper_given_feasible']:.1f} %", f"{100 * s['P_cheaper']:.1f} %",
             f"{100 * s['P_npv_pos']:.0f} %", f"{100 * s['P_beats_ground_npv']:.0f} %"] for n, s in stats.items()]
    rng_rows = [[k, f'{lo:g}', f'{hi:g}', 'log-uniform' if lg else 'uniform'] for k, (lo, hi, lg) in UNCERTAIN.items()]
    rows = [['—' if value.startswith('nan') else value for value in row] for row in rows]
    top = sorted(sp.items(), key=lambda kv: -abs(kv[1]))[:4]
    write_md('06_monte_carlo.md', f"""
# 06 — Monte Carlo: the odds that orbit beats ground

Each design is held fixed while {len(UNCERTAIN)} uncertain inputs vary independently over wide ranges
({N:,} samples, same samples for both designs). The ground NPV includes the permitting and power-interconnect delay,
so "beats ground on NPV" captures the time-to-power argument as well as cost.

{md_table(rows, ['Design', 'P10', 'Median', 'P90', 'P(feasible)', 'P(cheaper given feasible)', 'P(feasible and cheaper)', 'P(space NPV > 0)', 'P(space NPV > ground NPV)'])}

![monte carlo](../figures/06_monte_carlo.png)

Inputs that move the answer most (rank correlation with space ÷ ground, cool design):
{', '.join(f'{k} ({v:+.2f})' for k, v in top)}.

## Input ranges

{md_table(rng_rows, ['Input', 'Low', 'High', 'Sampling'])}

## Reading it

* Percentiles and rank correlations are conditional on engineering feasibility.
* All unconditional success probabilities count infeasible samples as failures.
* A dash indicates no feasible sample or undefined conditional statistic. Re-optimize the designs before drawing conclusions.
""")
    print('a06 done', {k: (round(v['p50'], 2), round(v['P_beats_ground_npv'], 2)) for k, v in stats.items()})


if __name__ == '__main__':
    main()
