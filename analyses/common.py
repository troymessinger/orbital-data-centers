"""Shared paths, plotting style and helpers for the analysis scripts."""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding='utf-8')   # Windows consoles: allow °C, m², →
except Exception:
    pass
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
RESULTS = os.path.join(ROOT, 'results')
FIGURES = os.path.join(ROOT, 'figures')
os.makedirs(RESULTS, exist_ok=True)
os.makedirs(FIGURES, exist_ok=True)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Categorical slots (validated order): blue, orange, aqua, yellow
C1, C2, C3, C4 = '#2a78d6', '#eb6834', '#1baf7a', '#eda100'
INK, INK2, MUTED, GRID, SURF = '#0b0b0b', '#52514e', '#8a8984', '#e6e5e0', '#fcfcfb'

plt.rcParams.update({
    'figure.facecolor': SURF, 'axes.facecolor': SURF, 'savefig.facecolor': SURF,
    'axes.edgecolor': GRID, 'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2,
    'axes.grid': True, 'grid.color': GRID, 'grid.linewidth': 0.8, 'axes.axisbelow': True,
    'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10, 'axes.titlesize': 12,
    'axes.titleweight': 'bold', 'axes.titlecolor': INK, 'axes.titlelocation': 'left',
    'legend.frameon': False, 'lines.linewidth': 2, 'lines.markersize': 7,
})


def save(fig, name):
    path = os.path.join(FIGURES, name)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def dump(name, obj):
    # Undefined statistics and infinite break-even delays have no JSON number.
    clean = json.loads(json.dumps(obj, default=_json_default), parse_constant=lambda _: None)
    with open(os.path.join(RESULTS, name), 'w') as f:
        json.dump(clean, f, indent=1, allow_nan=False)


def load(name):
    with open(os.path.join(RESULTS, name)) as f:
        return json.load(f)


def _json_default(o):
    try:
        import numpy as np
        if isinstance(o, (np.floating, np.integer)):
            return o.item()
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:
        pass
    if isinstance(o, float) and not math.isfinite(o):
        return str(o)
    return str(o)


def md_table(rows, header):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '|'.join('---' for _ in header) + '|']
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def write_md(name, text):
    with open(os.path.join(RESULTS, name), 'w', encoding='utf-8') as f:
        f.write(text.strip() + '\n')


DESIGN_KEYS_SHOWN = ['P_IT_kW', 'Tj_max_C', 'alt_km', 'n_sa_wings', 'sa_wing_width_m', 'n_rad_wings', 'rad_wing_width_m',
                     'tube_pitch_m', 'tube_ID_mm', 'fin_t_mm', 'boom_D_m', 'bus_voltage_V', 'dT_loop', 'dT_hx', 'hp_lift_K',
                     'fluid', 'loop', 'cp_fluid', 'fin_mat', 'rad_orient']


def fmt(x, d=0):
    if isinstance(x, str):
        return x
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return '—'
    return f'{x:,.{d}f}'


def summary(r):
    """Key outcome metrics of one evaluated design."""
    return dict(usd_per_kWyr=r.usd_per_kWyr, ground_usd_per_kWyr=r.g_usd_per_kWyr, ratio=r.space_over_ground,
                kg_per_kW=r.kg_per_kW, kW_per_t=r.p['P_IT_kW'] / (r.m_wet / 1000), m_wet_kg=r.m_wet,
                A_sa=r.A_sa, A_rad=r.A_rad, q_array=r.q_array, q_rad=r.q_rad_net, rad_m2_per_kW=r.A_rad / r.p['P_IT_kW'],
                T_hbm_C=r.T_hbm - 273.15, dT_jc=r.dT_jc, afr=r.afr_eff, avail=r.avail, npv_s=r.time.npv_s,
                npv_g=r.time.npv_g, viol=list(r.viol), P_IT_kW=r.p['P_IT_kW'], Tj_C=r.p['Tj_max_C'],
                span_m=2 * r.L_sa + 2 + (r.V_enc * r.p['bus_vol_factor']) ** (1 / 3))
