"""When does orbit make sense? Today / 2030 / 2035 scenarios on SpaceX-aligned inputs, for the hot preset design
(fixed) and a design re-optimised for each scenario (SLSQP from the 03 optimum, branch and wing counts fixed)."""
from common import save, write_md, md_table, fmt, load, dump, plt, C1, C2, INK2
from odc import evaluate, preset
from odc.optimize import slsqp_branch, ALL_KEYS, VAR_BY_KEY

KEYS = [k for k in ALL_KEYS if not VAR_BY_KEY[k].get('int')]
SCEN = {
    'Today (SpaceX-aligned)': {},
    '2030': dict(launch_usd_kg=100, launch_cadence_yr=300, value_usd_kWyr=16000, afr_compute=0.04, learning_rate=0.83),
    '2035': dict(launch_usd_kg=50, launch_cadence_yr=1000, value_usd_kWyr=16000, afr_compute=0.03, learning_rate=0.80,
                 life_yr=6),
}


def be_text(t):
    b = t.be_delay
    if b['kind'] == 'space_wins':
        return 'orbit already wins'
    if b['kind'] == 'delay':
        return f"{b['months'] / 12:.1f} yr"
    return {'never': '> 40 yr', 'ground_unprofitable': 'ground unprofitable'}[b['kind']]


def main():
    x_opt = load('best_design_cost.json')['x']
    rows, js = [], {}
    ratios = {'Hot preset design': [], 'Re-optimised design': []}
    for name, ov in SCEN.items():
        r_hot = evaluate({**preset('spacex'), **ov})
        o = slsqp_branch({**x_opt, **ov, 'objective': 'npv'}, KEYS, 'npv', maxiter=80)
        r_opt = o['result']
        for lab, r in [('Hot preset design', r_hot), ('Re-optimised design', r_opt)]:
            t = r.time
            rows.append([name, lab, ' · '.join(r.viol) or 'Pass', fmt(r.usd_per_kWyr), f'{r.space_over_ground:.2f}×', fmt(t.npv_s), fmt(t.npv_g),
                         be_text(t), fmt(r.p['Tj_max_C']), fmt(r.p['P_IT_kW'])])
            ratios[lab].append(r.space_over_ground)
            js.setdefault(name, {})[lab] = dict(usd=r.usd_per_kWyr, ratio=r.space_over_ground, npv_s=t.npv_s,
                                                npv_g=t.npv_g, breakeven=t.be_delay, Tj=r.p['Tj_max_C'],
                                                P=r.p['P_IT_kW'], viol=r.viol)
    dump('08_scenarios.json', js)

    fig, ax = plt.subplots(figsize=(8, 4))
    xs = range(len(SCEN))
    for i, (lab, col) in enumerate([('Hot preset design', C2), ('Re-optimised design', C1)]):
        ax.bar([x + (i - 0.5) * 0.36 for x in xs], ratios[lab], width=0.34, color=col, label=lab)
        for x, v in zip(xs, ratios[lab]):
            ax.text(x + (i - 0.5) * 0.36, v + 0.02, f'{v:.2f}×', ha='center', fontsize=8.5, color=INK2)
    ax.axhline(1, color=INK2, ls='--', lw=1.2)
    ax.set_xticks(list(xs), list(SCEN))
    ax.set_ylabel('Space ÷ ground, $ per delivered kW-yr')
    ax.set_title('Cost gap by scenario')
    ax.legend(fontsize=8.5)
    save(fig, '08_scenarios.png')

    sc_rows = [[k, ', '.join(f'{a}={b:g}' for a, b in v.items()) or 'preset values'] for k, v in SCEN.items()]
    write_md('08_scenarios.md', f"""
# 08 — When does orbit make sense?

Scenario inputs on top of the SpaceX-aligned preset:

{md_table(sc_rows, ['Scenario', 'Overrides'])}

The re-optimised design maximises space NPV per kW (SLSQP). Ground NPV includes permitting, build and power
interconnection time (preset: 48-month interconnect, 30 % chance of a 24-month block). "Ground delay to break even"
is the extra delay on the ground at which ground and orbit have equal NPV.

{md_table(rows, ['Scenario', 'Design', 'Screening', '$/kW-yr', 'Space ÷ ground', 'Space NPV $/kW', 'Ground NPV $/kW', 'Ground delay to break even', 'Tj °C', 'kW/sat'])}

![scenarios](../figures/08_scenarios.png)
""")
    print('a08 done')


if __name__ == '__main__':
    main()
