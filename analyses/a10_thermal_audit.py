"""Run from repository root with python -m analyses.a10_thermal_audit."""
from pathlib import Path
import CoolProp
from CoolProp.CoolProp import PropsSI
from odc import evaluate, preset, FLUIDS
from odc.model import psat, kutateladze
from odc.study import evaluate_system


def reference(fluid, temperature, sigma=None):
    def prop(key, quality=0):
        return PropsSI(key, 'T', temperature, 'Q', quality, fluid)
    liquid, vapor = prop('D'), prop('D', 1)
    latent = prop('H', 1) - prop('H')
    tension = prop('I') if sigma is None else sigma
    # Equivalent Zuber form with measured-state vapor density instead of ideal gas.
    flux = .131 * latent * (9.81 * tension * (liquid-vapor) * vapor**2)**.25
    return prop('P'), latent, tension, flux


def main():
    r = evaluate(preset('spacex'))
    fl = FLUIDS['r1234ze']
    lines = ['# Thermal audit and coupled fleet study', '',
             f'CoolProp {CoolProp.__version__}. The hot preset applies {r.q_wet/1000:.1f} kW/m² over wetted area.',
             'The comparison holds temperature and geometry fixed and applies the same 0.5 screen and 0.8 operating factor to both estimates.',
             '', '| °C | Model bar | EOS bar | Model limit kW/m² | EOS limit kW/m² |',
             '|---:|---:|---:|---:|---:|']
    for t in (323.15, 333.15, 343.15, r.T_hot):
        p, h, sigma, q = reference('R1234ze(E)', t)
        lines.append(f'| {t-273.15:.2f} | {psat(fl,t)/1e5:.2f} | {p/1e5:.2f} | {kutateladze(fl,t)*.0004:.1f} | {q*.0004:.1f} |')
    lines += ['', f'At the hot point the [independent equation of state](https://coolprop.org/fluid_properties/fluids/R1234ze%28E%29.html) gives latent heat {h/1000:.1f} kJ/kg and surface tension {sigma*1000:.2f} mN/m. The model uses 150 and 6 respectively. Both screens reject this point. This isolates property error at the original operating temperature. It does not refit the heat transfer coefficient or solve for a new coolant temperature.',
              '', '## Same-fluid terrestrial check', '',
              'A [copper microchannel study](https://www.sciencedirect.com/science/article/pii/S0017931021009455) reports maximum R-1234ze(E) footprint CHF of 644.0 and 528.4 W/cm² in geometries F and D. The study reports wall CHF separately. A footprint flux and an enhanced wetted-area flux cannot be compared directly.',
              f'The modeled chip applies {r.q_wet*r.p.wet_area_factor/10000:.1f} W/cm² on its footprint and {r.q_wet/10000:.1f} W/cm² on its enhanced surface. Different channel geometry, saturation temperature, subcooling, mass flux and gravity preclude using either laboratory maximum as an allowable load.',
              '', '## ISS comparison', '',
              'The [ISS FBCE saturated-inlet study, Table 1](https://engineering.purdue.edu/mudawar/files/articles-all/2024/2024-14.pdf#page=8) reports n-perfluorohexane heated-wall CHF. Conversion from W/cm² to kW/m² multiplies by ten.',
              'The table below sweeps inlet pressure at 21 equally spaced values. CoolProp lacks surface tension for this fluid, so the sensitivity uses 5–10 mN/m as an assumed bracket around the [NASA FC-72 proxy](https://ntrs.nasa.gov/api/citations/20150004092/downloads/20150004092.pdf#page=16). The bracket is illustrative, with no statistical coverage implied.',
              '', '| Heating | Tests | Inlet kPa | ISS CHF kW/m² | Raw pool estimate | After 0.5 factor |',
              '|---|---:|---:|---:|---:|---:|']
    for side,n,lo,hi,a,b in [('Single',30,120.4,173.9,7.9,28.6),('Double',45,124.5,200.4,6.1,27.8)]:
        values = []
        for i in range(21):
            temp = PropsSI('T','P',1000*(lo+(hi-lo)*i/20),'Q',0,'n-Perfluorohexane')
            for tension in (.005,.010):
                values.append(reference('n-Perfluorohexane',temp,tension)[3]/1000)
        low, high = min(values), max(values)
        lines.append(f'| {side} | {n} | {lo}–{hi} | {10*a:.0f}–{10*b:.0f} | {low:.1f}–{high:.1f} | {low/2:.1f}–{high/2:.1f} |')
    lines += ['', 'The fixed-gravity expression ignores mass velocity, inlet quality and heated sides. It cannot reproduce the observed spread. These are unpaired ranges, so they cannot establish bias, conservatism or a safety factor. The ISS fluid, pressure, area convention and channel differ from the preset. No ISS threshold is transferred to the spacecraft.',
              '', 'For pointwise validation, obtain matched R-1234ze(E) microgravity runs with pressure, mass flux, inlet quality, channel dimensions, heated perimeter and local wall temperatures. Reserve independent runs for prediction errors and count overpredicted CHF cases. Check the boiling coefficient separately against pre-CHF wall superheat.',
              '', '## Coupled ring study', '',
              'Generic baseline, 64 spacecraft per ring, 1 GB gradient, 1 s compute, 85% utilization, 10% packing reserves. The assumed additional 25 pJ/bit applies continuously to both directions. Each fixed beta represents a separate design case. Cost includes reserve packing. No annual orbit weighting or fleet replacement is applied.',
              '', '| Beta ° | Gbps each way | Terminals | Switch W | Heat kW | Radiator m² | Solar m² | Duty | Useful $/kW-year |',
              '|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for beta in (0,75):
        for rate in (100,1000,4000):
            s = evaluate_system(preset('baseline'), beta_deg=beta, nodes=64, gradient_bytes=1e9,
                size_ring=True, link_Gbps=rate, switch_pJ_bit=25, utilization=.85, mass_growth=.1, volume_growth=.1)
            x = s['spacecraft']
            cost = format(s['reserve_adjusted_usd_per_useful_ref_kWyr'],',.0f') if s['feasible'] else 'Failed screening'
            lines.append(f"| {beta} | {rate} | {x.n_term} | {s['switch_W']} | {x.Q_rej/1000:.2f} | {x.A_rad:.1f} | {x.A_sa:.1f} | {x.duty:.1%} | {cost} |")
    Path('results/10_thermal_audit.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
