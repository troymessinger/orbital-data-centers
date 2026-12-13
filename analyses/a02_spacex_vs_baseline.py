"""SpaceX AI1-aligned preset vs the generic baseline vs ground, plus the cost-optimised design from analysis 03."""
from common import save, write_md, md_table, fmt, summary, load, plt, C1, C2, C3, C4, INK2
from odc import evaluate, preset

PUBLISHED = [  # SpaceX AI1 (June 2026 reveal); see README for sources
    ('Compute power', '150 kW peak / 120 kW average', 'P_IT_kW', '{:.0f} kW'),
    ('Solar array specific power', '~250 W/m²', 'q_array', '{:.0f} W/m²'),
    ('Radiator flux', '~1,400 W/m² (110 m²)', 'q_rad', '{:,.0f} W/m²'),
    ('Radiator area', '110 m² (later reports 160–230 m²)', 'A_rad', '{:.0f} m²'),
    ('Deployed span', '70 m', 'span_m', '{:.0f} m'),
    ('Power per mass', '70 kW/t', 'kW_per_t', '{:.0f} kW/t'),
]


def parts(r):
    k = r.kWyr
    p = r.p
    gk = p['P_IT_kW'] * p['life_yr'] * p['gnd_avail']
    space = dict(Chips=r.usd_compute / k, **{'Bus / facility + power': r.usd_bus / k}, Launch=r.usd_launch / k,
                 Operations=r.usd_ops / k)
    fac = p['P_IT_kW'] * p['gnd_facility_usd_kW'] * min(1, p['life_yr'] / p['gnd_facility_life_yr']) / gk
    energy = p['P_IT_kW'] * p['gnd_pue'] * 8766 * p['life_yr'] * p['gnd_usd_kWh'] / gk
    ground = dict(Chips=p['P_IT_kW'] * p['compute_usd_per_kW'] / gk, **{'Bus / facility + power': fac + energy},
                  Launch=0.0, Operations=0.0)
    return space, ground


