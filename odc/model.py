"""Orbital AI data center: first-principles conceptual model (per satellite + constellation).

Python port of the browser model (model.js v2). SI units internally unless a name says otherwise.
`evaluate(params)` solves the coupled power -> heat -> radiator -> pumps -> power loop to a fixed point
and returns a dict of results (masses, areas, temperatures, costs, schedule economics, constraint
violations). Inputs not given take their value from DEFAULTS; PRESETS holds named input sets.
"""
import math
from .constants import FLUIDS, FIN_MATS, CP_MATS, DEFAULTS, PRESETS, DESIGN_VARS

SIGMA, S0, G0, MU, RE, YR, C = 5.670374e-8, 1361.0, 9.80665, 3.986004418e14, 6371e3, 3.15576e7, 2.998e8
KB_EV, R_GAS, H_PL, Q_EARTH_IR = 8.617333e-5, 8.314, 6.626e-34, 237.0
INF = math.inf


class AttrDict(dict):
    """dict with attribute access, so the physics reads like the equations."""
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


def preset(name, **overrides):
    """Inputs for a named preset ('baseline' or 'spacex') plus any overrides."""
    p = {k: v for k, v in PRESETS[name].items() if k != '_name'}
    p.update(overrides)
    return p


# Thermosphere density, moderate solar activity (approx. NRLMSISE-class means), kg/m^3
RHO_TAB = [(300, 2.4e-11), (400, 3.0e-12), (500, 5.5e-13), (600, 1.3e-13), (700, 3.5e-14), (800, 1.1e-14),
           (900, 4.5e-15), (1000, 2.5e-15), (1200, 1.0e-15), (1500, 4.5e-16)]


def atm_rho(hkm):
    if hkm <= RHO_TAB[0][0]:
        return RHO_TAB[0][1]
    for (h1, r1), (h2, r2) in zip(RHO_TAB[:-1], RHO_TAB[1:]):
        if hkm <= h2:
            return math.exp(math.log(r1) + (math.log(r2) - math.log(r1)) * (hkm - h1) / (h2 - h1))
    return RHO_TAB[-1][1]


def F_vertical(H):
    """View factor, flat plate (normal perpendicular to radial) to Earth; H = r/RE."""
    s = math.sqrt(H * H - 1)
    return (math.atan(1 / s) - s / (H * H)) / math.pi


def F_nadir(H):
    """View factor, nadir-facing flat plate to Earth."""
    return 1 / (H * H)


def psat(fl, T):
    """Clausius-Clapeyron vapour pressure, Pa."""
    return 101325 * math.exp(fl['hcc'] * fl['M'] / R_GAS * (1 / fl['Tb'] - 1 / T))


def kutateladze(fl, T):
    """Zuber/Kutateladze pool-boiling critical heat flux, W/m^2 (unvalidated for orbital flow boiling)."""
    P = psat(fl, T)
    rv = P * fl['M'] / (R_GAS * T)
    sigma = fl.get('sigma') or 0.01
    return 0.131 * fl['hfg'] * math.sqrt(rv) * (sigma * 9.81 * (fl['rho'] - rv)) ** 0.25


def hohmann_dv(r1, r2):
    at = (r1 + r2) / 2
    return abs(math.sqrt(MU / r1) * (math.sqrt(r2 / at) - 1)) + abs(math.sqrt(MU / r2) * (1 - math.sqrt(r1 / at)))


def radiator_area(Q, T_in, T_out, isothermal, qAbs, emit_coef):
    """Radiator area integrated along the coolant temperature drop (single-phase) or isothermal (two-phase)."""
    if isothermal or T_in - T_out < 0.05:
        net = emit_coef * T_in ** 4 - qAbs
        return INF if net <= 0 else Q / net
    n = 120
    dT = (T_in - T_out) / n
    mcp = Q / (T_in - T_out)
    A = 0.0
    for i in range(n):
        T = T_out + (i + 0.5) * dT
        net = emit_coef * T ** 4 - qAbs
        if net <= 0:
            return INF
        A += mcp * dT / net
    return A


def boom_size(m_wing_payload, L, p):
    """Cantilevered deployable wing on booms: size boom wall so the first bending mode >= f_min."""
    if L <= 0:
        return dict(m=0.0, a=0.0, ok=True, f=INF)
    r = p.boom_D_m / 2
    E = p.boom_E_GPa * 1e9
    rho = p.boom_rho
    k = (2 * math.pi * p.f_min_Hz / 3.516) ** 2           # EI = k m' L^4 for a uniform cantilever
    mw = m_wing_payload / L / p.booms_per_wing             # distributed wing mass per boom, kg/m
    a = k * L ** 4 * 2 * rho / (E * r * r)                 # m'_boom = a (m'_wing + m'_boom)
    mb_min = rho * 2 * math.pi * r * p.boom_tmin_mm / 1e3
    ok = a < 0.9
    ae = min(a, 0.9)                                       # beyond a~0.9 the boom cannot carry itself
    mb = max(ae * mw / (1 - ae), mb_min)
    EI = E * math.pi * r ** 3 * (mb / (rho * 2 * math.pi * r))
    f = 3.516 / (2 * math.pi) * math.sqrt(EI / ((mw + mb) * L ** 4))
    return dict(m=mb * L * p.booms_per_wing, a=a, ok=ok, f=f)


