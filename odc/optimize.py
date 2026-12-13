"""Optimizers for the orbital data-center model.

* coordinate_descent  - port of the browser optimizer (shrinking 1-D grids, discrete screening, multi-start).
* slsqp_branch / optimize_slsqp - gradient-based SQP per discrete branch, constraints handled exactly,
                        central finite-difference gradients on a smoothed objective, Lagrange multipliers returned.
* cmaes               - covariance-matrix-adaptation evolution strategy (global, derivative-free).
* nsga2               - multi-objective genetic algorithm (Pareto fronts with constraint domination).

All continuous search happens in a normalised space u in [0,1]^n (log-scaled where the variable is log-scaled).
"""
import math
import time
import numpy as np
from scipy.optimize import minimize
from .constants import DEFAULTS, DESIGN_VARS, FLUIDS, FIN_MATS
from .model import evaluate, INF

VAR_BY_KEY = {v['key']: v for v in DESIGN_VARS}
ALL_KEYS = [v['key'] for v in DESIGN_VARS]
# Extra design variables for the power-delivery architectures (not part of ALL_KEYS, so the onboard analyses are unchanged)
EXTRA_VARS = [
    dict(key='beam_range_km', label='Power-satellite range (km)', lo=0.2, hi=50, log=True),
    dict(key='las_D_tx_m', label='Laser transmit aperture (m)', lo=0.05, hi=1.0, log=True),
    dict(key='mw_D_tx_m', label='Microwave transmit aperture (m)', lo=3, hi=60, log=True),
    dict(key='mir_conc', label='Suns on the compute array', lo=1.1, hi=4.0),
]
VAR_BY_KEY.update({v['key']: v for v in EXTRA_VARS})


# ----------------------------------------------------------------------------- encoding
def encode(p, keys):
    u = []
    for k in keys:
        v = VAR_BY_KEY[k]
        x = min(max(p[k] if k in p else DEFAULTS[k], v['lo']), v['hi'])
        u.append((math.log(x) - math.log(v['lo'])) / (math.log(v['hi']) - math.log(v['lo'])) if v.get('log')
                 else (x - v['lo']) / (v['hi'] - v['lo']))
    return np.array(u)


def decode(u, base, keys, round_int=True):
    p = dict(base)
    for k, t in zip(keys, u):
        v = VAR_BY_KEY[k]
        t = min(max(float(t), 0.0), 1.0)
        x = (math.exp(math.log(v['lo']) + t * (math.log(v['hi']) - math.log(v['lo']))) if v.get('log')
             else v['lo'] + t * (v['hi'] - v['lo']))
        if v.get('int') and round_int:
            x = int(round(x))
        p[k] = x
    return p


# ----------------------------------------------------------------------------- discrete branches
def discrete_set(allow_toxic=False):
    """Same discrete design space as the browser optimizer: radiator fluid x loop type x fin material x
    radiator orientation x cold-plate (inner-loop) fluid."""
    fluid_loops = [dict(fluid=f, loop='single') for f in FLUIDS] + \
                  [dict(fluid=f, loop='twophase') for f in FLUIDS if FLUIDS[f]['hfg'] > 0]
    cp_opts = [dict(cp_fluid='same', cp_loop='twophase'), dict(cp_fluid='r1234ze', cp_loop='twophase'),
               dict(cp_fluid='r1233', cp_loop='twophase'), dict(cp_fluid='water', cp_loop='single')]
    out = []
    for fL in fluid_loops:
        for fin in FIN_MATS:
            for ori in ('ram', 'nadir'):
                for cp in cp_opts:
                    if fL['fluid'] == 'ammonia' and cp['cp_fluid'] == 'same' and not allow_toxic:
                        continue                      # ammonia in the electronics bay: excluded up front
                    out.append({**fL, **cp, 'fin_mat': fin, 'rad_orient': ori, 'cp_mat': 'al'})
    return out


def branch_label(b):
    cp = 'direct' if b.get('cp_fluid', 'same') == 'same' else f"inner {b['cp_fluid']}/{b.get('cp_loop')}"
    return f"{b['fluid']}/{b['loop']}, {b['fin_mat']} fins, {b['rad_orient']}, {cp}"


