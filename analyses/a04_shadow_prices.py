"""Shadow prices: what a small improvement in each technology is worth, in $ per delivered kW-yr and $/yr per GW.

Three views of every improvement:
  1. SpaceX-aligned design, held fixed (hot chips, Tj 95 °C).
  2. Cost-optimised design (analysis 03), held fixed.
  3. Cost-optimised design, re-optimised around the improvement (SLSQP, all continuous variables free, wing counts
     and the discrete branch fixed). The difference between 2 and 3 is what the rest of the satellite does with the
     improvement: e.g. a better cold plate lets the optimizer run the coolant hotter and shrink the radiator.
The smoothed objective (continuous launch packing) is used throughout so integer launch steps do not add noise.
"""
from common import save, write_md, md_table, fmt, load, dump, plt, C1, C2, C3, INK2
from odc import evaluate, preset
from odc.optimize import slsqp_branch, smooth_metric, ALL_KEYS, VAR_BY_KEY

CONT_KEYS = [k for k in ALL_KEYS if not VAR_BY_KEY[k].get('int')]


def cp_minus_1K(p, r):
    """Cold-plate resistance cut that lowers the junction-to-coolant drop by 1 K at this design point."""
    chipQ = p['chip_TDP_W'] * r.pw
    return {'R_coldplate_KW': max(1e-5, p['R_coldplate_KW'] - 1.0 / chipQ)}


PERTURB = [
    ('Cold plate: junction-to-coolant drop −1 K', cp_minus_1K),
    ('Cold plate: junction-to-coolant drop −5 K', lambda p, r: {'R_coldplate_KW': max(1e-5, p['R_coldplate_KW'] - 5.0 / (p['chip_TDP_W'] * r.pw))}),
    ('HBM temperature limit +5 °C', lambda p, r: {'hbm_max_C': p['hbm_max_C'] + 5}),
    ('Chip failure rate −1 point (/yr)', lambda p, r: {'afr_compute': p['afr_compute'] - 0.01}),
    ('Launch −$50/kg', lambda p, r: {'launch_usd_kg': p['launch_usd_kg'] - 50}),
    ('Solar cells −$0.10/W', lambda p, r: {'cell_usd_W': p['cell_usd_W'] - 0.10}),
    ('Solar blanket −0.1 kg/m²', lambda p, r: {'blanket_kg_m2': p['blanket_kg_m2'] - 0.1}),
    ('Radiator panel core −0.1 kg/m²', lambda p, r: {'core_kg_m2': p['core_kg_m2'] - 0.1}),
    ('Radiator emissivity +0.02', lambda p, r: {'eps': p['eps'] + 0.02}),
    ('Compute hardware −$1,000/kW', lambda p, r: {'compute_usd_per_kW': p['compute_usd_per_kW'] - 1000}),
]


def reopt(x):
    o = slsqp_branch({**x, 'objective': 'cost'}, CONT_KEYS, 'cost', maxiter=80)
    return o, smooth_metric(o['result'], 'cost')