def evaluate(pin=None, **kw):
    """Evaluate one satellite design. Returns an AttrDict of results; r['objective'] is the scalar to minimise."""
    p = AttrDict(DEFAULTS)
    if pin:
        p.update(pin)
    p.update(kw)
    advanced = p.get('thermal_v2', False)
    if advanced:
        from .thermal import properties, exchanger, condenser, hardware
        for k,v in dict(zones=4, spares=1, transport='pumped', reserve_W=0).items():
            p.setdefault(k,v)
        if p.hp_lift_K or p.power_mode != 'onboard':
            raise ValueError('Thermal study requires onboard solar and no heat pump')
        if p.zones < 1 or int(p.zones)!=p.zones or p.spares not in (0,1) or p.reserve_W < 0:
            raise ValueError('Invalid thermal controls')
    fl, fm = FLUIDS[p.fluid], FIN_MATS[p.fin_mat]
    cpm = CP_MATS.get(p.cp_mat, CP_MATS['al'])
    twoPhase = p.loop == 'twophase' and fl['hfg'] > 0
    warn, viol = [], []
    a = RE + p.alt_km * 1e3
    H = a / RE
    v = math.sqrt(MU / a)
    period = 2 * math.pi * math.sqrt(a ** 3 / MU)
    life = p.life_yr
    orbits_yr = YR / period

    # --- Eclipse geometry & strategy ---
    if p.ecl_frac_override >= 0:
        f_avg = p.ecl_frac_override; t_max = f_avg * period; cyc_yr = orbits_yr if f_avg > 0 else 0
    elif p.orbit == 'dawndusk':
        f_avg = p.dd_ecl_frac_avg; t_max = p.dd_ecl_max_min * 60; cyc_yr = orbits_yr * p.dd_season_frac
    else:
        f_avg = math.asin(1 / H) / math.pi; t_max = f_avg * period; cyc_yr = orbits_yr
    f_max = min(0.6, t_max / period)
    ride = p.ecl_strategy == 'ride'
    duty = 1 if ride else 1 - f_avg

    # --- Chip physics: leakage & junction chain ---
    Tj = p.Tj_max_C + 273.15
    Tref = p.Tj_ref_C + 273.15
    leak = p.leak_frac_ref * 2 ** ((p.Tj_max_C - p.Tj_ref_C) / p.leak_double_K)
    pw = 1 - p.leak_frac_ref + leak                       # electrical power per unit of work vs reference temperature
    P_IT_ref = p.P_IT_kW * 1e3                            # useful IT power at reference temperature
    P_IT = P_IT_ref * pw                                  # actual electrical draw at design junction temperature
    chipQ = p.chip_TDP_W * pw
    sepInner = p.cp_fluid != 'same' and p.cp_fluid in FLUIDS and (advanced or p.cp_fluid != p.fluid)
    fin_ = FLUIDS[p.cp_fluid] if sepInner else fl
    innerTwo = (p.cp_loop == 'twophase' and fin_['hfg'] > 0) if sepInner else twoPhase
    A_wet = p.die_area_cm2 * 1e-4 * p.wet_area_factor
    q_wet = chipQ / A_wet
    T_cool, h_cp, R_conv, dT_jc = Tj - 20, 0.0, 0.0, 0.0
    inner_key = p.cp_fluid if sepInner else p.fluid
    for _ in range(12 if advanced else 6):
        if advanced:
            temp = max(278.15,min(T_cool,368.15))
            fin_ = properties(inner_key,temp)
            if not innerTwo:
                fin_ = properties(inner_key,temp,fin_['P']+2e5)
        if innerTwo:   # Cooper nucleate boiling (q in W/m^2, M in g/mol)
            pr = min(0.9, max(1e-4, (fin_['P'] if advanced else psat(fin_, T_cool)) / fin_['Pc']))
            h_cp = 55 * pr ** 0.12 * (-math.log10(pr)) ** -0.55 * (fin_['M'] * 1000) ** -0.5 * q_wet ** 0.67
        else:          # laminar developed microchannel flow
            h_cp = p.mc_Nu * fin_['k'] / (p.mc_Dh_mm / 1e3)
        R_conv = 1 / (h_cp * A_wet)
        dT_jc = (p.R_coldplate_KW + R_conv) * chipQ
        T_cool = Tj - dT_jc
    R_cp_total = p.R_coldplate_KW + R_conv
    T_hot = Tj - dT_jc
    T_hbm = T_hot + p.R_hbm_KW * p.hbm_W_per_chip
    runaway = chipQ * leak / pw * math.log(2) / p.leak_double_K * R_cp_total
    dT_hx_eff = max(p.dT_hx, p.hx_min_K) if sepInner else p.dT_hx
    lmtd = 0
    extra_kg = extra_usd = ua = modules = 0
    if advanced:
        if not 278.15 <= T_hot <= 368.15:
            return _infeasible(p,'Chip outlet outside property grid')
        if sepInner and not innerTwo and T_hot-p.dT_cp_K < 278.15:
            return _infeasible(p,'Chip inlet outside property grid')
        if innerTwo and not fin_['sigma']:
            return _infeasible(p,'No surface tension for boiling screen')
        if sepInner:
            dT_hx_eff, cold_end, lmtd = exchanger(0 if innerTwo else p.dT_cp_K,
                0 if twoPhase else p.dT_loop,p.hx_min_K,p.dT_hx)
        else:
            dT_hx_eff = 0
    T_rin = T_hot - dT_hx_eff
    T_rout = T_rin if twoPhase else T_rin - p.dT_loop
    if advanced:
        if not 278.15 <= T_rout <= T_rin <= 368.15:
            return _infeasible(p,'Radiator outside property grid')
        sat = properties(p.fluid,T_rin)
        operating = sat['P'] + (0 if twoPhase else 2e5)
        try:
            fl = sat if twoPhase else properties(p.fluid,(T_rin+T_rout)/2,operating)
        except ValueError as e:
            return _infeasible(p,str(e))
    lift = max(0, p.hp_lift_K)
    T_evap = (T_rin + T_rout) / 2
    T_cond = T_evap + lift
    COP = p.hp_carnot_frac * T_evap / lift if lift > 0 else INF

    # --- Reliability physics ---
    acc = math.exp(p.Ea_eV / KB_EV * (1 / Tref - 1 / Tj))
    lam_ref = -math.log(1 - p.afr_compute)
    dT_cyc = 0 if ride else dT_jc + 10
    lam_cyc = (p.afr_cyc_ref * (cyc_yr / p.cyc_ref_per_yr) * (dT_cyc / p.dT_cyc_ref_K) ** p.cm_exp
               if cyc_yr > 0 and dT_cyc > 0 else 0)
    lam_c = lam_ref * (p.afr_thermal_frac * acc + 1 - p.afr_thermal_frac) + lam_cyc
    afr_eff = 1 - math.exp(-lam_c)

    # --- Compute enclosure, cold plates, shielding (dose-depth) ---
    n_chips = P_IT_ref / p.IT_W_per_chip
    V_enc = p.P_IT_kW / p.power_density_kW_m3
    s_enc = V_enc ** (1 / 3)
    A_enc = 6 * s_enc * s_enc
    m_compute = p.compute_kg_per_kW * p.P_IT_kW
    m_coldplate = n_chips * (p.pkg_side_mm / 1e3) ** 2 * (p.cp_thick_mm / 1e3) * cpm['rho'] * p.cp_solidity * p.cp_manifold_factor
    altF = (p.alt_km / 650) ** p.rad_alt_exp

    def dose_rate(x):
        return altF * (p.dose_e_rad_yr * math.exp(-x / p.lam_e_gcm2) + p.dose_p_rad_yr * math.exp(-x / p.lam_p_gcm2))
    dose_limit = p.tid_tol_krad * 1000 / (p.rdm * life)
    if dose_rate(0) <= dose_limit:
        x_req = 0.0
    elif dose_rate(40) > dose_limit:
        x_req = 40.0
        viol.append('Radiation: TID tolerance cannot be met with < 40 g/cm² shielding')
    else:
        lo, hi = 0.0, 40.0
        for _ in range(50):
            mid = (lo + hi) / 2
            if dose_rate(mid) > dose_limit:
                lo = mid
            else:
                hi = mid
        x_req = hi
    shield_gcm2 = max(p.shield_min_g_cm2, x_req)
    m_shield = shield_gcm2 * 10 * A_enc
    mission_dose = dose_rate(shield_gcm2) * life

    # --- Comms: optical link budget ---
    lam = p.isl_lambda_nm * 1e-9
    Dap = p.isl_aperture_cm / 100
    rng = p.isl_range_km * 1e3
    G = (math.pi * Dap / lam) ** 2
    Lfs = (lam / (4 * math.pi * rng)) ** 2
    P_rx = min(p.isl_tx_W * G * G * Lfs, p.isl_tx_W) * p.isl_optics_eff
    R_link = P_rx / (H_PL * C / lam * p.isl_ppb)
    cap_term = min(R_link, p.isl_channels * p.isl_ch_Gbps * 1e9)
    isl_bps = p.isl_Gbps_per_kW * p.P_IT_kW * 1e9
    n_term = max(p.isl_min_terms, math.ceil(isl_bps / cap_term))
    if p.get('paired_ring'):
        n_term += n_term % 2
    ch_used = min(p.isl_channels, math.ceil(isl_bps / n_term / (p.isl_ch_Gbps * 1e9)))
    m_term = p.isl_kg_fixed + p.isl_kg_per_m2_ap * Dap * Dap
    P_term = p.isl_W_fixed + p.isl_W_per_ch * ch_used + p.isl_tx_W / p.isl_wallplug
    m_comms = n_term * m_term + p.gnd_term_kg
    P_comms = n_term * P_term + p.gnd_term_W

    # --- Battery depth of discharge from cycle life ---
    cycles = max(1, cyc_yr * life)
    DoD = min(p.batt_DoD_max, (p.batt_N_ref / cycles) ** (1 / p.batt_k))

    # --- View factors & absorbed environment flux on the radiator ---
    Fv, Fn = F_vertical(H), F_nadir(H)
    sides = int(p.sides)
    if p.F_earth_override >= 0:
        F_sides = [p.F_earth_override] * sides
    elif p.rad_orient == 'nadir':
        F_sides = [Fn, 0] if sides >= 2 else [Fn]
    else:
        F_sides = [Fv] * sides
    qAbs = sum(p.eps * F * Q_EARTH_IR + p.alpha_s * F * p.albedo * S0 * p.albedo_illum for F in F_sides) \
        + p.alpha_s * S0 * p.sun_cos_on_rad

    # --- Solar array performance with energy-balance temperature ---
    degr = 1 - min(0.99, p.degr_per_yr * altF)
    eol = degr ** life
    S_inc = S0 * p.pointing
    T_arr, eta_op = 330.0, 0.0
    for _ in range(6):
        eta_op = p.eta_cell * (1 + p.tempco_rel * (T_arr - 301.15)) * p.packing
        qin = (p.array_alpha * S_inc - eta_op * S_inc + (p.array_eps_front + p.array_eps_back) * Fv * Q_EARTH_IR
               + p.array_alpha * Fv * p.albedo * S0 * p.albedo_illum)
        T_arr = (qin / ((p.array_eps_front + p.array_eps_back) * SIGMA)) ** 0.25
    q_array = S_inc * eta_op * eol
    q_array_sun, T_arr_sun = q_array, T_arr          # what a directly sunlit array delivers (used by power satellites)

    # --- Power delivery architecture: what the compute satellite's "array" is ---
    pm = p.power_mode
    blanket_kg_m2 = p.blanket_kg_m2
    rx = AttrDict(mode=pm)
    if pm in ('laser', 'microwave'):
        pre = 'las_' if pm == 'laser' else 'mw_'
        eta_rx = p[pre + 'eta_rx']
        # Receiver panel radiates its own conversion loss from both faces (like a solar array does)
        q_env_rx = ((p.array_eps_front + p.array_eps_back) * Fv * Q_EARTH_IR
                    + p.array_alpha * Fv * p.albedo * S0 * p.albedo_illum)
        T_rx = p[pre + 'rx_T_C'] + 273.15
        q_heat_max = (p.array_eps_front + p.array_eps_back) * SIGMA * T_rx ** 4 - q_env_rx
        q_del_thermal = eta_rx / (1 - eta_rx) * q_heat_max
        q_del_flux = eta_rx * p[pre + 'rx_flux_max']
        eol_rx = (1 - min(0.99, p[pre + 'rx_degr_per_yr'] * altF)) ** life
        q_array = min(q_del_thermal, q_del_flux) * eol_rx
        blanket_kg_m2 = p[pre + 'rx_kg_m2']
        rx.update(eta_rx=eta_rx, T_rx=T_rx, q_del_thermal=q_del_thermal, q_del_flux=q_del_flux, eol_rx=eol_rx,
                  limit='thermal' if q_del_thermal < q_del_flux else 'flux', q_inc=q_array / eta_rx / eol_rx)
    elif pm == 'mirror':
        S_mir = S_inc * p.mir_conc
        T_m, eta_m = 330.0, 0.0
        for _ in range(8):
            eta_m = p.eta_cell * (1 + p.tempco_rel * (T_m - 301.15)) * p.packing
            qin = (p.array_alpha * S_mir - eta_m * S_mir + (p.array_eps_front + p.array_eps_back) * Fv * Q_EARTH_IR
                   + p.array_alpha * Fv * p.albedo * S0 * p.albedo_illum)
            T_m = (qin / ((p.array_eps_front + p.array_eps_back) * SIGMA)) ** 0.25
        q_array = S_mir * eta_m * eol
        T_arr, eta_op = T_m, eta_m
        rx.update(T_arr=T_m, eta_arr=eta_m, conc=p.mir_conc)
    elif pm != 'onboard':
        raise ValueError(f'unknown power_mode {pm!r}')

    # --- Coupled fixed point ---
    d = p.tube_ID_mm / 1e3
    t_fin = p.fin_t_mm / 1e3
    P_pump, P_thr, P_adcs, W_hp = 0.01 * P_IT, p.thr_W_min, 100.0, 0.0
    m_dry, dT_film, tw = 20 * p.P_IT_kW, 0.0, 1e-3
    r = None
    for it in range(120):
        previous = (m_dry, tw, dT_film, P_pump, P_thr, P_adcs, W_hp)
        P_house = P_pump + W_hp + P_adcs + p.avionics_W + P_comms + P_thr
        P_loads = P_IT + P_house
        P_bus_in = P_loads / p.pmad_eff
        P_gen = P_bus_in / (1 - p.harness_loss_frac)
        P_ecl = P_loads if ride else P_house
        if advanced:
            P_ecl += p.reserve_W
        P_array = P_gen + (P_ecl / p.pmad_eff) * (f_max / max(1e-6, 1 - f_max)) / p.batt_rt_eff
        A_sa = P_array / q_array

        # Conservatively assign harness dissipation to the managed thermal load.
        Q_cold = P_gen - W_hp - P_thr * p.thr_eff
        Q_rej = Q_cold + W_hp
        W_hp = Q_cold / COP if lift > 0 else 0.0

        # radiator
        T_surf_ref = (T_cond if lift > 0 else (T_rin + T_rout) / 2) - dT_film
        Lf = max(1e-4, (p.tube_pitch_m - d - 2 * tw) / 2)
        mL = math.sqrt(4 * p.eps * SIGMA * T_surf_ref ** 3 / (fm['k'] * t_fin)) * Lf
        eta_fin_raw = math.tanh(mL) / mL
        eta_fin = ((d + 2 * tw) + 2 * Lf * eta_fin_raw) / p.tube_pitch_m
        emit_coef = sides * eta_fin * p.eps * SIGMA
        if lift > 0:
            A_rad = radiator_area(Q_rej, T_cond - dT_film, T_cond - dT_film, True, qAbs, emit_coef)
        else:
            A_rad = radiator_area(Q_rej, T_rin - dT_film, T_rout - dT_film, twoPhase, qAbs, emit_coef)
        if not math.isfinite(m_dry) or m_dry > 1e8:
            return _infeasible(p, 'Coupled mass/power loop diverges: deployables too long to stiffen and to control. '
                                  'Add wings, widen them, or use a smaller satellite.')
        if not math.isfinite(A_rad):
            return _infeasible(p, 'Radiator cannot reject heat: absorbed environment flux exceeds emission at this temperature.')

        # hydraulics
        mdot = Q_cold / (fl['hfg'] * p.x_exit_2ph) if twoPhase else Q_cold / (fl['cp'] * p.dT_loop)
        if sepInner:
            mdot_in = Q_cold / (fin_['hfg'] * p.x_exit_2ph) if innerTwo else Q_cold / (fin_['cp'] * p.dT_cp_K)
        else:
            mdot_in = 0.0
        Vdot = mdot / fl['rho']
        # Passive spreaders replace a fraction of parallel pumped runs.
        coverage = {'pumped':1.,'heat_pipe':.6,'loop_heat_pipe':.4}[p.transport] if advanced else 1.
        L_tube = A_rad * coverage / p.tube_pitch_m
        n_par = max(1, L_tube / p.tube_run_m)
        A_x = math.pi * d * d / 4
        vel = Vdot / n_par / A_x
        Re = fl['rho'] * vel * d / fl['mu']
        Pr = fl['mu'] * fl['cp'] / fl['k']
        f = 64 / max(Re, 1) if Re < 2300 else 0.316 * Re ** -0.25
        dP_rad = (2 if twoPhase else 1) * f * (p.tube_run_m / d) * fl['rho'] * vel * vel / 2
        if advanced:
            extra_kg,extra_usd,ua,modules,spread = hardware(p,Q_rej,lmtd,p.pump_kg_fixed+p.pump_kg_per_kW_heat*Q_cold/1e3)
            if twoPhase:
                dP_rad, h_cond = condenser(fl,vel*fl['rho'],d,p.tube_run_m,p.x_exit_2ph)
        dP_cp = p.dP_coldplate_kPa * 1e3 * (0 if sepInner else 1)
        inner_dp = p.dP_coldplate_kPa*1000*(2 if innerTwo else 1)
        if advanced and innerTwo:
            # Parallel chip channels, all perimeter wetted. Add acceleration
            # pressure loss for evaporation under a homogeneous slip assumption.
            length = p.pkg_side_mm*.001
            dh = p.mc_Dh_mm*.001
            g = (mdot_in if sepInner else mdot)/(n_chips*A_wet*dh/(4*length))
            friction, _ = condenser(fin_,g,dh,length,p.x_exit_2ph)
            inner_dp = (p.dP_coldplate_kPa*1000 + friction +
                        g*g*p.x_exit_2ph*(1/fin_['rv']-1/fin_['rho']))
            if not sepInner:
                dP_cp = inner_dp
        dP_tot = (dP_rad + dP_cp) * 1.3
        P_pump_in = ((mdot_in / fin_['rho']) * inner_dp * 1.3 / p.pump_eff
                     if sepInner else 0.0)
        P_pump = Vdot * dP_tot / p.pump_eff + P_pump_in
        Nu = 4.36 if Re < 2300 else 0.023 * Re ** 0.8 * Pr ** 0.4
        if advanced and not twoPhase and 2300 < Re < 10000:
            Nu = 4.36 + (Nu-4.36)*(Re-2300)/7700
        h_in = p.h_cond_2ph if twoPhase else Nu * fl['k'] / d
        if advanced and twoPhase:
            h_in = h_cond
        q_wall = (Q_rej / A_rad) * p.tube_pitch_m / (math.pi * d * coverage)
        target_film = q_wall / h_in + (spread if advanced else 0)
        dT_film = 0.5 * dT_film + 0.5 * target_film

        # tube wall: pressure containment vs MMOD ballistic limit vs minimum gauge
        T_max_loop = T_cond if lift > 0 else T_rin
        P_op = max(2e5, psat(fl, T_max_loop) * p.press_margin)
        if advanced:
            P_op = max(2e5,(operating+dP_tot)*p.press_margin)
        t_press = p.burst_factor * P_op * (d / 2) / (p.tube_yield_MPa * 1e6)
        A_vuln = L_tube * (d + 2 * tw) * 2
        F_req = -math.log(p.pnp_target) / (A_vuln * life)
        dcrit_cm = 0.1 * (F_req / p.mmod_F1mm) ** (-1 / p.mmod_slope)
        vn_ratio = (p.mmod_v_kms * math.sqrt(0.5)) / 5.1
        t_mmod = 0.01 * 1.8 * 5.24 * dcrit_cm ** (19 / 18) * 95 ** -0.25 * vn_ratio ** (2 / 3) / p.bumper_factor
        tw_new = max(p.tube_min_wall_mm / 1e3, t_press, t_mmod)
        tw_driver = 'MMOD' if tw_new == t_mmod else 'pressure' if tw_new == t_press else 'min gauge'
        tw = 0.5 * tw + 0.5 * tw_new

        # masses: thermal
        vol_rad = A_x * L_tube
        vol_cp = p.coldplate_L_per_kW / 1e3 * p.P_IT_kW
        if sepInner:
            m_fluid = (vol_rad * p.plumbing_factor * fl['rho'] * (0.55 if twoPhase else 1)
                       + vol_cp * p.plumbing_factor * fin_['rho'] * (0.55 if innerTwo else 1))
        else:
            m_fluid = (vol_rad + vol_cp) * p.plumbing_factor * fl['rho'] * (0.55 if twoPhase else 1)
        m_facesheet = 2 * fm['rho'] * t_fin * A_rad
        m_tubes = 2700 * math.pi * (d + tw) * tw / p.tube_pitch_m * A_rad
        m_tubes *= coverage
        panel_options = modules*({'heat_pipe':.12,'loop_heat_pipe':.65}.get(p.get('transport'),0)) if advanced else 0
        m_rad_panel = m_facesheet + m_tubes + p.core_kg_m2 * A_rad + panel_options
        m_rad_hinge = m_rad_panel * p.rad_hinge_frac
        m_pump = p.pump_kg_fixed + p.pump_kg_per_kW_heat * Q_cold / 1e3
        m_hp = W_hp / 1e3 * p.hp_kg_per_kWe
        # power
        m_blanket = A_sa * blanket_kg_m2
        m_pmad = p.pmad_kg_per_kW * P_bus_in / 1e3
        E_batt = max(p.batt_min_kWh * 3.6e6, P_ecl * t_max / (DoD * math.sqrt(p.batt_rt_eff)))
        m_batt = E_batt / 3600 / p.batt_Wh_kg

        # deployables: geometry and stiffness-driven booms
        r0 = s_enc / 2 + 1
        L_sa = A_sa / p.n_sa_wings / p.sa_wing_width_m
        L_rad = A_rad / p.n_rad_wings / p.rad_wing_width_m
        bs = boom_size(m_blanket / p.n_sa_wings, L_sa, p)
        br = boom_size((m_rad_panel + m_rad_hinge + m_fluid * vol_rad / max(1e-9, vol_rad + vol_cp)) / p.n_rad_wings, L_rad, p)
        m_boom_sa, m_boom_rad = bs['m'] * p.n_sa_wings, br['m'] * p.n_rad_wings
        m_sa_mech, m_rad_mech = p.wing_mech_kg * p.n_sa_wings, p.wing_mech_kg * p.n_rad_wings
        m_array = m_blanket + m_boom_sa + m_sa_mech
        m_rad = m_rad_panel + m_rad_hinge + m_boom_rad + m_rad_mech

        # power harness from I^2R budget: m = rho_m rho_e L^2 P / (f V^2)
        rm, re_ = (8960, 1.72e-8) if p.conductor == 'cu' else (2700, 2.82e-8)
        L_rt = 2 * (L_sa + r0 + 2)
        m_pharness = rm * re_ * L_rt * L_rt * P_gen / (p.harness_loss_frac * p.bus_voltage_V ** 2) * p.insulation_factor

        # orbit environment, drag & propulsion
        rho = atm_rho(p.alt_km)
        tilt = math.sin(p.sa_sun_tilt_deg * math.pi / 180)
        A_drag = A_sa * tilt + (A_rad if p.rad_orient == 'ram' else A_rad * 0.035) + s_enc * s_enc
        F_drag = 0.5 * rho * p.rho_mean_factor * v * v * p.Cd * A_drag
        F_drag_peak = F_drag / p.rho_mean_factor * p.rho_peak_factor
        F_srp = S0 / C * 1.3 * A_sa
        dv_drag_yr = F_drag / m_dry * YR
        r_p = RE + p.deorbit_perigee_km * 1e3
        dv_deorbit = math.sqrt(MU / a) * (1 - math.sqrt(2 * r_p / (a + r_p)))
        dv_tot = (dv_drag_yr + p.ca_dv_per_yr) * life + dv_deorbit
        P_thr = max(p.thr_W_min, F_drag_peak * p.isp_s * G0 / (2 * p.thr_eff))
        m_thr = p.thr_kg_fixed + p.thr_kg_per_kW * P_thr / 1e3

        # ADCS: gravity-gradient, solar-pressure and aero torques -> momentum -> wheels & torquers
        def Iw(m, L):
            return m * (L * L / 3 + L * r0 + r0 * r0)
        I_sa = p.n_sa_wings * Iw(m_array / p.n_sa_wings, L_sa)
        I_rad = p.n_rad_wings * Iw(m_rad / p.n_rad_wings, L_rad)
        I_max = max(I_sa, I_rad) + 0.1 * m_dry * s_enc * s_enc
        tau_gg = 1.5 * MU / a ** 3 * I_max * p.gg_sin2theta
        tau_srp = F_srp * p.cp_offset_frac * L_sa
        tau_aero = F_drag_peak * p.cp_offset_frac * max(L_sa, L_rad)
        H_req = p.H_margin * (tau_gg * period / (4 * math.pi) + (tau_srp + tau_aero) * period / 2)
        m_wheels = 4 * max(1, H_req / 2 / p.wheel_Nms_per_kg)
        B = 3.0e-5 * (RE / a) ** 3
        D_mtq = (tau_srp + tau_aero) / (0.5 * B)
        m_mtq = 3 * max(0.5, D_mtq / p.mtq_Am2_per_kg)
        m_adcs = p.adcs_kg_fixed + m_wheels + m_mtq
        P_adcs = p.adcs_W_fixed + 4 * (p.wheel_W_fixed + p.wheel_W_per_Nms * H_req / 2) + 3 * D_mtq * p.mtq_W_per_Am2

        core = {'Compute boards': m_compute, 'Cold plates': m_coldplate, 'Radiation shield': m_shield, 'PMAD': m_pmad,
                'Battery': m_batt, 'Coolant inventory': m_fluid, 'Pumps & accumulators': m_pump, 'Heat pump': m_hp,
                'ADCS': m_adcs, 'Avionics': p.avionics_kg, 'Comms (ISL + ground)': m_comms, 'Propulsion hardware': m_thr}
        if advanced:
            core['Thermal options'] = extra_kg-panel_options
        m_core = sum(core.values())
        sub = dict(core)
        sub.update({'Solar array blanket': m_blanket, 'Array booms & mechanisms': m_boom_sa + m_sa_mech,
                    'Radiator panels': m_rad_panel + m_rad_hinge, 'Radiator booms & mechanisms': m_boom_rad + m_rad_mech,
                    'Core structure': m_core * p.core_struct_frac, 'Power harness': m_pharness})
        m_sub_all = sum(sub.values())
        sub['Signal harness'] = m_sub_all * p.signal_harness_frac
        m_basic = m_sub_all + sub['Signal harness']
        sub['System margin'] = m_basic * p.margin
        m_dry_new = m_basic * (1 + p.margin)
        m_prop = m_dry_new * (math.exp(dv_tot / (p.isp_s * G0)) - 1)
        sub['Propellant'] = m_prop
        sub['Propellant tankage'] = m_prop * p.tank_frac
        m_wet = m_dry_new + m_prop * (1 + p.tank_frac)
        current = (m_dry_new, tw_new, target_film, P_pump, P_thr, P_adcs, W_hp)
        scales = (1.0, 1e-3, 1.0, 1.0, 1.0, 1.0, 1.0)
        residual = max(abs(new - old) / max(abs(new), abs(old), scale)
                       for new, old, scale in zip(current, previous, scales))
        conv = math.isfinite(residual) and residual < 1e-7
        m_dry = m_dry_new
        r = AttrDict(locals_subset(locals()))
        r.update(p=p, sepInner=bool(sepInner), cp_fluid_name=fin_['name'], iters=it + 1,
                 convergence_residual=residual,
                  # Wetted-area enhancement is already in q_wet. This is only a
                  # screening surrogate, not validated microgravity CHF.
                  q_chf=kutateladze(fin_, T_hot) * p.get('chf_screen_factor', 0.5) if innerTwo else INF,
                 A_tot=A_sa + A_rad, panel_kg_m2=m_rad_panel / A_rad, isl_Gbps=isl_bps / 1e9,
                 E_batt_kWh=E_batt / 3.6e6, vol_fluid=(vol_rad + vol_cp) * p.plumbing_factor, q_rad_net=Q_rej / A_rad)
        if conv and it > 3:
            break

    if not conv:
        bad = _infeasible(p, 'Coupled mass/power/thermal loop did not converge')
        bad.update(iters=it + 1, convergence_residual=residual)
        return bad

    # --- Checks / constraints ---
    r.viol, r.warn = viol, warn
    if advanced:
        r.update(UA=ua, lmtd=lmtd, modules=modules, extra_usd=extra_usd,
                 extra_kg=extra_kg, radiator_dp=dP_rad)
        if innerTwo and inner_dp > .25*fin_['P']:
            viol.append('Boiling pressure loss exceeds 25% of saturation pressure')
        if twoPhase and dP_rad > .1*operating:
            viol.append('Condenser pressure drop exceeds 10% of saturation pressure')
        if innerTwo:
            r.q_chf = (.131*fin_['hfg']*math.sqrt(fin_['rv'])*
                (fin_['sigma']*9.81*(fin_['rho']-fin_['rv']))**.25*p.get('chf_screen_factor',.5))
    if r.sepInner:
        fi = FLUIDS[p.cp_fluid]
        if r.T_hot > fi['Tmax']:
            viol.append(f"Cold-plate coolant above {fi['name']} critical/limit temperature")
        if r.T_hot - (0 if r.innerTwo else p.dT_cp_K) < fi['Tmin']:
            viol.append(f"Cold-plate coolant below {fi['name']} freeze/limit")
    if r.cp_fluid_name == FLUIDS['ammonia']['name'] and not p.allow_toxic_in_bay:
        viol.append('Ammonia in the electronics bay (set an intermediate HX with a safe cold-plate fluid, or allow it)')
    if r.T_rout < fl['Tmin']:
        viol.append(f"Coolant below {fl['name']} freeze/limit ({fl['Tmin'] - 273.15:.0f} °C)")
    if (r.T_cond if r.lift > 0 else r.T_rin) > fl['Tmax']:
        viol.append(f"Coolant above {fl['name']} critical/limit temperature")
    if r.T_hbm - 273.15 > p.hbm_max_C:
        viol.append(f"HBM at {r.T_hbm - 273.15:.0f} °C exceeds {p.hbm_max_C} °C limit")
    if r.runaway >= 0.5:
        viol.append('Thermal runaway risk: leakage–temperature loop gain ≥ 0.5')
    if not fin_['cu_ok'] and p.cp_mat == 'cu':
        viol.append(f"{fin_['name']} in copper cold plates: chemically incompatible")
    if fin_ is FLUIDS['ammonia']:
        warn.append('Ammonia in the cold plates puts a toxic, conductive, ~20–35 bar fluid in the electronics bay.')
    if r.innerTwo and r.q_wet > 0.8 * r.q_chf:
        viol.append(f"Cold-plate heat flux {r.q_wet / 1e3:.0f} kW/m² is above 80% of estimated CHF {r.q_chf / 1e3:.0f} kW/m²")
    if not r.bs['ok'] or not r.br['ok']:
        viol.append('Deployable wing too long to reach the minimum structural frequency: widen wings, add wings, or increase boom diameter')
    if p.bus_voltage_V > p.max_array_V:
        viol.append(f"Bus voltage {p.bus_voltage_V} V above {p.max_array_V} V plasma-arcing limit")
    elif p.bus_voltage_V > 160:
        warn.append('Array voltage above 160 V in LEO plasma needs arc mitigation (ISS heritage is 160 V).')
    if fl.get('flam'):
        warn.append(f"{fl['name']} is mildly flammable (ASHRAE {fl['flam']}): ground-handling review applies.")
    if r.vel > 3.5:
        viol.append(f"Tube velocity {r.vel:.1f} m/s > 3.5 m/s (erosion/ΔP)")
    if r.Re < 2300 and not r.twoPhase:
        warn.append('Laminar flow in radiator tubes: large film ΔT.')
    if p.power_mode == 'mirror' and r.rx.T_arr - 273.15 > p.mir_T_arr_max_C:
        viol.append(f"Concentrated array at {r.rx.T_arr - 273.15:.0f} °C exceeds {p.mir_T_arr_max_C} °C")
    if r.A_tot > p.max_area_m2:
        viol.append(f"Deployed area {r.A_tot:.0f} m² > max {p.max_area_m2} m² (stowage)")

    # --- Constellation & launch (mass and fairing volume) ---
    N = math.ceil(p.total_GW * 1e6 / p.P_IT_kW)
    r_park = RE + p.launch_park_km * 1e3
    dv_raise = hohmann_dv(r_park, a) if a > r_park else 0
    payload_eff_t = p.launch_payload_t * math.exp(-dv_raise / (p.upper_isp_s * G0))
    V_stow = extra_kg/500 + r.V_enc * p.bus_vol_factor + r.A_sa * p.sa_stow_m + r.A_rad * p.rad_panel_thick_m * p.stow_pack_factor
    by_mass = math.floor(payload_eff_t * 1000 / r.m_wet)
    by_vol = math.floor(p.fairing_m3 / V_stow)
    sats_per_launch = max(0, min(by_mass, by_vol))
    pack_limit = 'fairing volume' if by_vol < by_mass else 'mass'
    launches = math.ceil(N / sats_per_launch) if sats_per_launch > 0 else INF
    if sats_per_launch == 0:
        viol.append('Satellite does not fit one launch (mass or volume)')
    usd_per_launch = p.launch_usd_kg * p.launch_payload_t * 1000

    # --- Power satellites (beamed / mirror modes): sizing and this compute satellite's share ---
    r.ps = power_sat_share(p, r, life, qAbs_single=(p.eps * Fv * Q_EARTH_IR + p.alpha_s * Fv * p.albedo * S0 * p.albedo_illum))
    if r.ps and (not math.isfinite(r.ps['m_kg']) or not math.isfinite(r.ps['usd_hw'])):
        return _infeasible(p, 'Power satellite sizing is nonfinite')
    if r.ps and r.ps['capture'] < 0.5:
        viol.append(f"Beam capture only {100 * r.ps['capture']:.0f} %: spot larger than the receiver wing")

    # Dedicated power spacecraft: mass-only packing estimate. No stowed geometry
    # is available yet; this is a lower bound on additional launch count.
    N_ps, launches_ps, ps_per_launch = 0, 0, 0
    if r.ps:
        N_ps = math.ceil(N / p.ps_clients)
        mass_ps = r.ps['m_kg'] * p.ps_clients
        ps_per_launch = math.floor(payload_eff_t * 1000 / mass_ps) if mass_ps > 0 else 0
        launches_ps = math.ceil(N_ps / ps_per_launch) if ps_per_launch else INF
        if not ps_per_launch:
            viol.append('Power satellite does not fit one launch by mass')
    launches_total = launches + launches_ps

    # --- Reliability & economics ---
    lb = -math.log(1 - p.afr_bus)
    lt = -math.log(1 - r.afr_eff) + lb if r.afr_eff > 0 else lb
    avail = ((1 - math.exp(-lt * life)) / (lt * life) if lt * life > 1e-9 else 1) * r.duty
    usd_compute = p.P_IT_kW * p.compute_usd_per_kW * (1 + p.space_premium)
    m_noncompute = r.m_dry - r.sub['Compute boards'] - r.sub['Cold plates']
    bus = bus_cost(p, r, fl, fm, N)
    usd_bus = bus['total'] if p.cost_mode == 'bottomup' else m_noncompute * p.bus_usd_kg
    usd_launch = launches * usd_per_launch / N if math.isfinite(launches) else INF
    if advanced and p.cost_mode == 'bottomup':
        usd_bus += extra_usd
    usd_ops = p.ops_usd_sat_yr * life
    usd_power_capex = usd_power_ops = 0.0
    if r.ps:   # share of power-satellite capital, amortised straight-line over the power satellite's longer life
        lf_ps = bus['learning_factor']
        share = min(1.0, life / p.ps_life_yr)
        usd_power_capex = share * (r.ps['usd_hw'] * lf_ps * N_ps * p.ps_clients / N
                                   + launches_ps * usd_per_launch / N)
        usd_power_ops = p.ps_ops_usd_yr * life * N_ps / N
        r.ps.update(share=share, usd_capex_share=usd_power_capex, usd_ops_share=usd_power_ops, learning_factor=lf_ps)
    usd_sat = usd_compute + usd_bus + usd_launch + usd_ops + usd_power_capex + usd_power_ops
    kWyr = p.P_IT_kW * life * avail
    usd_per_kWyr = usd_sat / kWyr
    g_capex = p.P_IT_kW * (p.compute_usd_per_kW + p.gnd_facility_usd_kW * min(1, life / p.gnd_facility_life_yr))
    g_energy = p.P_IT_kW * p.gnd_pue * 8766 * life * p.gnd_usd_kWh
    g_kWyr = p.P_IT_kW * life * p.gnd_avail
    g_usd_per_kWyr = (g_capex + g_energy) / g_kWyr
    kg_cap_per_sat = launches * p.launch_payload_t * 1000 / N if math.isfinite(launches) else INF
    be_launch = (g_usd_per_kWyr * kWyr - (usd_compute + usd_bus + usd_ops)) / kg_cap_per_sat

    r.update(N=N, dv_raise=dv_raise, payload_eff_t=payload_eff_t, V_stow=V_stow, by_mass=by_mass, by_vol=by_vol,
             sats_per_launch=sats_per_launch, pack_limit=pack_limit, launches=launches, avail=avail,
             N_power=N_ps, power_sats_per_launch=ps_per_launch, launches_power=launches_ps,
             launches_total=launches_total,
             usd_compute=usd_compute, usd_bus=usd_bus, usd_launch=usd_launch, usd_ops=usd_ops, usd_sat=usd_sat,
             usd_power_capex=usd_power_capex, usd_power_ops=usd_power_ops,
             kg_per_kW_system=(r.m_wet + (r.ps['m_kg'] if r.ps else 0)) / p.P_IT_kW,
             usd_per_kWyr=usd_per_kWyr, kWyr=kWyr, g_usd_per_kWyr=g_usd_per_kWyr, be_launch=be_launch,
             busCost=bus, bus_usd_per_kg=usd_bus / m_noncompute, m_noncompute=m_noncompute,
             kg_per_kW=r.m_wet / p.P_IT_kW, W_per_kg=r.P_IT_ref / r.m_wet,
             tot_mass_t=N * r.m_wet / 1000, tot_rad_km2=N * r.A_rad / 1e6, tot_sa_km2=N * r.A_sa / 1e6,
             tot_fluid_t=N * r.m_fluid / 1000, tot_chips=N * r.n_chips, tot_prop_t=N * r.m_prop / 1000,
             usd_per_gpu_hr=usd_per_kWyr / 8766 * p.IT_W_per_chip / 1000,
             space_over_ground=usd_per_kWyr / g_usd_per_kWyr)
    r.time = time_econ(p, r)
    r.objective = objective_of(r)
    return r