# ----------------------------------------------------------------------------- constraints & smooth objective
def margins(r):
    """Normalised constraint margins (>= 0 means satisfied). Mirrors the model's violation checks."""
    if r.get('infeasible'):
        return {'feasible_solution': -1.0}
    p = r.p
    fl = FLUIDS[p['fluid']]
    g = {
        'hbm_temp': (p['hbm_max_C'] - (r.T_hbm - 273.15)) / 10,
        'thermal_runaway': (0.5 - r.runaway) / 0.5,
        'boiling_limit': (0.8 * r.q_chf - r.q_wet) / r.q_chf if r.innerTwo and math.isfinite(r.q_chf) else 1.0,
        'solar_boom_stiffness': (0.9 - r.bs['a']) / 0.9,
        'radiator_boom_stiffness': (0.9 - r.br['a']) / 0.9,
        'tube_velocity': (3.5 - r.vel) / 3.5,
        'deployed_area': (p['max_area_m2'] - r.A_tot) / p['max_area_m2'],
        'bus_voltage': (p['max_array_V'] - p['bus_voltage_V']) / p['max_array_V'],
        'coolant_max_temp': (fl['Tmax'] - (r.T_cond if r.lift > 0 else r.T_rin)) / 10,
        'coolant_min_temp': (r.T_rout - fl['Tmin']) / 10,
        'launch_fit': min(r.payload_eff_t * 1000 / r.m_wet, p['fairing_m3'] / r.V_stow) - 1,
    }
    if p.get('power_mode') == 'mirror':
        g['mirror_array_temp'] = (p['mir_T_arr_max_C'] - (r.rx['T_arr'] - 273.15)) / 10
    if r.get('ps'):
        g['beam_capture'] = (r.ps['capture'] - 0.5) / 0.5
    fi = FLUIDS[p['cp_fluid']] if r.sepInner else fl
    g['compatible_coldplate'] = 1.0 if (fi['cu_ok'] or p['cp_mat'] != 'cu') else -1.0
    g['safe_coolant'] = 1.0 if (fi is not FLUIDS['ammonia'] or p['allow_toxic_in_bay']) else -1.0
    if r.get('ps'):
        g['power_launch_fit'] = r.payload_eff_t * 1000 / (r.ps['m_kg'] * p['ps_clients']) - 1
    if r.sepInner:
        g['inner_max_temp'] = (fi['Tmax'] - r.T_hot) / 10
        g['inner_min_temp'] = (r.T_hot - (0 if r.innerTwo else p['dT_cp_K']) - fi['Tmin']) / 10
    return g


def smooth_metric(r, objective):
    """Objective with the integer launch count relaxed (continuous satellites per launch), for gradient methods."""
    if r.get('infeasible'):
        return 1e9
    if objective == 'mass':
        return r.kg_per_kW_system
    if objective == 'npv':
        return -r.time.npv_s
    p = r.p
    spl = min(r.payload_eff_t * 1000 / r.m_wet, p['fairing_m3'] / r.V_stow)
    usd_launch = p['launch_usd_kg'] * p['launch_payload_t'] * 1000 / max(spl, 1e-3)
    return (r.usd_compute + r.usd_bus + usd_launch + r.usd_ops
            + r.usd_power_capex + r.usd_power_ops) / r.kWyr


def is_feasible(r):
    return not r.get('infeasible') and len(r.viol) == 0


# ----------------------------------------------------------------------------- 1. coordinate descent (browser optimizer)
def _grid(v, lo, hi, n):
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(math.exp(math.log(lo) + t * (math.log(hi) - math.log(lo))) if v.get('log') else lo + t * (hi - lo))
    if v.get('int'):
        out = sorted(set(int(round(x)) for x in out))
    return out


