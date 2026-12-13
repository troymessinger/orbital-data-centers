"""Separate power satellites ("the grid") feeding generic compute satellites.

Modes:
  onboard   - each compute satellite carries its own solar array (baseline)
  laser     - power satellites: sunlight -> DC -> diode lasers (~808 nm) -> GaAs receivers on the compute satellite
  microwave - power satellites: sunlight -> DC -> 5.8 GHz GaN phased array -> rectenna on the compute satellite
  mirror    - power satellites are thin-film mirrors that put extra suns on the compute satellite's own array
Power satellites last ps_life_yr (15) and are amortised over that life; compute satellites over life_yr.
All cases use SpaceX-aligned inputs and start from the cost optimum of analysis 03."""
import numpy as np
from common import save, write_md, md_table, fmt, load, dump, plt, C1, C2, C3, C4, INK2
from odc import evaluate
from odc.optimize import slsqp_branch, smooth_metric, ALL_KEYS, VAR_BY_KEY

MODES = ['onboard', 'laser', 'microwave', 'mirror']
LABEL = {'onboard': 'Onboard solar', 'laser': 'Laser beaming', 'microwave': 'Microwave beaming', 'mirror': 'Mirror (concentrated sunlight)'}
COL = {'onboard': INK2, 'laser': C1, 'microwave': C2, 'mirror': C3}
BASE_KEYS = [k for k in ALL_KEYS if not VAR_BY_KEY[k].get('int')]
EXTRA = {'onboard': [], 'laser': ['beam_range_km', 'las_D_tx_m'], 'microwave': ['beam_range_km', 'mw_D_tx_m'],
         'mirror': ['beam_range_km', 'mir_conc']}


START = {'mirror': dict(mir_conc=1.8, beam_range_km=0.3), 'microwave': dict(beam_range_km=0.5)}


def opt(x0, mode, **ov):
    base = {**x0, 'power_mode': mode, 'objective': 'cost', **START.get(mode, {}), **ov}
    o = slsqp_branch(base, BASE_KEYS + EXTRA[mode], 'cost', maxiter=100)
    if o['result'].viol:      # retry from a second start if the first landed infeasible
        o2 = slsqp_branch({**base, 'beam_range_km': 0.3, 'mir_conc': 1.5}, BASE_KEYS + EXTRA[mode], 'cost', maxiter=100)
        if not o2['result'].viol:
            o = o2
    if o['result'].viol:      # never return something worse than a feasible starting point
        r0 = evaluate(base)
        if not r0.viol:
            o = dict(result=r0, x=base, evals=o['evals'])
    return o


def parts(r):
    k = r.kWyr
    return {'Chips': r.usd_compute / k, 'Compute-satellite bus': r.usd_bus / k, 'Launch (compute sats)': r.usd_launch / k,
            'Power satellites (share)': (r.usd_power_capex + r.usd_power_ops) / k, 'Operations': r.usd_ops / k}