_KEEP = set('''twoPhase H f_avg f_max t_max duty period v cyc_yr DoD Tj dT_jc T_hot T_hbm T_rin T_rout T_cond lift COP W_hp
dT_film dT_hx_eff innerTwo h_cp R_conv R_cp_total q_wet A_wet mdot_in leak pw runaway acc lam_cyc afr_eff dT_cyc P_IT_ref P_IT
P_house P_loads P_bus_in P_gen P_array P_pump P_thr P_adcs P_comms Q_cold Q_rej T_arr eta_op q_array eol A_sa A_rad qAbs Fv Fn
F_sides eta_fin eta_fin_raw m_facesheet m_tubes tw tw_driver t_press t_mmod P_op dcrit_cm mdot Vdot vel Re dP_tot h_in n_par
L_tube m_fluid n_chips n_term ch_used cap_term R_link m_term P_term V_enc A_enc s_enc shield_gcm2 x_req mission_dose altF L_sa
L_rad bs br m_boom_sa m_boom_rad m_pharness I_max tau_gg tau_srp tau_aero H_req D_mtq m_wheels m_mtq rho A_drag F_drag
F_drag_peak F_srp dv_drag_yr dv_deorbit dv_tot m_prop sub m_dry m_wet conv m_core q_array_sun T_arr_sun rx'''.split())