def coordinate_descent(pin, keys=None, discrete=True, restarts=4, seed=7):
    """Port of the browser optimizer. Returns dict(x, f, evals, result, seconds)."""
    t0 = time.time()
    keys = keys or ALL_KEYS
    vars_ = [VAR_BY_KEY[k] for k in keys]
    count = [0]

    def f_of(x):
        count[0] += 1
        return evaluate(x).objective

    def descend(x0, sweeps, n):
        x, f = x0, f_of(x0)
        span = {v['key']: [v['lo'], v['hi']] for v in vars_}
        for _ in range(sweeps):
            for v in vars_:
                lo, hi = span[v['key']]
                for val in _grid(v, lo, hi, n):
                    y = {**x, v['key']: val}
                    fy = f_of(y)
                    if fy < f:
                        f, x = fy, y
                c = x[v['key']]
                if v.get('int'):
                    span[v['key']] = [max(v['lo'], c - 2), min(v['hi'], c + 2)]
                elif v.get('log'):
                    w = math.sqrt(hi / lo) ** 0.5
                    span[v['key']] = [max(v['lo'], c / w), min(v['hi'], c * w)]
                else:
                    w = (hi - lo) / 4
                    span[v['key']] = [max(v['lo'], c - w), min(v['hi'], c + w)]
        return x, f

    base = {**DEFAULTS, **pin}
    if not discrete:
        x, f = descend(base, 4, 21)
    else:
        screened = sorted((descend({**base, **d}, 1, 9) for d in discrete_set(base.get('allow_toxic_in_bay', False))),
                          key=lambda o: o[1])[:4]
        x, f = None, INF
        for sx, _ in screened:
            xx, ff = descend(sx, 3, 17)
            if ff < f:
                x, f = xx, ff
        rs = seed
        for _ in range(restarts):
            x0 = dict(x)
            for v in vars_:
                rs = (rs * 16807) % 2147483647
                t = rs / 2147483647
                val = (math.exp(math.log(v['lo']) + t * (math.log(v['hi']) - math.log(v['lo']))) if v.get('log')
                       else v['lo'] + t * (v['hi'] - v['lo']))
                x0[v['key']] = int(round(val)) if v.get('int') else val
            xx, ff = descend(x0, 3, 17)
            if ff < f:
                x, f = xx, ff
    return dict(x=x, f=f, evals=count[0], result=evaluate(x), seconds=time.time() - t0, method='coordinate descent')


# ----------------------------------------------------------------------------- 2. SQP per branch
class _Problem:
    """Caches one model evaluation per design point and supplies objective, constraints and central-difference
    gradients (step h in normalised space; large enough to step over the fixed-point solver's 1e-7 noise)."""

    def __init__(self, base, keys, objective, h=1e-3, round_int=False):
        self.base, self.keys, self.obj, self.h, self.round_int = base, keys, objective, h, round_int
        self.cache, self.evals = {}, 0
        self.ckeys = ['hbm_temp', 'thermal_runaway', 'boiling_limit', 'solar_boom_stiffness',
                      'radiator_boom_stiffness', 'tube_velocity', 'deployed_area', 'bus_voltage',
                      'coolant_max_temp', 'coolant_min_temp', 'launch_fit',
                      'compatible_coldplate', 'safe_coolant']
        if base.get('power_mode', 'onboard') != 'onboard':
            self.ckeys += ['beam_capture', 'power_launch_fit']
        if base.get('power_mode') == 'mirror':
            self.ckeys += ['mirror_array_temp']
        if base.get('cp_fluid', 'same') != 'same' and base.get('cp_fluid') != base.get('fluid'):
            self.ckeys += ['inner_max_temp', 'inner_min_temp']
        self.evals += 1

    def _eval(self, u):
        key = tuple(np.round(u, 12))
        if key not in self.cache:
            r = evaluate(decode(u, self.base, self.keys, self.round_int))
            self.evals += 1
            m = margins(r)
            g = np.array([m.get(k, -1.0) for k in self.ckeys])
            # An unpackable power satellite can make launch cost infinite.
            # Keep invalid trials outside the feasible set and gradients finite.
            score = smooth_metric(r, self.obj)
            if not np.isfinite(score):
                score = 1e9
                g = np.minimum(g, -1.0)
            self.cache[key] = (score, np.nan_to_num(g, nan=-1., neginf=-1., posinf=1.))
            if len(self.cache) > 20000:
                self.cache.clear()
        return self.cache[key]

    def f(self, u):
        return self._eval(u)[0]

    def g(self, u):
        return self._eval(u)[1]

    def _fd(self, u, idx):
        n = len(u)
        out = []
        for i in range(n):
            hp = min(self.h, 1 - u[i]); hm = min(self.h, u[i])
            if hp + hm < 1e-9:
                out.append(np.zeros_like(np.asarray(self._eval(u)[idx], float))); continue
            up, um = u.copy(), u.copy()
            up[i] += hp; um[i] -= hm
            out.append((np.asarray(self._eval(up)[idx], float) - np.asarray(self._eval(um)[idx], float)) / (hp + hm))
        return np.array(out).T

    def df(self, u):
        return self._fd(u, 0)

    def dg(self, u):
        return self._fd(u, 1)