def main():
    x0 = load('best_design_cost.json')['x']
    # ---------- A + B: optimised designs per mode
    R, X = {}, {}
    for m in MODES:
        o = opt(x0, m)
        R[m], X[m] = o['result'], o['x']
        print(m, round(R[m].usd_per_kWyr), R[m].viol)
    rows = []
    for m in MODES:
        r = R[m]
        ps = r.ps or {}
        rows.append([LABEL[m], fmt(r.usd_per_kWyr), f'{r.space_over_ground:.2f}×', fmt(r.p['P_IT_kW']), fmt(r.p['Tj_max_C']),
                     fmt(r.m_wet), fmt(ps.get('m_kg', 0)), fmt(r.kg_per_kW_system, 1), fmt(r.A_sa),
                     fmt(ps.get('A_ps_array', ps.get('A_mirror', 0))), fmt(ps.get('A_ps_rad', 0)),
                     f"{100 * ps['capture']:.0f} %" if ps else '—',
                     f"{100 * (ps['eta_chain'] if ps else r.q_array / (1361 * r.p['pointing'])):.1f} %",
                     fmt(r.p['beam_range_km'], 1) if ps else '—', '; '.join(r.viol) or '—'])
    chain_rows = []
    for m in ['laser', 'microwave']:
        ps = R[m].ps
        chain_rows.append([LABEL[m], f"{100 * R[m].q_array_sun / (1361 * R[m].p['pointing']):.1f} %", f"{100 * R[m].p['pmad_eff']:.0f} %",
                           f"{100 * ps['eta_tx']:.0f} %", f"{100 * ps['capture']:.0f} %", f"{100 * ps['eta_rx']:.0f} %",
                           f"{100 * ps['eta_dc_dc']:.1f} %", f"{100 * ps['eta_chain']:.1f} %",
                           f"{ps['A_ps_array'] / R[m].p['P_IT_kW']:.1f}", f"{ps['A_ps_rad'] / R[m].p['P_IT_kW']:.2f}"])
    onb_m2 = R['onboard'].A_sa / R['onboard'].p['P_IT_kW']

    # cost stack
    fig, ax = plt.subplots(figsize=(9.5, 3.9))
    comp = ['Chips', 'Compute-satellite bus', 'Launch (compute sats)', 'Power satellites (share)', 'Operations']
    cols = [C1, C2, C3, C4, '#e87ba4']
    for i, m in enumerate(MODES):
        st, left = parts(R[m]), 0
        for c, col in zip(comp, cols):
            w = st[c]
            if w > 1:
                ax.barh(i, w - 25 if w > 60 else w, left=left, color=col, height=0.6, label=c if i == 1 else None)
            left += w
        ax.text(left + 120, i, f'${left:,.0f}', va='center', color=INK2, fontsize=9)
    gr = R['onboard'].g_usd_per_kWyr
    ax.axvline(gr, color=INK2, ls='--', lw=1.2)
    ax.text(gr + 60, len(MODES) - 0.6, f'ground ${gr:,.0f}', color=INK2, fontsize=8.5, ha='left', va='center')
    ax.set_yticks(range(len(MODES)), [LABEL[m] for m in MODES])
    ax.invert_yaxis()
    ax.set_xlim(0, max(sum(parts(R[m]).values()) for m in MODES) * 1.15)
    ax.set_xlabel('$ per delivered kW-yr (each design re-optimised)')
    ax.set_title('Onboard solar vs separate power satellites')
    ax.legend(ncol=3, loc='lower center', bbox_to_anchor=(0.5, -0.55), fontsize=8.5)
    save(fig, '09a_power_modes_cost.png')

    # ---------- C: the grid argument: compute refresh faster than the power infrastructure lasts
    lives = [2, 3, 5, 7]
    life_res = {m: [] for m in MODES}
    for m in MODES:
        x = X[m]
        for L in lives:
            o = opt(x, m, life_yr=L)
            r = o['result']
            life_res[m].append(None if r.viol else r.usd_per_kWyr)
        print('life', m, [round(v) if v else None for v in life_res[m]])
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for m in MODES:
        ax.plot(lives, [v if v else np.nan for v in life_res[m]], marker='o', color=COL[m], label=LABEL[m])
    ax.set_xlabel('Compute-satellite life (chip refresh interval), years; power satellites last 15')
    ax.set_ylabel('Optimised $ per delivered kW-yr')
    ax.set_title('Does a long-lived power grid pay off when chips are refreshed often?')
    ax.legend(fontsize=8.5)
    save(fig, '09b_refresh_interval.png')

    # ---------- D: laser break-even vs DC-to-DC efficiency and power-satellite life (laser design fixed)
    xl = X['laser']
    effs = np.linspace(0.20, 0.80, 13)            # eta_tx * eta_rx
    ps_lives = [10, 15, 25]
    be = {}
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for L, col in zip(ps_lives, [C2, C1, C3]):
        ys = []
        for e in effs:
            s = (e / (xl['las_eta_tx'] * xl['las_eta_rx'])) ** 0.5 if 'las_eta_tx' in xl else (e / (0.45 * 0.55)) ** 0.5
            r = evaluate({**xl, 'ps_life_yr': L, 'las_eta_tx': min(0.95, 0.45 * s), 'las_eta_rx': min(0.95, 0.55 * s)})
            ys.append(r.usd_per_kWyr / R['onboard'].usd_per_kWyr)
        ax.plot(effs * 100, ys, color=col, marker='o', label=f'Power satellites last {L} yr')
        cross = next((effs[i] for i in range(len(ys)) if ys[i] <= 1), None)
        be[L] = cross
    ax.axhline(1, color=INK2, ls='--', lw=1.2)
    ax.axvline(100 * 0.45 * 0.55, color=INK2, ls=':', lw=1.2)
    ax.text(100 * 0.45 * 0.55 + 0.8, ax.get_ylim()[1] * 0.98, 'today ≈ 25 %', color=INK2, fontsize=8.5, va='top')
    ax.set_xlabel('Laser DC-to-DC efficiency (transmitter × receiver), %')
    ax.set_ylabel('Laser-beamed ÷ onboard, $ per kW-yr')
    ax.set_title('How efficient would laser beaming need to be?')
    ax.legend(fontsize=8.5)
    save(fig, '09c_laser_breakeven.png')

    # ---------- E: mirror concentration sweep (mirror design fixed apart from concentration)
    xm = X['mirror']
    concs = np.linspace(1.1, 3.5, 13)
    mt, mc = [], []
    for c in concs:
        r = evaluate({**xm, 'mir_conc': c})
        mt.append(r.rx['T_arr'] - 273.15); mc.append(r.usd_per_kWyr)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4))
    axs[0].plot(concs, mc, marker='o', color=C3)
    axs[0].axhline(R['onboard'].usd_per_kWyr, color=INK2, ls='--', lw=1.2)
    axs[0].text(concs[0], R['onboard'].usd_per_kWyr, ' onboard optimum', va='bottom', color=INK2, fontsize=8.5)
    axs[0].set_xlabel('Suns on the compute satellite array'); axs[0].set_ylabel('$ per delivered kW-yr')
    axs[0].set_title('Mirror mode: cost vs concentration')
    axs[1].plot(concs, mt, marker='o', color=C2)
    axs[1].axhline(xm.get('mir_T_arr_max_C', 120), color=INK2, ls='--', lw=1.2)
    axs[1].text(concs[0], 121, ' assumed cell limit 120 °C', va='bottom', color=INK2, fontsize=8.5)
    axs[1].set_xlabel('Suns on the compute satellite array'); axs[1].set_ylabel('Array temperature, °C')
    axs[1].set_title('Passive arrays get hot fast')
    save(fig, '09d_mirror_concentration.png')

    dump('09_power_beaming.json', dict(designs={m: dict(x={k: v for k, v in X[m].items() if not callable(v)},
                                                         usd=R[m].usd_per_kWyr, ratio=R[m].space_over_ground,
                                                         ps={k: v for k, v in (R[m].ps or {}).items() if not isinstance(v, dict)})
                                                for m in MODES},
                                       refresh=dict(lives=lives, usd=life_res), laser_breakeven=be,
                                       mirror_sweep=dict(conc=list(concs), T_arr=mt, usd=mc)))
    life_rows = [[LABEL[m]] + [fmt(v) if v else 'infeasible' for v in life_res[m]] for m in MODES]
    be_txt = ', '.join(f"{L}-yr power satellites: {'%.0f %%' % (100 * v) if v else 'not reached below 80 %'}" for L, v in be.items())
    rm, rl, rw, ro = R['mirror'], R['laser'], R['microwave'], R['onboard']
    write_md('09_power_beaming.md', f"""
# 09 — Separate power satellites: beaming power to generic compute satellites

The idea: build the power plant once, as long-lived power satellites (15 years), and let compute satellites be
small, generic and refreshed with each chip generation, the way a data center plugs into the grid. Three ways to
deliver the power were added to the model as `power_mode`:

* **laser**: power satellite array → DC → diode lasers (~808 nm, 45 % wall-plug) → GaAs laser power converters
  (55 % system) on the compute satellite. This is the architecture Star Catcher and Aetherflux are pursuing.
* **microwave**: array → DC → 5.8 GHz GaN phased array (65 %) → rectenna (80 %). Long wavelength means big apertures
  and close formation.
* **mirror**: thin-film mirrors (0.2 kg/m²) reflect extra sunlight onto the compute satellite's own, smaller array
  (onto the rear face of bifacial cells; see below). Star Catcher's network similarly delivers concentrated light to
  clients' existing panels.
  No conversion losses, but sunlight diverges at the Sun's 9.3 mrad, so mirrors must fly within about 1 km, and
  the array runs hot under concentration.

The compute satellite's receiver radiates its own conversion loss from both faces (like a solar array does), so the
compute satellite's coolant loop and radiator are unchanged. Power satellites carry arrays, transmitters, a radiator
for transmitter waste heat, apertures and a bus; they are sized for pooled demand (90 % of peak, since not every
client peaks at once) plus 10 % spares, shared by 4 clients, amortised over 15 years, and launched at the same $/kg.
Each design below is re-optimised (SLSQP) including formation range, aperture or concentration.

## Results (SpaceX-aligned inputs, 5-year compute life)

{md_table(rows, ['Mode', '$/kW-yr', 'Space ÷ ground', 'kW/sat', 'Tj °C', 'Compute sat kg', 'Power-sat kg per client', 'System kg/kW', 'Receiver / array m²', 'Power-sat array or mirror m²', 'Power-sat radiator m²', 'Beam capture', 'Sunlight → compute DC', 'Range km', 'Violations'])}

![cost by mode](../figures/09a_power_modes_cost.png)

## Efficiency chain for the electrical beams

{md_table(chain_rows, ['Mode', 'Array (sun → DC)', 'PMAD', 'Transmitter', 'Capture', 'Receiver', 'DC → DC', 'Sunlight → compute DC', 'Power-sat array m²/kW', 'Power-sat radiator m²/kW'])}

Onboard needs {onb_m2:.1f} m² of array per kW. Each conversion in the beam chain turns a large share of its input
into heat that needs its own radiator, so the power satellites need about
{R['microwave'].ps['A_ps_array'] / R['microwave'].p['P_IT_kW'] / onb_m2:.1f}× (microwave) to
{R['laser'].ps['A_ps_array'] / R['laser'].p['P_IT_kW'] / onb_m2:.1f}× (laser) the collecting area of onboard solar,
plus radiators at the cool temperatures diode lasers need. (For the mirror row, "sunlight → compute DC" is for the
reflected light only; direct sunlight on the array converts as onboard.)

## The grid argument: chips refreshed faster than the power plant wears out

Compute-satellite life (chip refresh) varies; power satellites stay at 15 years. Each point is re-optimised.

{md_table(life_rows, ['Mode'] + [f'{L}-yr compute life' for L in lives])}

![refresh](../figures/09b_refresh_interval.png)

## How good would laser beaming have to get?

Laser-beamed cost relative to onboard as the DC-to-DC efficiency improves (transmitter and receiver scaled together),
for three power-satellite lives. Break-even: {be_txt}.

It never quite breaks even, even at 80 % DC-to-DC and 25-year power satellites. Two reasons. The power satellite
carries its own full-size array **plus** transmitters, apertures and radiators, so it duplicates hardware rather than
moving it. And the compute satellite still carries a receiver, replaced with every chip refresh: at an assumed
$2/W for GaAs laser converters, the receiver costs more per watt than the $0.50/W silicon array it replaces. Laser
beaming needs cheap receivers as much as it needs efficiency.

![laser breakeven](../figures/09c_laser_breakeven.png)

## Mirrors: concentration is limited by array temperature

![mirror](../figures/09d_mirror_concentration.png)

## What this says

1. **Beaming electricity loses to onboard solar.** A solar array is already the cheapest, lightest way to turn
   sunlight into DC, and it radiates its own waste heat for free. A laser or microwave link adds two more
   conversions at roughly 45–80 % each, so the power satellites need about 2× (microwave) to 4.5× (laser) the array
   area of onboard solar, plus radiators for the transmitter losses. Laser beaming optimises to ${rl.usd_per_kWyr:,.0f}/kW-yr and microwave to
   ${rw.usd_per_kWyr:,.0f}/kW-yr, against ${ro.usd_per_kWyr:,.0f} for onboard solar.
2. **The grid analogy breaks on efficiency, not on lifetime.** The ground grid works because transmission loses a few
   percent. Here the "transmission" loses half (microwave) to three quarters (laser) of the DC. A 15-year power
   satellite does not pay for that. Refreshing chips faster does help the grid model, as the analogy predicts: laser
   beaming goes from about 26 % more expensive than onboard at a 5-year refresh to about 10 % at 2 years, and
   microwave from 18 % to 4 %. But neither crosses over.
3. **Mirrors are the exception.** Reflecting sunlight has no conversion loss, and a 0.2 kg/m² mirror is far lighter
   and cheaper than an array. Concentrating {rm.p['mir_conc']:.1f} suns onto a smaller compute array optimises to
   ${rm.usd_per_kWyr:,.0f}/kW-yr ({rm.space_over_ground:.2f}× ground vs {ro.space_over_ground:.2f}× onboard). Limits: arrays
   heat up under concentration (cell temperature caps it near 2–3 suns without active cooling), and reflected
   sunlight spreads at 9.3 mrad, so mirrors must fly within about 1 km of the compute satellite.
   Geometry that works: in a dawn-dusk orbit the Sun is roughly normal to the orbit plane. Mirrors fly on the
   anti-Sun side, offset out of the array's shadow, and bounce light almost straight back onto the **rear face of
   bifacial cells** (heterojunction silicon, which SpaceX is tooling up for, is naturally ~90 % bifacial). The model's
   0.85 mirror factor is that bifaciality times a near-normal incidence. Radiation pressure on a 0.2 kg/m² mirror is
   about 3×10⁻⁵ m/s², but it points mostly out of the orbit plane, which in relative orbital motion only shifts the
   mirror's equilibrium position by about 30 m rather than demanding continuous thrust.
4. **Where beaming could still win** is outside this cost model: power on demand for satellites whose load is spiky,
   tiny compute satellites that cannot carry large wings, operation through eclipse from power satellites in
   different orbits, or receivers that are actively cooled at much higher flux. For a steady GW-scale compute
   fleet, generating power where it is used wins.
""")
    print('a09 done')


if __name__ == '__main__':
    main()