def locals_subset(loc):
    return {k: loc[k] for k in _KEEP if k in loc}


def _infeasible(p, msg):
    return AttrDict(infeasible=msg, p=p, objective=INF, viol=[msg], warn=[])


def power_sat_share(p, r, life, qAbs_single):
    """Size the power satellites that feed one compute satellite (laser, microwave or mirror mode) and return this
    compute satellite's share of their mass and hardware cost (before learning curve), plus the efficiency chain.
    Returns None in onboard mode."""
    pm = p.power_mode
    if pm == 'onboard':
        return None
    R = p.beam_range_km * 1e3
    w_rx = min(p.sa_wing_width_m, r.L_sa)                  # receiver wing: the beam spot must fit its narrow side
    P_need = r.P_array                                      # DC the compute satellite needs from its receiver/array
    out = dict(mode=pm, P_need=P_need, w_rx=w_rx)
    if pm == 'mirror':
        spot = p.mir_facet_m + 9.3e-3 * R                     # reflected sunlight keeps the Sun's 9.3 mrad divergence
        capture = p.beam_fill * min(1.0, (w_rx / spot) ** 2)
        P_light = (p.mir_conc - 1) * S0 * p.pointing * r.A_sa  # concentrated sunlight the mirrors must put on the array
        A_mir = P_light / (S0 * p.mir_reflect * p.mir_cos * capture)
        m_hw = A_mir * p.mir_kg_m2
        usd_hw = A_mir * p.mir_usd_m2
        m = m_hw * (1 + p.ps_struct_frac)
        usd = (usd_hw + m_hw * p.ps_struct_frac * p.ps_bus_usd_kg) * (1 + p.ait_frac) * (1 + p.cost_reserve)
        eff_sun_to_dc = p.mir_reflect * p.mir_cos * capture * r.rx['eta_arr']
        out.update(spot=spot, capture=capture, A_mirror=A_mir, m_kg=m, usd_hw=usd, eta_chain=eff_sun_to_dc,
                   n_ps_per_client=m / max(1.0, 1000.0), A_ps_array=0.0, A_ps_rad=0.0)
        out['n_ps_per_client'] = 1.0 / p.ps_clients
        return out
    pre = 'las_' if pm == 'laser' else 'mw_'
    lam = p.las_lambda_nm * 1e-9 if pm == 'laser' else C / (p.mw_freq_GHz * 1e9)
    D = p[pre + 'D_tx_m']
    spot = math.hypot(2.44 * lam * R / D, 2 * p.beam_jitter_urad * 1e-6 * R)
    capture = p.beam_fill * min(1.0, (w_rx / spot) ** 2)
    eta_tx, eta_rx = p[pre + 'eta_tx'], r.rx['eta_rx']
    P_beam_in = P_need / eta_rx                             # beam power absorbed by the receiver
    P_dc_tx = P_beam_in / capture / eta_tx                  # DC into the transmitters
    P_inst = P_dc_tx * p.ps_pooling * p.ps_redundancy        # installed share (pooled across clients, plus spares)
    P_gen = P_inst / p.pmad_eff
    A_ps = P_gen / r.q_array_sun
    Q_tx = P_inst * (1 - eta_tx)
    T_tx = p[pre + 'tx_T_C'] + 273.15
    q_rad = 2 * p.ps_rad_eta_fin * p.eps * SIGMA * T_tx ** 4 - 2 * qAbs_single
    A_rad = Q_tx / q_rad if q_rad > 0 else INF
    n_ap = p.n_sa_wings                                     # one beam per receiver wing
    m_ap = n_ap * (p.las_ap_kg_each if pm == 'laser' else p.mw_ap_kg_m2 * math.pi * D * D / 4)
    usd_ap = 0.0 if pm == 'laser' else n_ap * p.mw_ap_usd_m2 * math.pi * D * D / 4
    parts_m = {'array': A_ps * p.blanket_kg_m2 * (1 + p.ps_array_mech_frac), 'pmad': p.pmad_kg_per_kW * P_gen / 1e3,
               'transmitters': p[pre + 'tx_kg_per_kW'] * P_inst / 1e3, 'apertures': m_ap, 'radiator': A_rad * p.ps_rad_kg_m2}
    m_hw = sum(parts_m.values())
    parts_m['structure & bus'] = m_hw * p.ps_struct_frac
    usd_hw = (A_ps * S0 * p.eta_cell * p.packing * p.cell_usd_W + A_ps * p.array_usd_m2 + P_gen * p.pmad_usd_W
              + P_inst * p[pre + 'tx_usd_W'] + usd_ap + A_rad * p.ps_rad_usd_m2 + parts_m['structure & bus'] * p.ps_bus_usd_kg)
    usd_hw *= (1 + p.ait_frac) * (1 + p.cost_reserve)
    chain = (r.q_array_sun / (S0 * p.pointing)) * p.pmad_eff * eta_tx * capture * eta_rx / (p.ps_pooling * p.ps_redundancy)
    out.update(lam=lam, D_tx=D, spot=spot, capture=capture, eta_tx=eta_tx, eta_rx=eta_rx, P_beam_in=P_beam_in,
               P_dc_tx=P_dc_tx, P_inst=P_inst, P_gen=P_gen, A_ps_array=A_ps, Q_tx=Q_tx, A_ps_rad=A_rad, T_tx=T_tx,
               parts_m=parts_m, m_kg=sum(parts_m.values()), usd_hw=usd_hw, eta_chain=chain,
               eta_dc_dc=eta_tx * capture * eta_rx, n_ps_per_client=1.0 / p.ps_clients)
    return out