def slsqp_branch(base, keys=None, objective='cost', u0=None, maxiter=60, h=1e-3, polish_ints=True):
    """SLSQP on one discrete branch. Integer variables are relaxed, then rounded and re-polished."""
    keys = keys or ALL_KEYS
    prob = _Problem(base, keys, objective, h)
    u0 = encode(base, keys) if u0 is None else u0
    # scale the objective to O(1) so SLSQP's tolerances are meaningful
    f0 = abs(prob.f(u0)) or 1.0
    res = minimize(lambda u: prob.f(u) / f0, u0, jac=lambda u: prob.df(u) / f0, method='SLSQP',
                   bounds=[(0, 1)] * len(keys),
                   constraints=[dict(type='ineq', fun=prob.g, jac=prob.dg)],
                   options=dict(maxiter=maxiter, ftol=1e-7))
    evals = prob.evals
    x = decode(res.x, base, keys, round_int=False)
    # integer variables: try the rounding neighbours, re-polish continuous variables with the integers fixed
    int_keys = [k for k in keys if VAR_BY_KEY[k].get('int')]
    best = None
    if int_keys and polish_ints:
        cont = [k for k in keys if k not in int_keys]
        combos = [{}]
        for k in int_keys:
            combos = [{**c, k: n} for c in combos for n in sorted({math.floor(x[k]), math.ceil(x[k])})
                      if VAR_BY_KEY[k]['lo'] <= n <= VAR_BY_KEY[k]['hi']]
        for c in combos:
            b2 = {**x, **c}
            pr2 = _Problem(b2, cont, objective, h)
            u2 = encode(b2, cont)
            f2 = abs(pr2.f(u2)) or 1.0
            r2 = minimize(lambda u: pr2.f(u) / f2, u2, jac=lambda u: pr2.df(u) / f2, method='SLSQP',
                          bounds=[(0, 1)] * len(cont), constraints=[dict(type='ineq', fun=pr2.g, jac=pr2.dg)],
                          options=dict(maxiter=maxiter, ftol=1e-7))
            evals += pr2.evals
            xx = decode(r2.x, b2, cont)
            rr = evaluate(xx)
            score = rr.objective
            if best is None or score < best[1]:
                best = (xx, score, r2, pr2, cont)
        x, _, res, prob, keys = best
    r = evaluate(x)
    mult = getattr(res, 'multipliers', None)
    return dict(x=x, f=r.objective, result=r, evals=evals, success=bool(res.success and is_feasible(r)), message=res.message,
                multipliers=_named_multipliers(prob, mult), keys=keys)


def _named_multipliers(prob, mult):
    """Map SLSQP's Lagrange multipliers onto constraint names (only active ones are non-zero).
    Units: change in the normalised objective per unit of normalised constraint margin."""
    if mult is None:
        return {}
    lam = np.asarray(mult.get('ineq', [])) if isinstance(mult, dict) else np.asarray(mult)
    return {k: float(l) for k, l in zip(prob.ckeys, lam) if abs(l) > 1e-6}


def optimize_slsqp(pin, keys=None, objective='cost', n_screen_iter=10, top=6, starts=3, seed=0, verbose=False):
    """Enumerate discrete branches; short SQP screen on each; full multi-start SQP on the best few."""
    t0 = time.time()
    keys = keys or ALL_KEYS
    base = {**DEFAULTS, **pin, 'objective': objective}
    evals = 0
    screened = []
    for b in discrete_set(base.get('allow_toxic_in_bay', False)):
        o = slsqp_branch({**base, **b}, keys, objective, maxiter=n_screen_iter, polish_ints=False)
        evals += o['evals']
        screened.append((o['f'], b, o))
    screened.sort(key=lambda t: t[0])
    rng = np.random.default_rng(seed)
    best = None
    for f, b, o in screened[:top]:
        starts_u = [encode(o['x'], keys)] + [rng.uniform(0.1, 0.9, len(keys)) for _ in range(starts - 1)]
        for u0 in starts_u:
            oo = slsqp_branch({**base, **b}, keys, objective, u0=u0)
            evals += oo['evals']
            if best is None or oo['f'] < best['f']:
                best = {**oo, 'branch': b}
        if verbose:
            print(f"  {branch_label(b):60s} best so far {best['f']:.1f}")
    best.update(evals=evals, seconds=time.time() - t0, method='SLSQP per branch',
                screen=[(f, branch_label(b)) for f, b, _ in screened[:12]])
    return best