def main():
    best = load('best_design_cost.json')['x']
    designs = {'Generic baseline (defaults)': evaluate(preset('baseline')),
               'SpaceX AI1-aligned preset': evaluate(preset('spacex')),
               'Cost-optimised (from SpaceX preset)': evaluate(best)}
    S = {k: summary(r) for k, r in designs.items()}

    rows = [['Constraint screening'] + ['Fail' if r.viol else 'Pass' for r in designs.values()]]
    flags = '\n'.join(f'- **{name}** — {issue}' for name, r in designs.items() for issue in r.viol)
    metrics = [('$ per delivered kW-yr', 'usd_per_kWyr', 0), ('Space ÷ ground', 'ratio', 2), ('IT power per satellite, kW', 'P_IT_kW', 0),
               ('Junction temperature, °C', 'Tj_C', 0), ('Wet mass, kg', 'm_wet_kg', 0), ('kg per kW', 'kg_per_kW', 1),
               ('kW per tonne', 'kW_per_t', 0), ('Solar array, m²', 'A_sa', 0), ('Array W/m² (end of life)', 'q_array', 0),
               ('Radiator, m²', 'A_rad', 0), ('Radiator net W/m²', 'q_rad', 0), ('Radiator m² per kW', 'rad_m2_per_kW', 2),
               ('Span, m', 'span_m', 0), ('HBM temperature, °C', 'T_hbm_C', 0), ('Compute failure rate, %/yr', 'afr', 3),
               ('Average availability over life', 'avail', 3), ('Space NPV, $/kW', 'npv_s', 0), ('Ground NPV, $/kW', 'npv_g', 0)]
    for label, key, d in metrics:
        vals = [S[n][key] * (100 if key == 'afr' else 1) for n in designs]
        rows.append([label] + [fmt(v, 1 if key == 'afr' else d) for v in vals])

    sx = S['SpaceX AI1-aligned preset']
    pub = [[a, b, c.format(sx[k])] for a, b, k, c in PUBLISHED]

    # cost stack figure
    labels, stacks = [], []
    _, g = parts(designs['SpaceX AI1-aligned preset'])
    labels.append('Ground data center'); stacks.append(g)
    for n, r in designs.items():
        labels.append(n); stacks.append(parts(r)[0])
    comp = ['Chips', 'Bus / facility + power', 'Launch', 'Operations']
    cols = [C1, C2, C3, C4]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    for i, (lab, st) in enumerate(zip(labels, stacks)):
        left = 0
        for c, col in zip(comp, cols):
            w = st[c]
            if w > 0:
                ax.barh(i, w - 30 if w > 60 else w, left=left, color=col, height=0.6,
                        label=c if i == 1 else None)
            left += w
        ax.text(left + 150, i, f'${left:,.0f}', va='center', color=INK2, fontsize=9)
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.set_xlabel('$ per delivered kW-yr')
    ax.set_title('Where the cost goes (ground uses the SpaceX preset\'s ground assumptions)')
    ax.legend(ncol=4, loc='lower center', bbox_to_anchor=(0.5, -0.42), fontsize=9)
    ax.set_xlim(0, max(sum(s.values()) for s in stacks) * 1.15)
    save(fig, '02_cost_breakdown.png')

    ground_note = ('Ground ($/kW-yr) is the same in every column because the ground assumptions are the same: '
                   f"${designs['SpaceX AI1-aligned preset'].g_usd_per_kWyr:,.0f}.")
    write_md('02_spacex_vs_baseline.md', f"""
# 02 — SpaceX AI1-aligned preset vs the generic baseline

{flags or 'All three designs pass the implemented screens.'}

Costs for failed designs are diagnostic only. The critical heat flux screen still needs
validation under microgravity forced-flow conditions.

## How well the preset reproduces SpaceX's published AI1 numbers

{md_table(pub, ['Quantity', 'SpaceX (published)', 'Model, SpaceX-aligned preset'])}

The preset uses SpaceX's published values where they exist (150 kW, 600 km, ~250 W/m² silicon cells, a hot
pumped-liquid radiator, GB300-class chips, Starship). Where SpaceX has said nothing (coolant, junction temperature,
HBM limit, margins, costs) it uses our best reading of their choices: Tj 95 °C, HBM limit 105 °C, a single
two-phase R-1234ze(E) loop, 5 % system margin, $0.50/W in-house cells, $200/kg internal launch cost, no
space-qualification premium on the chips, Starlink-style operations. The model matches the power, array output and
span closely, comes out about 6 % short of the 70 kW/t claim (on a peak-power basis), and needs about 18 % more
radiator than SpaceX's original 110 m². At Tj 95 °C the model's net radiator flux is about 1,250 W/m², not 1,400;
reaching 1,400 W/m² needs about Tj 105 °C, which puts HBM at about 108 °C, past even a 105 °C limit. SpaceX's later reported growth to
160–230 m² for a larger satellite is consistent with a flux closer to the model's figure.

## Side by side

{md_table(rows, ['Metric'] + list(designs))}

{ground_note}

![cost breakdown](../figures/02_cost_breakdown.png)

## What the comparison says

* The baseline costs {S['Generic baseline (defaults)']['ratio']:.2f}× ground and the SpaceX-aligned preset costs {sx['ratio']:.2f}× ground under the selected assumptions.
* The hot design (Tj 95 °C) keeps the radiator small, but chips fail at about
  {S['SpaceX AI1-aligned preset']['afr'] * 100:.1f} %/yr. With no repair, average availability over life is
  {S['SpaceX AI1-aligned preset']['avail'] * 100:.0f} %.
* Re-optimising from the SpaceX preset runs the chips cooler (about {S['Cost-optimised (from SpaceX preset)']['Tj_C']:.0f} °C), spends more on radiator
  ({S['Cost-optimised (from SpaceX preset)']['rad_m2_per_kW']:.2f} vs {S['SpaceX AI1-aligned preset']['rad_m2_per_kW']:.2f} m²/kW) and
  lands at about {S['Cost-optimised (from SpaceX preset)']['ratio']:.2f}× ground. With no in-orbit repair, the model prefers keeping chips alive over saving radiator area.
""")
    print('a02 done')


if __name__ == '__main__':
    main()