def time_econ(p, r):
    """Schedule, permitting risk and time-value economics, per kW of useful IT power, from today's decision."""
    rho = math.log(1 + p.wacc)
    L = p.life_yr

    def stream(rate, lam):   # PV at start of operation of a constant rate decaying at hazard lam
        return rate * (1 - math.exp(-(rho + lam) * L)) / (rho + lam)

    def avgDF(T0, D):
        return math.exp(-rho * T0) * (1 - math.exp(-rho * D)) / (rho * D) if D > 1e-6 else math.exp(-rho * T0)

    # ---- Ground ----
    btm, existing = p.gnd_power == 'btm', p.gnd_power == 'existing'
    price = p.gnd_btm_usd_kWh if btm else p.gnd_usd_kWh
    powerLead = 0 if existing else (p.gnd_turbine_months if btm else p.gnd_interconnect_months)
    T_g = max(p.gnd_permit_months + p.gnd_build_months, powerLead) / 12
    D_g = p.gnd_ramp_months / 12
    shareL = (1 - math.exp(-rho * L)) / (1 - math.exp(-rho * max(L, p.gnd_facility_life_yr)))
    capex_fac = (p.gnd_facility_usd_kW + (p.gnd_btm_capex_usd_kW if btm else 0)) * shareL
    energy_yr = p.gnd_pue * 8766 * price
    facDF = math.exp(rho * p.gnd_build_months / 24)
    atPowerG = stream(p.value_usd_kWyr * p.gnd_avail, 0) - stream(energy_yr, 0) - p.compute_usd_per_kW - capex_fac * facDF

    def npvG(T):
        return avgDF(T, D_g) * atPowerG - p.gnd_dev_usd_kW
    Tblk = T_g + p.gnd_block_delay_months / 12
    npv_g = (1 - p.gnd_p_block) * npvG(T_g) + p.gnd_p_block * (npvG(Tblk) - p.gnd_dev_usd_kW)
    T_g_exp = (1 - p.gnd_p_block) * T_g + p.gnd_p_block * Tblk

    def pvCostG(T):
        return avgDF(T, D_g) * (stream(energy_yr, 0) + p.compute_usd_per_kW + capex_fac * facDF) + p.gnd_dev_usd_kW

    def pvKwyrG(T):
        return avgDF(T, D_g) * stream(p.gnd_avail, 0)
    lcoc_g = (((1 - p.gnd_p_block) * pvCostG(T_g) + p.gnd_p_block * (pvCostG(Tblk) + p.gnd_dev_usd_kW))
              / ((1 - p.gnd_p_block) * pvKwyrG(T_g) + p.gnd_p_block * pvKwyrG(Tblk)))
    # ---- Space ----
    P = p.P_IT_kW
    lb = -math.log(1 - p.afr_bus)
    lam = (-math.log(1 - r.afr_eff) if r.afr_eff > 0 else 0) + lb
    capex_s = (r.usd_compute + r.usd_bus + r.usd_launch + r.usd_power_capex) / P
    ops_yr = (p.ops_usd_sat_yr + r.usd_power_ops / L) / P
    T_s = (p.sp_license_months + p.sp_lead_months + p.sp_slip_months) / 12
    D_s = r.launches_total / p.launch_cadence_yr if math.isfinite(r.launches_total) else INF
    atPowerS = stream(p.value_usd_kWyr * r.duty, lam) - stream(ops_yr, 0) - capex_s
    npv_s = avgDF(T_s, D_s) * atPowerS if math.isfinite(D_s) else -INF
    lcoc_s = (capex_s + stream(ops_yr, 0)) / stream(r.duty, lam)

    def ngd(x_months):
        x = x_months / 12
        return (1 - p.gnd_p_block) * npvG(T_g + x) + p.gnd_p_block * (npvG(Tblk + x) - p.gnd_dev_usd_kW)
    # ---- Break-even: extra ground delay that makes ground NPV = space NPV ----
    if atPowerG <= 0:
        be = dict(kind='ground_unprofitable', months=None)
    elif npv_s >= npv_g:
        be = dict(kind='space_wins', months=0.0)
    else:
        def fx(x):
            return (1 - p.gnd_p_block) * npvG(T_g + x) + p.gnd_p_block * (npvG(Tblk + x) - p.gnd_dev_usd_kW) - npv_s
        if fx(40) > 0:
            be = dict(kind='never', months=INF)
        else:
            lo, hi = 0.0, 40.0
            for _ in range(60):
                m = (lo + hi) / 2
                if fx(m) > 0:
                    lo = m
                else:
                    hi = m
            be = dict(kind='delay', months=hi * 12)
    kWhIT_yr = 1e6 * 8766
    co2_g_t = (p.gnd_btm_kgCO2_kWh if btm else p.gnd_grid_kgCO2_kWh) * p.gnd_pue * kWhIT_yr * L / 1000
    launches_per_GW = r.launches_total / p.total_GW if math.isfinite(r.launches_total) else INF
    return AttrDict(T_g=T_g, T_g_exp=T_g_exp, D_g=D_g, T_s=T_s, D_s=D_s, T_s_full=T_s + D_s, T_g_full=T_g_exp + D_g,
                    powerLead=powerLead, price=price, npv_g=npv_g, npv_s=npv_s, lcoc_g=lcoc_g, lcoc_s=lcoc_s,
                    be_delay=be, ngd=ngd, atPowerG=atPowerG, atPowerS=atPowerS,
                    lost_value_per_month=p.value_usd_kWyr * p.gnd_avail / 12,
                    water_m3_yr=p.gnd_wue_L_kWh * kWhIT_yr / 1000, land_acres=p.gnd_land_acres_MW * 1000,
                    co2_g_t=co2_g_t, co2_s_t=launches_per_GW * p.launch_tCO2,
                    deploy_GW_yr=p.total_GW * p.launch_cadence_yr / r.launches_total if r.launches_total else 0.0)