# ----------------------------------------------------------------------------- 3. CMA-ES
def cmaes(base, keys=None, objective='cost', sigma0=0.25, popsize=None, max_evals=6000, seed=0, u0=None):
    """(mu/mu_w, lambda)-CMA-ES in normalised space on the model's own penalised objective.
    Out-of-box samples are clipped for evaluation and penalised by their squared distance."""
    t0 = time.time()
    keys = keys or ALL_KEYS
    base = {**DEFAULTS, **base, 'objective': objective}
    n = len(keys)
    rng = np.random.default_rng(seed)
    lam = popsize or 4 + int(3 * math.log(n))
    mu = lam // 2
    w = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1)); w /= w.sum()
    mueff = 1 / np.sum(w ** 2)
    cc = (4 + mueff / n) / (n + 4 + 2 * mueff / n)
    cs = (mueff + 2) / (n + mueff + 5)
    c1 = 2 / ((n + 1.3) ** 2 + mueff)
    cmu = min(1 - c1, 2 * (mueff - 2 + 1 / mueff) / ((n + 2) ** 2 + mueff))
    damps = 1 + 2 * max(0, math.sqrt((mueff - 1) / (n + 1)) - 1) + cs
    chiN = math.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n))
    m = encode(base, keys) if u0 is None else np.array(u0, float)
    sigma, pc, ps, Cm = sigma0, np.zeros(n), np.zeros(n), np.eye(n)
    B, D = np.eye(n), np.ones(n)
    evals, best, hist, eigen_at = 0, (INF, None), [], 0

    def fit(u):
        uc = np.clip(u, 0, 1)
        r = evaluate(decode(uc, base, keys))
        return r.objective * (1 + 10 * float(np.sum((u - uc) ** 2))), uc

    while evals < max_evals:
        z = rng.standard_normal((lam, n))
        y = z @ (B * D).T
        X = m + sigma * y
        fs = []
        for x in X:
            fv, uc = fit(x)
            fs.append(fv)
            if fv < best[0]:
                best = (fv, uc)
        evals += lam
        idx = np.argsort(fs)
        hist.append((evals, best[0]))
        y_sel = y[idx[:mu]]
        m_old = m
        m = m + sigma * (w @ y_sel)
        C_isqrt = B @ np.diag(1 / D) @ B.T
        ps = (1 - cs) * ps + math.sqrt(cs * (2 - cs) * mueff) * (C_isqrt @ ((m - m_old) / sigma))
        hsig = np.linalg.norm(ps) / math.sqrt(1 - (1 - cs) ** (2 * evals / lam)) / chiN < 1.4 + 2 / (n + 1)
        pc = (1 - cc) * pc + hsig * math.sqrt(cc * (2 - cc) * mueff) * ((m - m_old) / sigma)
        Cm = ((1 - c1 - cmu) * Cm + c1 * (np.outer(pc, pc) + (not hsig) * cc * (2 - cc) * Cm)
              + cmu * (y_sel.T * w) @ y_sel)
        sigma *= math.exp((cs / damps) * (np.linalg.norm(ps) / chiN - 1))
        if evals - eigen_at > lam / (c1 + cmu) / n / 10:
            eigen_at = evals
            Cm = np.triu(Cm) + np.triu(Cm, 1).T
            Dsq, B = np.linalg.eigh(Cm)
            D = np.sqrt(np.maximum(Dsq, 1e-20))
        if sigma * D.max() < 1e-6:
            break
    x = decode(best[1], base, keys)
    r = evaluate(x)
    return dict(x=x, f=r.objective, result=r, evals=evals, seconds=time.time() - t0, history=hist, method='CMA-ES')