def main():
    sx = {**preset('spacex'), 'objective': 'cost'}
    xo = {**load('best_design_cost.json')['x'], 'objective': 'cost'}
    r_sx, r_o = evaluate(sx), evaluate(xo)
    f_sx, f_o = smooth_metric(r_sx, 'cost'), smooth_metric(r_o, 'cost')
    o0, f0 = reopt(xo)                     # reference re-optimisation with nothing changed ...
    o0, f0 = reopt(o0['x'])                # ... repeated, so the reference starts where the perturbed runs start
    x0 = o0['x']
    rows, js, bars = [], [], []
    for label, fn in PERTURB:
        d_sx = smooth_metric(evaluate({**sx, **fn(r_sx.p, r_sx)}), 'cost') - f_sx
        d_o = smooth_metric(evaluate({**xo, **fn(r_o.p, r_o)}), 'cost') - f_o
        r0 = o0['result']
        o1, f1 = reopt({**x0, **fn(r0.p, r0)})
        d_re = f1 - f0
        r1 = o1['result']
        resp = (f"Tj {r0.p['Tj_max_C']:.0f}→{r1.p['Tj_max_C']:.0f} °C, radiator {r0.A_rad / r0.p['P_IT_kW']:.2f}→"
                f"{r1.A_rad / r1.p['P_IT_kW']:.2f} m²/kW")
        rows.append([label, fmt(d_sx), fmt(d_o), fmt(d_re), f"{-d_re:,.1f}", resp])
        js.append(dict(change=label, spacex_fixed=d_sx, optimum_fixed=d_o, optimum_reoptimised=d_re, design_response=resp))
        bars.append((label, d_sx, d_re))
    dump('04_shadow_prices.json', dict(rows=js, multipliers_at_optimum=o0['multipliers'],
                                       reference_usd_per_kWyr=f0, spacex_usd_per_kWyr=f_sx))

    fig, ax = plt.subplots(figsize=(9, 4.8))
    ys = range(len(bars))
    ax.barh([y - 0.2 for y in ys], [-b[1] for b in bars], height=0.38, color=C2, label='SpaceX-aligned design (fixed)')
    ax.barh([y + 0.2 for y in ys], [-b[2] for b in bars], height=0.38, color=C1, label='Cost optimum, re-optimised')
    ax.set_yticks(list(ys), [b[0] for b in bars], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlabel('Saving, $ per delivered kW-yr  (× 1 million = $/yr per GW)')
    ax.set_title('What each improvement is worth')
    ax.legend(fontsize=8.5, loc='lower right')
    save(fig, '04_shadow_prices.png')

    cp1 = js[0]
    write_md('04_shadow_prices.md', f"""
# 04 — Shadow prices: what each improvement is worth

Reference points: SpaceX-aligned preset ${f_sx:,.0f}/kW-yr; cost optimum ${f0:,.0f}/kW-yr (smoothed objective,
continuous launch packing). A saving of $1 per kW-yr is worth **$1 million per year for every GW** of orbital compute.
Negative numbers are savings.

{md_table(rows, ['Improvement', 'Δ$/kW-yr, SpaceX design fixed', 'Δ$/kW-yr, optimum fixed', 'Δ$/kW-yr, optimum re-optimised', 'Saving, $M/yr per GW (re-optimised)', 'How the re-optimised design responds'])}

![shadow prices](../figures/04_shadow_prices.png)

Active constraints at the re-optimised optimum (SLSQP Lagrange multipliers, normalised units):
{', '.join(f'{k} ({v:.3g})' for k, v in o0['multipliers'].items()) or 'none besides variable bounds'}.

## Reading this for a cold-plate business

* One kelvin off the junction-to-coolant drop is worth about **${-cp1['optimum_reoptimised']:,.0f} per kW-yr** at the
  optimum once the satellite is re-optimised around it (${-cp1['spacex_fixed']:,.0f} per kW-yr on SpaceX's hot design held
  fixed). Per GW that is about ${-cp1['optimum_reoptimised']:,.1f} million a year, every year of the fleet's life.
* On the hot design the gain comes from a hotter coolant and smaller radiator at the same junction temperature. On
  the cool optimum the optimizer splits it between a smaller radiator and cooler, longer-lived chips.
* In the same units: launch −$50/kg is worth ${-js[4]['optimum_reoptimised']:,.0f} per kW-yr, so roughly
  {js[4]['optimum_reoptimised'] / cp1['optimum_reoptimised']:.0f} K of cold-plate improvement matches a $50/kg launch-price cut.
  One point off the chip failure rate is worth ${-js[3]['optimum_reoptimised']:,.0f} (${-js[3]['spacex_fixed']:,.0f} on the hot design),
  so anything that keeps chips alive matters more than raw thermal margin.
* The two connect: a better cold plate lets the same radiator run cooler chips, which fail less. On the hot design,
  where Tj is held at 95 °C, the cold plate's value is mostly radiator area; a cold plate that let SpaceX run the
  same radiator with chips 10–15 °C cooler would cut chip failures by roughly 25–30 % in this model (half of failures thermally activated, 0.7 eV).
""")
    print('a04 done')


if __name__ == '__main__':
    main()