def bus_cost(p, r, fl, fm, N):
    """Bottom-up cost of everything except compute boards & cold plates, each line priced on its physical driver,
    then a Wright learning curve over the fleet."""
    P_BOL_W = r.A_sa * S0 * p.eta_cell * p.packing
    n_panels = math.ceil(r.A_rad / p.panel_area_m2)
    items = [
        ('Solar cells' if p.power_mode in ('onboard', 'mirror') else 'Beam receiver',
         P_BOL_W * p.cell_usd_W if p.power_mode in ('onboard', 'mirror')
         else r.P_array * p['las_rx_usd_W' if p.power_mode == 'laser' else 'mw_rx_usd_W'], 'Power'),
        ('Array blanket & deployment', r.A_sa * p.array_usd_m2 + p.n_sa_wings * p.wing_usd + r.m_boom_sa * p.boom_usd_kg, 'Power'),
        ('PMAD', r.P_bus_in * p.pmad_usd_W, 'Power'),
        ('Power harness', r.m_pharness * p.harness_usd_kg, 'Power'),
        ('Battery', r.E_batt_kWh * p.batt_usd_kWh, 'Power'),
        ('Radiator panel fabrication', r.A_rad * (p.rad_fab_usd_m2 + p.sides * p.coat_usd_m2_side), 'Thermal'),
        ('Radiator fin material', r.m_facesheet * fm['usd_kg'], 'Thermal'),
        ('Radiator tubes & joints', r.L_tube * p.tube_usd_m, 'Thermal'),
        ('Radiator deployment', n_panels * p.panel_hinge_usd + p.n_rad_wings * p.wing_usd + r.m_boom_rad * p.boom_usd_kg, 'Thermal'),
        ('Coolant, pumps & valves', p.pump_usd_fixed + p.pump_usd_per_kW * r.Q_cold / 1e3 + r.m_fluid * fl['usd_kg'], 'Thermal'),
        ('Heat pump', r.W_hp / 1e3 * p.hp_usd_kWe, 'Thermal'),
        ('Radiation shielding', r.sub['Radiation shield'] * p.shield_usd_kg, 'Payload'),
        ('Core structure', r.sub['Core structure'] * p.struct_usd_kg, 'Structure'),
        ('Signal harness', r.sub['Signal harness'] * p.harness_usd_kg, 'Structure'),
        ('ADCS', p.adcs_usd_fixed + p.wheel_usd_per_Nms * r.H_req * 2 + p.mtq_usd_per_Am2 * r.D_mtq * 3, 'GNC'),
        ('Avionics', p.avionics_usd, 'Avionics'),
        ('Comms terminals', r.n_term * (p.isl_usd_fixed + p.isl_usd_per_ch * r.ch_used) + p.gnd_term_usd, 'Comms'),
        ('Propulsion & propellant', p.thr_usd_fixed + p.thr_usd_W * r.P_thr + r.m_prop * p.prop_usd_kg, 'Propulsion'),
    ]
    hw = sum(x[1] for x in items)
    ait = p.ait_usd_fixed + p.ait_frac * hw
    items.append(('Integration & test', ait, 'AI&T'))
    reserve = p.cost_reserve * (hw + ait)
    items.append(('Cost reserve', reserve, 'Margin'))
    b = math.log(min(0.999, p.learning_rate)) / math.log(2)
    lf = (N / p.ref_qty) ** b / (1 + b)
    return dict(items=[dict(k=k, v=v * lf, grp=g) for k, v, g in items], learning_factor=lf,
                total=(hw + ait + reserve) * lf, hw=hw * lf)