# ----------------------------------------------------------------------------- 4. NSGA-II
def nsga2(base, objectives, keys=None, pop=100, gens=80, seed=0, seeds_u=()):
    """Multi-objective NSGA-II with constraint domination (feasible beats infeasible; infeasible ranked by total
    violation). `objectives` is a list of functions r -> value to minimise. Returns the final population."""
    t0 = time.time()
    keys = keys or ALL_KEYS
    base = {**DEFAULTS, **base}
    n, rng = len(keys), np.random.default_rng(seed)

    def ev(u):
        r = evaluate(decode(u, base, keys))
        if r.get('infeasible'):
            return np.full(len(objectives), 1e12), 1e6, r
        m = margins(r)
        cv = sum(max(0.0, -g) for g in m.values()) + (0.0 if not r.viol else 0.01 * len(r.viol))
        return np.array([fn(r) for fn in objectives], float), cv, r

    U = rng.uniform(0, 1, (pop, n))
    for i, s in enumerate(seeds_u):
        U[i] = s
    F, CV, R = zip(*[ev(u) for u in U])
    F, CV, R = np.array(F), np.array(CV), list(R)

    def dominates(i, j, F, CV):
        if CV[i] == 0 and CV[j] > 0:
            return True
        if CV[i] > 0 and CV[j] > 0:
            return CV[i] < CV[j]
        if CV[i] > 0:
            return False
        return np.all(F[i] <= F[j]) and np.any(F[i] < F[j])

    def sort_fronts(F, CV):
        N = len(F)
        S = [[] for _ in range(N)]; nd = np.zeros(N, int); fronts = [[]]
        for i in range(N):
            for j in range(N):
                if i != j:
                    if dominates(i, j, F, CV):
                        S[i].append(j)
                    elif dominates(j, i, F, CV):
                        nd[i] += 1
            if nd[i] == 0:
                fronts[0].append(i)
        k = 0
        while fronts[k]:
            nxt = []
            for i in fronts[k]:
                for j in S[i]:
                    nd[j] -= 1
                    if nd[j] == 0:
                        nxt.append(j)
            k += 1; fronts.append(nxt)
        return fronts[:-1]

    def crowding(F, idx):
        d = np.zeros(len(idx))
        if len(idx) <= 2:
            return np.full(len(idx), INF)
        sub = F[idx]
        for m in range(F.shape[1]):
            o = np.argsort(sub[:, m]); rngm = sub[o[-1], m] - sub[o[0], m] or 1.0
            d[o[0]] = d[o[-1]] = INF
            d[o[1:-1]] += (sub[o[2:], m] - sub[o[:-2], m]) / rngm
        return d

    def rank_crowd(F, CV):
        rank = np.zeros(len(F), int); crowd = np.zeros(len(F))
        for k, fr in enumerate(sort_fronts(F, CV)):
            rank[fr] = k; crowd[fr] = crowding(F, fr)
        return rank, crowd

    rank, crowd = rank_crowd(F, CV)
    eta_c, eta_m = 15.0, 20.0
    for g in range(gens):
        kids = []
        while len(kids) < pop:
            a, b = rng.integers(0, pop, 2); p1 = a if (rank[a], -crowd[a]) < (rank[b], -crowd[b]) else b
            a, b = rng.integers(0, pop, 2); p2 = a if (rank[a], -crowd[a]) < (rank[b], -crowd[b]) else b
            c1, c2 = U[p1].copy(), U[p2].copy()
            for i in range(n):          # simulated binary crossover
                if rng.random() < 0.9:
                    mu_ = rng.random()
                    beta = (2 * mu_) ** (1 / (eta_c + 1)) if mu_ <= 0.5 else (1 / (2 * (1 - mu_))) ** (1 / (eta_c + 1))
                    x1, x2 = c1[i], c2[i]
                    c1[i] = 0.5 * ((1 + beta) * x1 + (1 - beta) * x2); c2[i] = 0.5 * ((1 - beta) * x1 + (1 + beta) * x2)
            for c in (c1, c2):          # polynomial mutation
                for i in range(n):
                    if rng.random() < 1 / n:
                        mu_ = rng.random()
                        dlt = (2 * mu_) ** (1 / (eta_m + 1)) - 1 if mu_ < 0.5 else 1 - (2 * (1 - mu_)) ** (1 / (eta_m + 1))
                        c[i] += dlt
                kids.append(np.clip(c, 0, 1))
        Kf, Kc, Kr = zip(*[ev(u) for u in kids[:pop]])
        U = np.vstack([U, np.array(kids[:pop])]); F = np.vstack([F, np.array(Kf)]); CV = np.concatenate([CV, Kc])
        R = R + list(Kr)
        rank, crowd = rank_crowd(F, CV)
        keep = np.lexsort((-crowd, rank))[:pop]
        U, F, CV = U[keep], F[keep], CV[keep]; R = [R[i] for i in keep]
        rank, crowd = rank[keep], crowd[keep]
    front = [i for i in range(len(F)) if rank[i] == 0 and CV[i] == 0]
    return dict(U=U, F=F, CV=CV, R=R, front=front, evals=pop * (gens + 1), seconds=time.time() - t0, keys=keys)