def objective_of(r):
    if r.get('infeasible'):
        return INF
    obj = r.p.objective
    if obj == 'npv':   # maximise space NPV per kW (minimise its negative)
        base = -r.time.npv_s
        r.objective_raw = base
        return base + 1e5 * len(r.viol) if r.viol else base
    pen = 1 + 0.5 * len(r.viol)
    base = r.kg_per_kW_system if obj == 'mass' else r.usd_per_kWyr
    r.objective_raw = base
    return base * pen * 10 if r.viol else base


def sensitivity(pin, keys, frac=0.2):
    """One-at-a-time +/- frac perturbation of each input; returns relative change in the raw objective."""
    base_p = dict(DEFAULTS)
    base_p.update(pin or {})

    def raw(q):
        return INF if q.get('infeasible') else q.objective_raw
    r0 = evaluate(base_p)
    base = raw(r0)
    nv0 = len(r0.viol)
    out = []
    for k in keys:
        ql = evaluate(base_p, **{k: base_p[k] * (1 - frac)})
        qh = evaluate(base_p, **{k: base_p[k] * (1 + frac)})
        out.append(dict(key=k, lo=(raw(ql) - base) / abs(base), hi=(raw(qh) - base) / abs(base),
                        new_viol_lo=len(ql.viol) > nv0, new_viol_hi=len(qh.viol) > nv0))
    return out
