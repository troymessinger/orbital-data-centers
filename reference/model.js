// Orbital AI data center: first-principles conceptual model (per-satellite + constellation), v2
// SI internally unless the name says otherwise. Works in browser and node.
(function (root) {
'use strict';
const SIGMA = 5.670374e-8, S0 = 1361, G0 = 9.80665, MU = 3.986004418e14, RE = 6371e3, YR = 3.15576e7, C = 2.998e8;
const KB_EV = 8.617333e-5, R_GAS = 8.314, H_PL = 6.626e-34, Q_EARTH_IR = 237;

// Working fluids. Liquid properties near operating temperature (approximate); Tb, M for Clausius–Clapeyron vapour pressure.
const FLUIDS = {
  ammonia: { name: 'Ammonia (NH3)', rho: 600, cp: 4750, hfg: 1.10e6, hcc: 1.37e6, mu: 1.3e-4, k: 0.47, Tmin: 200, Tmax: 395, Tb: 239.8, M: 0.01703, cu_ok: false, usd_kg: 3 , Pc: 113.3e5 , sigma: 0.016 },
  water:   { name: 'Water', rho: 985, cp: 4180, hfg: 2.35e6, hcc: 2.26e6, mu: 5.0e-4, k: 0.64, Tmin: 278, Tmax: 420, Tb: 373.1, M: 0.01802, cu_ok: true, usd_kg: 1 , Pc: 220.6e5 , sigma: 0.066 },
  pgw:     { name: 'Propylene glycol / water 50%', rho: 1030, cp: 3600, hfg: 0, hcc: 2.26e6, mu: 2.5e-3, k: 0.38, Tmin: 240, Tmax: 390, Tb: 379, M: 0.01802, cu_ok: true, usd_kg: 5 , Pc: 220.6e5 , sigma: 0.05 },
  hfe:     { name: 'HFE / Galden-class dielectric', rho: 1480, cp: 1180, hfg: 1.12e5, hcc: 1.12e5, mu: 5.8e-4, k: 0.069, Tmin: 160, Tmax: 400, Tb: 334, M: 0.250, cu_ok: true, usd_kg: 120 , Pc: 22.3e5 , sigma: 0.012 },
  r1234ze: { name: 'R-1234ze(E)', rho: 1080, cp: 1450, hfg: 1.50e5, hcc: 1.95e5, mu: 1.6e-4, k: 0.068, Tmin: 169, Tmax: 375, Tb: 254.2, M: 0.11404, cu_ok: true, usd_kg: 20, flam: 'A2L' , Pc: 36.4e5 , sigma: 0.006 },
  r1233:   { name: 'R-1233zd(E)', rho: 1230, cp: 1250, hfg: 1.85e5, hcc: 1.94e5, mu: 3.4e-4, k: 0.08, Tmin: 200, Tmax: 430, Tb: 291.4, M: 0.1305, cu_ok: true, usd_kg: 30 , Pc: 35.7e5 , sigma: 0.01 },
};
const FIN_MATS = {
  al:   { name: 'Aluminium 6061', k: 167, rho: 2700, usd_kg: 10 },
  cfrp: { name: 'High-k pitch CFRP (K1100-class)', k: 450, rho: 1850, usd_kg: 400 },
  apg:  { name: 'Encapsulated APG graphite', k: 1200, rho: 2300, usd_kg: 1500 },
};
const CP_MATS = { cu: { name: 'Copper', rho: 8960 }, al: { name: 'Aluminium', rho: 2700 } };

// Thermosphere density, moderate solar activity (approx. NRLMSISE-class means), kg/m^3
const RHO_TAB = [[300, 2.4e-11], [400, 3.0e-12], [500, 5.5e-13], [600, 1.3e-13], [700, 3.5e-14], [800, 1.1e-14], [900, 4.5e-15], [1000, 2.5e-15], [1200, 1.0e-15], [1500, 4.5e-16]];
function atmRho(hkm) {
  if (hkm <= RHO_TAB[0][0]) return RHO_TAB[0][1];
  for (let i = 1; i < RHO_TAB.length; i++) {
    const [h1, r1] = RHO_TAB[i - 1], [h2, r2] = RHO_TAB[i];
    if (hkm <= h2) return Math.exp(Math.log(r1) + (Math.log(r2) - Math.log(r1)) * (hkm - h1) / (h2 - h1));
  }
  return RHO_TAB[RHO_TAB.length - 1][1];
}
// View factor from a flat plate to a sphere (Earth). H = r/RE.
function F_vertical(H) { const s = Math.sqrt(H * H - 1); return (Math.atan(1 / s) - s / (H * H)) / Math.PI; } // plate normal ⟂ radial
function F_nadir(H) { return 1 / (H * H); }                                                                  // plate facing nadir
// Zuber/Kutateladze pool CHF (vapour density from ideal gas at Psat), W/m²; microchannel flow boiling typically exceeds this
function kutateladze(fl, T) {
  const P = psat(fl, T), rv = P * fl.M / (R_GAS * T), sigma = fl.sigma || 0.01;
  return 0.131 * fl.hfg * Math.sqrt(rv) * Math.pow(sigma * 9.81 * (fl.rho - rv), 0.25);
}
function psat(fl, T) { return 101325 * Math.exp(fl.hcc * fl.M / R_GAS * (1 / fl.Tb - 1 / T)); }               // Clausius–Clapeyron

const DEFAULTS = {
  // Mission & orbit
  P_IT_kW: 100, total_GW: 1, alt_km: 650, orbit: 'dawndusk', ecl_frac_override: -1, life_yr: 5,
  ecl_strategy: 'throttle', dd_ecl_frac_avg: 0.02, dd_ecl_max_min: 20, dd_season_frac: 0.25,
  // Compute & chip physics
  compute_kg_per_kW: 5.0, power_density_kW_m3: 100, chip_TDP_W: 1000, IT_W_per_chip: 1400,
  Tj_max_C: 90, R_coldplate_KW: 0.008, cp_fluid: 'r1234ze', cp_loop: 'twophase', dT_cp_K: 10, die_area_cm2: 16, wet_area_factor: 4, mc_Dh_mm: 0.3, mc_Nu: 6, Tj_ref_C: 90, leak_frac_ref: 0.10, leak_double_K: 25,
  hbm_W_per_chip: 150, R_hbm_KW: 0.10, hbm_max_C: 95,
  cp_mat: 'al', pkg_side_mm: 80, cp_thick_mm: 12, cp_solidity: 0.6, cp_manifold_factor: 1.5,
  // Power
  eta_cell: 0.30, packing: 0.90, tempco_rel: -0.0020, degr_per_yr: 0.010, pointing: 0.98,
  array_alpha: 0.92, array_eps_front: 0.85, array_eps_back: 0.85,
  blanket_kg_m2: 0.6, n_sa_wings: 2, sa_wing_width_m: 8, sa_sun_tilt_deg: 15, wing_mech_kg: 15,
  pmad_eff: 0.95, pmad_kg_per_kW: 1.5, bus_voltage_V: 300, harness_loss_frac: 0.01, conductor: 'al', insulation_factor: 1.5, max_array_V: 400,
  batt_Wh_kg: 180, batt_N_ref: 2000, batt_k: 2.0, batt_DoD_max: 0.8, batt_rt_eff: 0.92, batt_min_kWh: 1.0,
  // Thermal: coolant loop
  loop: 'single', fluid: 'ammonia', dT_loop: 15, dT_hx: 5, dP_coldplate_kPa: 60, pump_eff: 0.5,
  tube_ID_mm: 6, tube_pitch_m: 0.12, tube_run_m: 4, plumbing_factor: 1.6, coldplate_L_per_kW: 0.15,
  pump_kg_fixed: 4, pump_kg_per_kW_heat: 0.04, h_cond_2ph: 6000, x_exit_2ph: 0.85,
  tube_min_wall_mm: 0.3, tube_yield_MPa: 240, burst_factor: 4, press_margin: 1.2,
  // MMOD (tube ballistic limit)
  pnp_target: 0.95, mmod_F1mm: 5e-4, mmod_slope: 2.6, mmod_v_kms: 10, bumper_factor: 3,
  // Radiator & heat pump
  eps: 0.90, alpha_s: 0.15, sides: 2, rad_orient: 'ram', F_earth_override: -1, albedo: 0.30, albedo_illum: 0.30, sun_cos_on_rad: 0.0,
  fin_mat: 'al', fin_t_mm: 0.5, core_kg_m2: 0.6, rad_hinge_frac: 0.06, n_rad_wings: 2, rad_wing_width_m: 6, rad_panel_thick_m: 0.03,
  hp_lift_K: 0, hp_carnot_frac: 0.5, hp_kg_per_kWe: 3.0,
  // Deployable structure
  f_min_Hz: 0.10, boom_D_m: 0.30, boom_E_GPa: 120, boom_rho: 1600, boom_tmin_mm: 0.5, booms_per_wing: 2,
  // Radiation
  tid_tol_krad: 2.0, rdm: 2.0, dose_e_rad_yr: 2.0e4, lam_e_gcm2: 0.25, dose_p_rad_yr: 100, lam_p_gcm2: 15, rad_alt_exp: 2.5, shield_min_g_cm2: 0.3,
  // ADCS
  cp_offset_frac: 0.02, gg_sin2theta: 0.5, H_margin: 1.5, wheel_Nms_per_kg: 8, wheel_W_fixed: 10, wheel_W_per_Nms: 0.05, mtq_Am2_per_kg: 40, mtq_W_per_Am2: 0.02,
  adcs_kg_fixed: 8, adcs_W_fixed: 30,
  // Avionics
  avionics_kg: 25, avionics_W: 150,
  // Comms: optical link physics
  isl_Gbps_per_kW: 50, isl_range_km: 1, isl_lambda_nm: 1550, isl_aperture_cm: 5, isl_tx_W: 1, isl_ppb: 300, isl_optics_eff: 0.3,
  isl_channels: 8, isl_ch_Gbps: 100, isl_min_terms: 4, isl_kg_fixed: 6, isl_kg_per_m2_ap: 400, isl_W_fixed: 60, isl_W_per_ch: 7, isl_wallplug: 0.2,
  gnd_term_kg: 15, gnd_term_W: 200,
  // Propulsion & orbit maintenance
  Cd: 2.2, rho_mean_factor: 1.0, rho_peak_factor: 3.0, isp_s: 1500, thr_eff: 0.50, thr_W_min: 200, thr_kg_fixed: 5, thr_kg_per_kW: 6,
  tank_frac: 0.10, ca_dv_per_yr: 10, deorbit_perigee_km: 200,
  // System
  core_struct_frac: 0.12, signal_harness_frac: 0.015, margin: 0.15, max_area_m2: 6000,
  // Launch
  launch_usd_kg: 500, launch_payload_t: 100, fairing_m3: 600, bus_vol_factor: 2.0, sa_stow_m: 0.004, stow_pack_factor: 1.4,
  launch_park_km: 300, upper_isp_s: 380,
  // Cost & reliability
  compute_usd_per_kW: 25000, space_premium: 0.10, bus_usd_kg: 1000, ops_usd_sat_yr: 20000,
  afr_compute: 0.05, Ea_eV: 0.7, afr_thermal_frac: 0.5, afr_bus: 0.02, afr_cyc_ref: 0.01, cyc_ref_per_yr: 5000, dT_cyc_ref_K: 40, cm_exp: 2.0,
  cost_mode: 'bottomup', ref_qty: 1000, learning_rate: 0.90,
  cell_usd_W: 2.0, array_usd_m2: 150, wing_usd: 20000, boom_usd_kg: 300,
  pmad_usd_W: 0.5, batt_usd_kWh: 500,
  rad_fab_usd_m2: 200, coat_usd_m2_side: 50, tube_usd_m: 30, panel_area_m2: 10, panel_hinge_usd: 5000,
  pump_usd_fixed: 20000, pump_usd_per_kW: 200, hp_usd_kWe: 2000,
  shield_usd_kg: 15, struct_usd_kg: 150, harness_usd_kg: 300,
  adcs_usd_fixed: 30000, wheel_usd_per_Nms: 500, mtq_usd_per_Am2: 50, avionics_usd: 60000,
  isl_usd_fixed: 40000, isl_usd_per_ch: 5000, gnd_term_usd: 40000,
  thr_usd_fixed: 30000, thr_usd_W: 20, prop_usd_kg: 500,
  ait_usd_fixed: 100000, ait_frac: 0.10, cost_reserve: 0.15,
  // Terrestrial comparison
  gnd_facility_usd_kW: 12000, gnd_facility_life_yr: 15, gnd_pue: 1.25, gnd_usd_kWh: 0.07, gnd_avail: 0.99,
  // Terrestrial siting, permitting & schedule
  gnd_power: 'grid', gnd_permit_months: 12, gnd_build_months: 22, gnd_interconnect_months: 48, gnd_turbine_months: 36, gnd_ramp_months: 12,
  gnd_p_block: 0.30, gnd_block_delay_months: 24, gnd_dev_usd_kW: 500,
  gnd_btm_usd_kWh: 0.10, gnd_btm_capex_usd_kW: 2000,
  gnd_wue_L_kWh: 1.0, gnd_land_acres_MW: 0.5, gnd_grid_kgCO2_kWh: 0.37, gnd_btm_kgCO2_kWh: 0.45,
  // Space schedule
  sp_license_months: 18, sp_lead_months: 18, sp_slip_months: 12, launch_cadence_yr: 25, launch_tCO2: 2500,
  // Finance
  value_usd_kWyr: 12000, wacc: 0.10, allow_toxic_in_bay: false, hx_min_K: 3,
  objective: 'cost',
};

function hohmannDv(r1, r2) {
  const at = (r1 + r2) / 2;
  return Math.abs(Math.sqrt(MU / r1) * (Math.sqrt(r2 / at) - 1)) + Math.abs(Math.sqrt(MU / r2) * (1 - Math.sqrt(r1 / at)));
}
function radiatorArea(Q, T_in, T_out, isothermal, qAbs, emitCoef) {
  if (isothermal || T_in - T_out < 0.05) {
    const net = emitCoef * Math.pow(T_in, 4) - qAbs;
    return net <= 0 ? Infinity : Q / net;
  }
  const n = 120, dT = (T_in - T_out) / n, mcp = Q / (T_in - T_out);
  let A = 0;
  for (let i = 0; i < n; i++) {
    const T = T_out + (i + 0.5) * dT, net = emitCoef * Math.pow(T, 4) - qAbs;
    if (net <= 0) return Infinity;
    A += mcp * dT / net;
  }
  return A;
}
// Cantilevered deployable wing on booms: size boom wall so the first bending mode ≥ f_min
function boomSize(m_wing_payload, L, p) {
  if (L <= 0) return { m: 0, a: 0, ok: true, f: Infinity };
  const r = p.boom_D_m / 2, E = p.boom_E_GPa * 1e9, rho = p.boom_rho;
  const k = Math.pow(2 * Math.PI * p.f_min_Hz / 3.516, 2);             // EI = k m' L^4 for a uniform cantilever
  const mw = m_wing_payload / L / p.booms_per_wing;                    // distributed wing mass per boom, kg/m
  const a = k * Math.pow(L, 4) * 2 * rho / (E * r * r);                 // m'_boom = a (m'_wing + m'_boom)
  const mb_min = rho * 2 * Math.PI * r * p.boom_tmin_mm / 1e3;
  const ok = a < 0.9, ae = Math.min(a, 0.9);   // beyond a≈0.9 the boom cannot carry itself: flag, keep mass finite for the solver
  const mb = Math.max(ae * mw / (1 - ae), mb_min);
  const EI = E * Math.PI * r ** 3 * (mb / (rho * 2 * Math.PI * r));
  const f = 3.516 / (2 * Math.PI) * Math.sqrt(EI / ((mw + mb) * Math.pow(L, 4)));
  return { m: mb * L * p.booms_per_wing, a, ok, f };
}

function evaluate(pin) {
  const p = Object.assign({}, DEFAULTS, pin);
  const fl = FLUIDS[p.fluid], fm = FIN_MATS[p.fin_mat], cpm = CP_MATS[p.cp_mat] || CP_MATS.al;
  const twoPhase = p.loop === 'twophase' && fl.hfg > 0;
  const warn = [], viol = [];
  const a = RE + p.alt_km * 1e3, H = a / RE, v = Math.sqrt(MU / a), period = 2 * Math.PI * Math.sqrt(a ** 3 / MU);
  const life = p.life_yr, orbits_yr = YR / period;

  // --- Eclipse geometry & strategy ---
  let f_avg, t_max, cyc_yr;
  if (p.ecl_frac_override >= 0) { f_avg = p.ecl_frac_override; t_max = f_avg * period; cyc_yr = f_avg > 0 ? orbits_yr : 0; }
  else if (p.orbit === 'dawndusk') { f_avg = p.dd_ecl_frac_avg; t_max = p.dd_ecl_max_min * 60; cyc_yr = orbits_yr * p.dd_season_frac; }
  else { f_avg = Math.asin(1 / H) / Math.PI; t_max = f_avg * period; cyc_yr = orbits_yr; }
  const f_max = Math.min(0.6, t_max / period);
  const ride = p.ecl_strategy === 'ride';
  const duty = ride ? 1 : 1 - f_avg;   // fraction of time compute runs

  // --- Chip physics: leakage & junction chain ---
  const Tj = p.Tj_max_C + 273.15, Tref = p.Tj_ref_C + 273.15;
  const leak = p.leak_frac_ref * Math.pow(2, (p.Tj_max_C - p.Tj_ref_C) / p.leak_double_K);
  const pw = 1 - p.leak_frac_ref + leak;                 // electrical power per unit of work, relative to reference temperature
  const P_IT_ref = p.P_IT_kW * 1e3;                      // "useful" IT power at reference temperature (sets chip count, compute $ & mass)
  const P_IT = P_IT_ref * pw;                            // actual electrical draw at design junction temperature
  const chipQ = p.chip_TDP_W * pw;
  // Cold-plate loop fluid: same as radiator loop, or a separate inner loop behind the intermediate HX
  const sepInner = p.cp_fluid !== 'same' && !!FLUIDS[p.cp_fluid] && p.cp_fluid !== p.fluid;
  const fin_ = sepInner ? FLUIDS[p.cp_fluid] : fl;
  const innerTwo = sepInner ? (p.cp_loop === 'twophase' && fin_.hfg > 0) : twoPhase;
  // Junction-to-coolant resistance = conduction (TIM, lid, base: input) + convection (fluid physics)
  const A_wet = p.die_area_cm2 * 1e-4 * p.wet_area_factor;
  const q_wet = chipQ / A_wet;
  let T_cool = Tj - 20, h_cp = 0, R_conv = 0, dT_jc = 0;
  for (let i = 0; i < 6; i++) {
    if (innerTwo) {   // Cooper nucleate-boiling correlation (q in W/m², M in g/mol)
      const pr = Math.min(0.9, Math.max(1e-4, psat(fin_, T_cool) / fin_.Pc));
      h_cp = 55 * Math.pow(pr, 0.12) * Math.pow(-Math.log10(pr), -0.55) * Math.pow(fin_.M * 1000, -0.5) * Math.pow(q_wet, 0.67);
    } else {          // laminar developed microchannel flow
      h_cp = p.mc_Nu * fin_.k / (p.mc_Dh_mm / 1e3);
    }
    R_conv = 1 / (h_cp * A_wet);
    dT_jc = (p.R_coldplate_KW + R_conv) * chipQ;
    T_cool = Tj - dT_jc;
  }
  const R_cp_total = p.R_coldplate_KW + R_conv;
  const T_hot = Tj - dT_jc;
  const T_hbm = T_hot + p.R_hbm_KW * p.hbm_W_per_chip;
  const runaway = chipQ * leak / pw * Math.LN2 / p.leak_double_K * R_cp_total; // dP/dT · R loop gain
  const dT_hx_eff = sepInner ? Math.max(p.dT_hx, p.hx_min_K) : p.dT_hx;   // two separate loops always need a real HX approach
  let T_rin = T_hot - dT_hx_eff;
  let T_rout = twoPhase ? T_rin : T_rin - p.dT_loop;
  const lift = Math.max(0, p.hp_lift_K);
  const T_evap = (T_rin + T_rout) / 2, T_cond = T_evap + lift;
  const COP = lift > 0 ? p.hp_carnot_frac * T_evap / lift : Infinity;

  // --- Reliability physics ---
  const acc = Math.exp(p.Ea_eV / KB_EV * (1 / Tref - 1 / Tj));
  const lam_ref = -Math.log(1 - p.afr_compute);
  const dT_cyc = ride ? 0 : dT_jc + 10;                  // junction swing when compute throttles in eclipse
  const lam_cyc = cyc_yr > 0 && dT_cyc > 0 ? p.afr_cyc_ref * (cyc_yr / p.cyc_ref_per_yr) * Math.pow(dT_cyc / p.dT_cyc_ref_K, p.cm_exp) : 0;
  const lam_c = lam_ref * (p.afr_thermal_frac * acc + 1 - p.afr_thermal_frac) + lam_cyc;
  const afr_eff = 1 - Math.exp(-lam_c);

  // --- Compute enclosure, cold plates, shielding (dose–depth) ---
  const n_chips = P_IT_ref / p.IT_W_per_chip;
  const V_enc = p.P_IT_kW / p.power_density_kW_m3, s_enc = Math.cbrt(V_enc), A_enc = 6 * s_enc * s_enc;
  const m_compute = p.compute_kg_per_kW * p.P_IT_kW;
  const m_coldplate = n_chips * (p.pkg_side_mm / 1e3) ** 2 * (p.cp_thick_mm / 1e3) * cpm.rho * p.cp_solidity * p.cp_manifold_factor;
  const altF = Math.pow(p.alt_km / 650, p.rad_alt_exp);
  const doseRate = x => altF * (p.dose_e_rad_yr * Math.exp(-x / p.lam_e_gcm2) + p.dose_p_rad_yr * Math.exp(-x / p.lam_p_gcm2));
  const doseLimit = p.tid_tol_krad * 1000 / (p.rdm * life);
  let x_req;
  if (doseRate(0) <= doseLimit) x_req = 0;
  else if (doseRate(40) > doseLimit) { x_req = 40; viol.push('Radiation: TID tolerance cannot be met with < 40 g/cm² shielding'); }
  else { let lo = 0, hi = 40; for (let i = 0; i < 50; i++) { const mid = (lo + hi) / 2; if (doseRate(mid) > doseLimit) lo = mid; else hi = mid; } x_req = hi; }
  const shield_gcm2 = Math.max(p.shield_min_g_cm2, x_req);
  const m_shield = shield_gcm2 * 10 * A_enc;
  const mission_dose = doseRate(shield_gcm2) * life;

  // --- Comms: optical link budget ---
  const lam = p.isl_lambda_nm * 1e-9, Dap = p.isl_aperture_cm / 100, rng = p.isl_range_km * 1e3;
  const G = (Math.PI * Dap / lam) ** 2, Lfs = (lam / (4 * Math.PI * rng)) ** 2;
  const P_rx = Math.min(p.isl_tx_W * G * G * Lfs, p.isl_tx_W) * p.isl_optics_eff;
  const R_link = P_rx / (H_PL * C / lam * p.isl_ppb);
  const cap_term = Math.min(R_link, p.isl_channels * p.isl_ch_Gbps * 1e9);
  const isl_bps = p.isl_Gbps_per_kW * p.P_IT_kW * 1e9;
  const requiredTerms = Math.max(p.isl_min_terms, Math.ceil(isl_bps / cap_term));
  const n_term = p.paired_ring ? 2*Math.ceil(requiredTerms/2) : requiredTerms;
  const ch_used = Math.min(p.isl_channels, Math.ceil(isl_bps / n_term / (p.isl_ch_Gbps * 1e9)));
  const m_term = p.isl_kg_fixed + p.isl_kg_per_m2_ap * Dap * Dap;
  const P_term = p.isl_W_fixed + p.isl_W_per_ch * ch_used + p.isl_tx_W / p.isl_wallplug;
  const m_comms = n_term * m_term + p.gnd_term_kg, P_comms = n_term * P_term + p.gnd_term_W;

  // --- Battery depth of discharge from cycle life ---
  const cycles = Math.max(1, cyc_yr * life);
  const DoD = Math.min(p.batt_DoD_max, Math.pow(p.batt_N_ref / cycles, 1 / p.batt_k));

  // --- View factors ---
  const Fv = F_vertical(H), Fn = F_nadir(H);
  let F_sides;
  if (p.F_earth_override >= 0) F_sides = Array(p.sides).fill(p.F_earth_override);
  else if (p.rad_orient === 'nadir') F_sides = p.sides >= 2 ? [Fn, 0] : [Fn];
  else F_sides = Array(p.sides).fill(Fv);
  const qAbs = F_sides.reduce((s, F) => s + p.eps * F * Q_EARTH_IR + p.alpha_s * F * p.albedo * S0 * p.albedo_illum, 0) + p.alpha_s * S0 * p.sun_cos_on_rad;

  // --- Solar array performance with energy-balance temperature ---
  const degr = 1 - Math.min(0.99, p.degr_per_yr * altF) ;
  const eol = Math.pow(degr, life);
  const S_inc = S0 * p.pointing;
  let T_arr = 330, eta_op = 0;
  for (let i = 0; i < 6; i++) {
    eta_op = p.eta_cell * (1 + p.tempco_rel * (T_arr - 301.15)) * p.packing;
    const qin = p.array_alpha * S_inc - eta_op * S_inc + (p.array_eps_front + p.array_eps_back) * Fv * Q_EARTH_IR + p.array_alpha * Fv * p.albedo * S0 * p.albedo_illum;
    T_arr = Math.pow(qin / ((p.array_eps_front + p.array_eps_back) * SIGMA), 0.25);
  }
  const q_array = S_inc * eta_op * eol;

  // --- Coupled fixed point ---
  const fl_cp = fl, d = p.tube_ID_mm / 1e3, t_fin = p.fin_t_mm / 1e3;
  let P_pump = 0.01 * P_IT, P_thr = p.thr_W_min, P_adcs = 100, W_hp = 0, m_dry = 20 * p.P_IT_kW, dT_film = 0, tw = 1e-3;
  let r = {};
  for (let it = 0; it < 120; it++) {
    const previous = [m_dry, tw, dT_film, P_pump, P_thr, P_adcs, W_hp];
    const P_house = P_pump + W_hp + P_adcs + p.avionics_W + P_comms + P_thr;
    const P_loads = P_IT + P_house;
    const P_bus_in = P_loads / p.pmad_eff;
    const P_gen = P_bus_in / (1 - p.harness_loss_frac);
    const P_ecl = ride ? P_loads : P_house;              // load carried by battery through eclipse
    const P_array = P_gen + (P_ecl / p.pmad_eff) * (f_max / Math.max(1e-6, 1 - f_max)) / p.batt_rt_eff;
    const A_sa = P_array / q_array;

    const Q_cold = P_gen - W_hp - P_thr * p.thr_eff;
    const Q_rej = Q_cold + W_hp;
    W_hp = lift > 0 ? Q_cold / COP : 0;

    // radiator
    const T_surf_ref = (lift > 0 ? T_cond : (T_rin + T_rout) / 2) - dT_film;
    const Lf = Math.max(1e-4, (p.tube_pitch_m - d - 2 * tw) / 2);
    const mL = Math.sqrt(4 * p.eps * SIGMA * T_surf_ref ** 3 / (fm.k * t_fin)) * Lf;
    const eta_fin_raw = Math.tanh(mL) / mL;
    const eta_fin = ((d + 2 * tw) + 2 * Lf * eta_fin_raw) / p.tube_pitch_m;
    const emitCoef = p.sides * eta_fin * p.eps * SIGMA;
    const A_rad = lift > 0 ? radiatorArea(Q_rej, T_cond - dT_film, T_cond - dT_film, true, qAbs, emitCoef)
                           : radiatorArea(Q_rej, T_rin - dT_film, T_rout - dT_film, twoPhase, qAbs, emitCoef);
    if (!isFinite(m_dry) || m_dry > 1e8) { r = { infeasible: 'Coupled mass/power loop diverges: deployables too long to stiffen and to control. Add wings, widen them, or use a smaller satellite.' }; break; }
    if (!isFinite(A_rad)) { r = { infeasible: 'Radiator cannot reject heat: absorbed environment flux exceeds emission at this temperature.' }; break; }

    // hydraulics
    const mdot = twoPhase ? Q_cold / (fl.hfg * p.x_exit_2ph) : Q_cold / (fl.cp * p.dT_loop);
    const mdot_in = sepInner ? (innerTwo ? Q_cold / (fin_.hfg * p.x_exit_2ph) : Q_cold / (fin_.cp * p.dT_cp_K)) : 0;
    const Vdot = mdot / fl.rho;
    const L_tube = A_rad / p.tube_pitch_m, n_par = Math.max(1, L_tube / p.tube_run_m);
    const A_x = Math.PI * d * d / 4, vel = Vdot / n_par / A_x;
    const Re = fl.rho * vel * d / fl.mu, Pr = fl.mu * fl.cp / fl.k;
    const f = Re < 2300 ? 64 / Math.max(Re, 1) : 0.316 * Math.pow(Re, -0.25);
    const dP_rad = (twoPhase ? 2 : 1) * f * (p.tube_run_m / d) * fl.rho * vel * vel / 2;
    const dP_cp = p.dP_coldplate_kPa * 1e3 * (sepInner ? 0 : 1);
    const dP_tot = (dP_rad + dP_cp) * 1.3;
    const P_pump_in = sepInner ? (mdot_in / fin_.rho) * p.dP_coldplate_kPa * 1e3 * (innerTwo ? 2 : 1) * 1.3 / p.pump_eff : 0;
    P_pump = Vdot * dP_tot / p.pump_eff + P_pump_in;
    const Nu = Re < 2300 ? 4.36 : 0.023 * Math.pow(Re, 0.8) * Math.pow(Pr, 0.4);
    const h_in = twoPhase ? p.h_cond_2ph : Nu * fl.k / d;
    const q_wall = (Q_rej / A_rad) * p.tube_pitch_m / (Math.PI * d);
    dT_film = 0.5 * dT_film + 0.5 * (q_wall / h_in);

    // tube wall: pressure containment vs MMOD ballistic limit vs minimum gauge
    const T_max_loop = lift > 0 ? T_cond : T_rin;
    const P_op = Math.max(2e5, psat(fl, T_max_loop) * p.press_margin);
    const t_press = p.burst_factor * P_op * (d / 2) / (p.tube_yield_MPa * 1e6);
    const A_vuln = L_tube * (d + 2 * tw) * 2;
    const F_req = -Math.log(p.pnp_target) / (A_vuln * life);
    const dcrit_cm = 0.1 * Math.pow(F_req / p.mmod_F1mm, -1 / p.mmod_slope);
    const vn_ratio = (p.mmod_v_kms * Math.SQRT1_2) / 5.1;
    const t_mmod = 0.01 * 1.8 * 5.24 * Math.pow(dcrit_cm, 19 / 18) * Math.pow(95, -0.25) * Math.pow(vn_ratio, 2 / 3) / p.bumper_factor;
    const tw_new = Math.max(p.tube_min_wall_mm / 1e3, t_press, t_mmod);
    const tw_driver = tw_new === t_mmod ? 'MMOD' : tw_new === t_press ? 'pressure' : 'min gauge';
    tw = 0.5 * tw + 0.5 * tw_new;

    // masses: thermal
    const vol_rad = A_x * L_tube, vol_cp = p.coldplate_L_per_kW / 1e3 * p.P_IT_kW;
    const m_fluid = sepInner
      ? vol_rad * p.plumbing_factor * fl.rho * (twoPhase ? 0.55 : 1) + vol_cp * p.plumbing_factor * fin_.rho * (innerTwo ? 0.55 : 1)
      : (vol_rad + vol_cp) * p.plumbing_factor * fl.rho * (twoPhase ? 0.55 : 1);
    const m_facesheet = 2 * fm.rho * t_fin * A_rad;
    const m_tubes = 2700 * Math.PI * (d + tw) * tw / p.tube_pitch_m * A_rad;
    const m_rad_panel = m_facesheet + m_tubes + p.core_kg_m2 * A_rad;
    const m_rad_hinge = m_rad_panel * p.rad_hinge_frac;
    const m_pump = p.pump_kg_fixed + p.pump_kg_per_kW_heat * Q_cold / 1e3;
    const m_hp = W_hp / 1e3 * p.hp_kg_per_kWe;
    // power
    const m_blanket = A_sa * p.blanket_kg_m2;
    const m_pmad = p.pmad_kg_per_kW * P_bus_in / 1e3;
    const E_batt = Math.max(p.batt_min_kWh * 3.6e6, P_ecl * t_max / (DoD * Math.sqrt(p.batt_rt_eff)));
    const m_batt = E_batt / 3600 / p.batt_Wh_kg;

    // deployables: geometry and stiffness-driven booms
    const r0 = s_enc / 2 + 1;
    const L_sa = A_sa / p.n_sa_wings / p.sa_wing_width_m;
    const L_rad = A_rad / p.n_rad_wings / p.rad_wing_width_m;
    const bs = boomSize((m_blanket) / p.n_sa_wings, L_sa, p);
    const br = boomSize((m_rad_panel + m_rad_hinge + m_fluid * vol_rad / Math.max(1e-9, vol_rad + vol_cp)) / p.n_rad_wings, L_rad, p);
    const m_boom_sa = bs.m * p.n_sa_wings, m_boom_rad = br.m * p.n_rad_wings;
    const m_sa_mech = p.wing_mech_kg * p.n_sa_wings, m_rad_mech = p.wing_mech_kg * p.n_rad_wings;
    const m_array = m_blanket + m_boom_sa + m_sa_mech;
    const m_rad = m_rad_panel + m_rad_hinge + m_boom_rad + m_rad_mech;

    // power harness from I²R budget: m = ρm ρe L² P / (f V²)
    const cond = p.conductor === 'cu' ? { rm: 8960, re: 1.72e-8 } : { rm: 2700, re: 2.82e-8 };
    const L_rt = 2 * (L_sa + r0 + 2);
    const m_pharness = cond.rm * cond.re * L_rt * L_rt * P_gen / (p.harness_loss_frac * p.bus_voltage_V ** 2) * p.insulation_factor;

    // orbit environment, drag & propulsion
    const rho = atmRho(p.alt_km);
    const tilt = Math.sin(p.sa_sun_tilt_deg * Math.PI / 180);
    const A_drag = A_sa * tilt + (p.rad_orient === 'ram' ? A_rad : A_rad * 0.035) + s_enc * s_enc;
    const F_drag = 0.5 * rho * p.rho_mean_factor * v * v * p.Cd * A_drag;
    const F_drag_peak = F_drag / p.rho_mean_factor * p.rho_peak_factor;
    const F_srp = S0 / C * 1.3 * A_sa;
    const dv_drag_yr = F_drag / m_dry * YR;
    const r_p = RE + p.deorbit_perigee_km * 1e3;
    const dv_deorbit = Math.sqrt(MU / a) * (1 - Math.sqrt(2 * r_p / (a + r_p)));
    const dv_tot = (dv_drag_yr + p.ca_dv_per_yr) * life + dv_deorbit;
    P_thr = Math.max(p.thr_W_min, F_drag_peak * p.isp_s * G0 / (2 * p.thr_eff));
    const m_thr = p.thr_kg_fixed + p.thr_kg_per_kW * P_thr / 1e3;

    // ADCS: gravity-gradient, solar-pressure and aero torques -> momentum -> wheels & torquers
    const Iw = (m, L) => m * (L * L / 3 + L * r0 + r0 * r0);
    const I_sa = p.n_sa_wings * Iw(m_array / p.n_sa_wings, L_sa), I_rad = p.n_rad_wings * Iw(m_rad / p.n_rad_wings, L_rad);
    const I_max = Math.max(I_sa, I_rad) + 0.1 * m_dry * s_enc * s_enc;
    const tau_gg = 1.5 * MU / a ** 3 * I_max * p.gg_sin2theta;
    const tau_srp = F_srp * p.cp_offset_frac * L_sa;
    const tau_aero = F_drag_peak * p.cp_offset_frac * Math.max(L_sa, L_rad);
    const H_req = p.H_margin * (tau_gg * period / (4 * Math.PI) + (tau_srp + tau_aero) * period / 2);
    const m_wheels = 4 * Math.max(1, H_req / 2 / p.wheel_Nms_per_kg);
    const B = 3.0e-5 * Math.pow(RE / a, 3);
    const D_mtq = (tau_srp + tau_aero) / (0.5 * B);
    const m_mtq = 3 * Math.max(0.5, D_mtq / p.mtq_Am2_per_kg);
    const m_adcs = p.adcs_kg_fixed + m_wheels + m_mtq;
    P_adcs = p.adcs_W_fixed + 4 * (p.wheel_W_fixed + p.wheel_W_per_Nms * H_req / 2) + 3 * D_mtq * p.mtq_W_per_Am2;

    const core = { 'Compute boards': m_compute, 'Cold plates': m_coldplate, 'Radiation shield': m_shield, 'PMAD': m_pmad, 'Battery': m_batt,
      'Coolant inventory': m_fluid, 'Pumps & accumulators': m_pump, 'Heat pump': m_hp, 'ADCS': m_adcs, 'Avionics': p.avionics_kg,
      'Comms (ISL + ground)': m_comms, 'Propulsion hardware': m_thr };
    const m_core = Object.values(core).reduce((s, x) => s + x, 0);
    const sub = Object.assign({}, core, {
      'Solar array blanket': m_blanket, 'Array booms & mechanisms': m_boom_sa + m_sa_mech,
      'Radiator panels': m_rad_panel + m_rad_hinge, 'Radiator booms & mechanisms': m_boom_rad + m_rad_mech,
      'Core structure': m_core * p.core_struct_frac, 'Power harness': m_pharness,
    });
    const m_sub_all = Object.values(sub).reduce((s, x) => s + x, 0);
    sub['Signal harness'] = m_sub_all * p.signal_harness_frac;
    const m_basic = m_sub_all + sub['Signal harness'];
    sub['System margin'] = m_basic * p.margin;
    const m_dry_new = m_basic * (1 + p.margin);
    const m_prop = m_dry_new * (Math.exp(dv_tot / (p.isp_s * G0)) - 1);
    sub['Propellant'] = m_prop; sub['Propellant tankage'] = m_prop * p.tank_frac;
    const m_wet = m_dry_new + m_prop * (1 + p.tank_frac);
    const current = [m_dry_new, tw_new, q_wall / h_in, P_pump, P_thr, P_adcs, W_hp];
    const scales = [1, 1e-3, 1, 1, 1, 1, 1];
    const residual = Math.max(...current.map((v, i) => Math.abs(v - previous[i]) / Math.max(Math.abs(v), Math.abs(previous[i]), scales[i])));
    const conv = Number.isFinite(residual) && residual < 1e-7;
    m_dry = m_dry_new;

    r = {
      p, twoPhase, H, f_avg, f_max, t_max, duty, period, v, cyc_yr, DoD, Tj, dT_jc, T_hot, T_hbm, T_rin, T_rout, T_cond, lift, COP, W_hp, dT_film,
      sepInner: !!sepInner, dT_hx_eff, cp_fluid_name: fin_.name, innerTwo, h_cp, R_conv, R_cp_total, q_wet, A_wet, q_chf: innerTwo ? kutateladze(fin_, T_hot) * (p.chf_screen_factor ?? 0.5) : Infinity, mdot_in,
      leak, pw, runaway, acc, lam_cyc, afr_eff, dT_cyc, P_IT_ref, P_IT, P_house, P_loads, P_bus_in, P_gen, P_array, P_pump, P_thr, P_adcs, P_comms, Q_cold, Q_rej,
      T_arr, eta_op, q_array, eol, A_sa, A_rad, A_tot: A_sa + A_rad, qAbs, Fv, Fn, F_sides, eta_fin, eta_fin_raw,
      panel_kg_m2: m_rad_panel / A_rad, m_facesheet, m_tubes, tw, tw_driver, t_press, t_mmod, P_op, dcrit_cm,
      mdot, Vdot, vel, Re, dP_tot, h_in, n_par, L_tube, vol_fluid: (vol_rad + vol_cp) * p.plumbing_factor, m_fluid,
      E_batt_kWh: E_batt / 3.6e6, n_chips, n_term, ch_used, cap_term, R_link, isl_Gbps: isl_bps / 1e9, m_term, P_term, V_enc, A_enc, s_enc,
      shield_gcm2, x_req, mission_dose, altF,
      L_sa, L_rad, bs, br, m_boom_sa, m_boom_rad, m_pharness, I_max, tau_gg, tau_srp, tau_aero, H_req, D_mtq, m_wheels, m_mtq,
      rho, A_drag, F_drag, F_drag_peak, F_srp, dv_drag_yr, dv_deorbit, dv_tot, m_prop,
      sub, m_dry, m_wet, conv, convergence_residual: residual, iters: it + 1, q_rad_net: Q_rej / A_rad, m_core,
    };
    if (conv && it > 3) break;
  }
  if (r.infeasible) return { infeasible: r.infeasible, p, objective: Infinity };

  if (!r.conv) return { infeasible: 'Coupled mass/power/thermal loop did not converge', p, objective: Infinity, viol: ['Nonconvergent coupled solver'], warn: [], iters: r.iters, convergence_residual: r.convergence_residual };

  // --- Checks / constraints ---
  r.viol = viol; r.warn = warn;
  if (r.sepInner) {
    const fi = FLUIDS[p.cp_fluid];
    if (r.T_hot > fi.Tmax) viol.push(`Cold-plate coolant above ${fi.name} critical/limit temperature`);
    if (r.T_hot - (r.innerTwo ? 0 : p.dT_cp_K) < fi.Tmin) viol.push(`Cold-plate coolant below ${fi.name} freeze/limit`);
  }
  if (r.cp_fluid_name === FLUIDS.ammonia.name && !p.allow_toxic_in_bay) viol.push('Ammonia in the electronics bay (set an intermediate HX with a safe cold-plate fluid, or allow it)');
  if (r.T_rout < fl.Tmin) viol.push(`Coolant below ${fl.name} freeze/limit (${(fl.Tmin - 273.15).toFixed(0)} °C)`);
  if ((r.lift > 0 ? r.T_cond : r.T_rin) > fl.Tmax) viol.push(`Coolant above ${fl.name} critical/limit temperature`);
  if (r.T_hbm - 273.15 > p.hbm_max_C) viol.push(`HBM at ${(r.T_hbm - 273.15).toFixed(0)} °C exceeds ${p.hbm_max_C} °C limit`);
  if (r.runaway >= 0.5) viol.push('Thermal runaway risk: leakage–temperature loop gain ≥ 0.5');
  if (!fin_.cu_ok && p.cp_mat === 'cu') viol.push(`${fin_.name} in copper cold plates: chemically incompatible`);
  if (fin_ === FLUIDS.ammonia) warn.push('Ammonia in the cold plates puts a toxic, electrically conductive, ~20–35 bar fluid in the electronics bay: a leak is not survivable.');
  if (p.cp_loop === 'twophase' && sepInner && !(fin_.hfg > 0)) warn.push('Cold-plate fluid has no two-phase data; modelled single-phase.');
  if (r.innerTwo && r.q_wet > 0.8 * r.q_chf) viol.push(`Cold-plate heat flux ${(r.q_wet/1e3).toFixed(0)} kW/m² is above 80% of estimated CHF ${(r.q_chf/1e3).toFixed(0)} kW/m²`);
  if (!r.bs.ok || !r.br.ok) viol.push('Deployable wing too long to reach the minimum structural frequency: widen wings, add wings, or increase boom diameter');
  if (p.bus_voltage_V > p.max_array_V) viol.push(`Bus voltage ${p.bus_voltage_V} V above ${p.max_array_V} V plasma-arcing limit`);
  else if (p.bus_voltage_V > 160) warn.push('Array voltage above 160 V in LEO plasma needs arc mitigation (ISS heritage is 160 V).');
  if (p.loop === 'twophase' && !(fl.hfg > 0)) warn.push('Selected fluid is not used two-phase; modelled as single-phase.');
  if (fl.flam) warn.push(`${fl.name} is mildly flammable (ASHRAE ${fl.flam}): no hazard in vacuum, but ground handling and launch-site safety review apply.`);
  if (r.vel > 3.5) viol.push(`Tube velocity ${r.vel.toFixed(1)} m/s > 3.5 m/s (erosion/ΔP)`);
  if (r.Re < 2300 && !r.twoPhase) warn.push('Laminar flow in radiator tubes: large film ΔT.');
  if (r.A_tot > p.max_area_m2) viol.push(`Deployed area ${r.A_tot.toFixed(0)} m² > max ${p.max_area_m2} m² (stowage)`);
  if (r.F_srp > 20 * r.F_drag && p.orbit === 'dawndusk') warn.push('Solar pressure dominates drag: momentum management & eccentricity control sized for SRP.');

  // --- Constellation & launch (mass and fairing volume) ---
  const p_ = p;
  const N = Math.ceil(p_.total_GW * 1e6 / p_.P_IT_kW);
  const r_park = RE + p_.launch_park_km * 1e3;
  const a_ = RE + p_.alt_km * 1e3;
  const dv_raise = a_ > r_park ? hohmannDv(r_park, a_) : 0;
  const payload_eff_t = p_.launch_payload_t * Math.exp(-dv_raise / (p_.upper_isp_s * G0));
  const V_stow = r.V_enc * p_.bus_vol_factor + r.A_sa * p_.sa_stow_m + r.A_rad * p_.rad_panel_thick_m * p_.stow_pack_factor;
  const by_mass = Math.floor(payload_eff_t * 1000 / r.m_wet), by_vol = Math.floor(p_.fairing_m3 / V_stow);
  const sats_per_launch = Math.max(0, Math.min(by_mass, by_vol));
  const pack_limit = by_vol < by_mass ? 'fairing volume' : 'mass';
  const launches = sats_per_launch > 0 ? Math.ceil(N / sats_per_launch) : Infinity;
  if (sats_per_launch === 0) viol.push('Satellite does not fit one launch (mass or volume)');
  const usd_per_launch = p_.launch_usd_kg * p_.launch_payload_t * 1000;

  // --- Reliability & economics ---
  const lb = -Math.log(1 - p_.afr_bus), lt = r.afr_eff > 0 ? -Math.log(1 - r.afr_eff) + lb : lb;
  const avail = (lt * life > 1e-9 ? (1 - Math.exp(-lt * life)) / (lt * life) : 1) * r.duty;
  const usd_compute = p_.P_IT_kW * p_.compute_usd_per_kW * (1 + p_.space_premium);
  const m_noncompute = r.m_dry - r.sub['Compute boards'] - r.sub['Cold plates'];
  const bus = busCost(p_, r, fl, fm, N);
  const usd_bus = p_.cost_mode === 'bottomup' ? bus.total : m_noncompute * p_.bus_usd_kg;
  const usd_launch = isFinite(launches) ? launches * usd_per_launch / N : Infinity;
  const usd_ops = p_.ops_usd_sat_yr * life;
  const usd_sat = usd_compute + usd_bus + usd_launch + usd_ops;
  const kWyr = p_.P_IT_kW * life * avail;
  const usd_per_kWyr = usd_sat / kWyr;
  const g_capex = p_.P_IT_kW * (p_.compute_usd_per_kW + p_.gnd_facility_usd_kW * Math.min(1, life / p_.gnd_facility_life_yr));
  const g_energy = p_.P_IT_kW * p_.gnd_pue * 8766 * life * p_.gnd_usd_kWh;
  const g_kWyr = p_.P_IT_kW * life * p_.gnd_avail;
  const g_usd_per_kWyr = (g_capex + g_energy) / g_kWyr;
  const kg_cap_per_sat = isFinite(launches) ? launches * p_.launch_payload_t * 1000 / N : Infinity;
  const be_launch = (g_usd_per_kWyr * kWyr - (usd_compute + usd_bus + usd_ops)) / kg_cap_per_sat;

  Object.assign(r, {
    N, dv_raise, payload_eff_t, V_stow, by_mass, by_vol, sats_per_launch, pack_limit, launches, avail,
    usd_compute, usd_bus, usd_launch, usd_ops, usd_sat, usd_per_kWyr, kWyr, g_usd_per_kWyr, be_launch,
    busCost: bus, bus_usd_per_kg: usd_bus / m_noncompute, m_noncompute,
    kg_per_kW: r.m_wet / p_.P_IT_kW, W_per_kg: r.P_IT_ref / r.m_wet,
    tot_mass_t: N * r.m_wet / 1000, tot_rad_km2: N * r.A_rad / 1e6, tot_sa_km2: N * r.A_sa / 1e6,
    tot_fluid_t: N * r.m_fluid / 1000, tot_chips: N * r.n_chips, tot_prop_t: N * r.m_prop / 1000,
    usd_per_gpu_hr: usd_per_kWyr / 8766 * p_.IT_W_per_chip / 1000,
  });
  r.time = timeEcon(p_, r);
  r.objective = objectiveOf(r);
  return r;
}

// Schedule, permitting risk and time-value economics (per kW of useful IT power, from today's decision)
function timeEcon(p, r) {
  const rho = Math.log(1 + p.wacc), L = p.life_yr;
  const stream = (rate, lam) => rate * (1 - Math.exp(-(rho + lam) * L)) / (rho + lam);  // PV at start of operation
  const avgDF = (T0, D) => D > 1e-6 ? Math.exp(-rho * T0) * (1 - Math.exp(-rho * D)) / (rho * D) : Math.exp(-rho * T0);
  // ---- Ground ----
  const btm = p.gnd_power === 'btm', existing = p.gnd_power === 'existing';
  const price = btm ? p.gnd_btm_usd_kWh : p.gnd_usd_kWh;
  const powerLead = existing ? 0 : btm ? p.gnd_turbine_months : p.gnd_interconnect_months;
  const T_g = Math.max(p.gnd_permit_months + p.gnd_build_months, powerLead) / 12;     // months → years, to first power
  const D_g = p.gnd_ramp_months / 12;
  const shareL = (1 - Math.exp(-rho * L)) / (1 - Math.exp(-rho * Math.max(L, p.gnd_facility_life_yr)));  // facility value used within this compute life
  const capex_fac = (p.gnd_facility_usd_kW + (btm ? p.gnd_btm_capex_usd_kW : 0)) * shareL;
  const energy_yr = p.gnd_pue * 8766 * price;
  const facDF = Math.exp(rho * p.gnd_build_months / 24);                               // facility spend centred mid-build
  const atPowerG = stream(p.value_usd_kWyr * p.gnd_avail, 0) - stream(energy_yr, 0) - p.compute_usd_per_kW - capex_fac * facDF;
  const npvG = T => avgDF(T, D_g) * atPowerG - p.gnd_dev_usd_kW;
  const Tblk = T_g + p.gnd_block_delay_months / 12;
  const npv_g = (1 - p.gnd_p_block) * npvG(T_g) + p.gnd_p_block * (npvG(Tblk) - p.gnd_dev_usd_kW);
  const T_g_exp = (1 - p.gnd_p_block) * T_g + p.gnd_p_block * Tblk;
  const pvCostG = T => avgDF(T, D_g) * (stream(energy_yr, 0) + p.compute_usd_per_kW + capex_fac * facDF) + p.gnd_dev_usd_kW;
  const pvKwyrG = T => avgDF(T, D_g) * stream(p.gnd_avail, 0);
  const lcoc_g = ((1 - p.gnd_p_block) * pvCostG(T_g) + p.gnd_p_block * (pvCostG(Tblk) + p.gnd_dev_usd_kW)) /
                 ((1 - p.gnd_p_block) * pvKwyrG(T_g) + p.gnd_p_block * pvKwyrG(Tblk));
  // ---- Space ----
  const P = p.P_IT_kW;
  const lb = -Math.log(1 - p.afr_bus), lam = (r.afr_eff > 0 ? -Math.log(1 - r.afr_eff) : 0) + lb;
  const capex_s = (r.usd_compute + r.usd_bus + r.usd_launch) / P, ops_yr = p.ops_usd_sat_yr / P;
  const T_s = (p.sp_license_months + p.sp_lead_months + p.sp_slip_months) / 12;
  const D_s = isFinite(r.launches) ? r.launches / p.launch_cadence_yr : Infinity;
  const atPowerS = stream(p.value_usd_kWyr * r.duty, lam) - stream(ops_yr, 0) - capex_s;
  const npv_s = isFinite(D_s) ? avgDF(T_s, D_s) * atPowerS : -Infinity;
  const lcoc_s = (capex_s + stream(ops_yr, 0)) / stream(r.duty, lam);
  // ---- Break-even: extra ground delay that makes ground NPV = space NPV ----
  let be_delay;
  if (atPowerG <= 0) be_delay = { kind: 'ground_unprofitable' };
  else if (npv_s >= npv_g) be_delay = { kind: 'space_wins', months: 0 };
  else {
    const f = x => (1 - p.gnd_p_block) * npvG(T_g + x) + p.gnd_p_block * (npvG(Tblk + x) - p.gnd_dev_usd_kW) - npv_s;
    if (f(40) > 0) be_delay = { kind: 'never', months: Infinity };
    else { let lo = 0, hi = 40; for (let i = 0; i < 60; i++) { const m = (lo + hi) / 2; if (f(m) > 0) lo = m; else hi = m; } be_delay = { kind: 'delay', months: hi * 12 }; }
  }
  const ngd = x => (1 - p.gnd_p_block) * npvG(T_g + x / 12) + p.gnd_p_block * (npvG(Tblk + x / 12) - p.gnd_dev_usd_kW);
  // ---- Other metrics, per GW of IT ----
  const kWhIT_yr = 1e6 * 8766;
  const water_m3_yr = p.gnd_wue_L_kWh * kWhIT_yr / 1000;
  const co2_g_t = (btm ? p.gnd_btm_kgCO2_kWh : existing ? p.gnd_grid_kgCO2_kWh : p.gnd_grid_kgCO2_kWh) * p.gnd_pue * kWhIT_yr * L / 1000;
  const launches_per_GW = isFinite(r.launches) ? r.launches / p.total_GW : Infinity;
  const co2_s_t = launches_per_GW * p.launch_tCO2;
  const deploy_GW_yr = r.sats_per_launch * P * p.launch_cadence_yr / 1e6;
  return {
    T_g, T_g_exp, D_g, T_s, D_s, T_s_full: T_s + D_s, T_g_full: T_g_exp + D_g, powerLead, price,
    npv_g, npv_s, lcoc_g, lcoc_s, be_delay, ngd, atPowerG, atPowerS,
    lost_value_per_month: p.value_usd_kWyr * p.gnd_avail / 12,
    water_m3_yr, land_acres: p.gnd_land_acres_MW * 1000, co2_g_t, co2_s_t, deploy_GW_yr,
    rad_km2_per_GW: r.A_rad / P * 1e6 / 1e6, sa_km2_per_GW: r.A_sa / P * 1e6 / 1e6,
  };
}

// Bottom-up cost of everything except compute boards & cold plates (those are in compute $/kW)
function busCost(p, r, fl, fm, N) {
  const P_BOL_W = r.A_sa * S0 * p.eta_cell * p.packing;
  const n_panels = Math.ceil(r.A_rad / p.panel_area_m2);
  const k = x => (x / 1e3).toFixed(0) + 'k';
  const items = [
    ['Solar cells', P_BOL_W * p.cell_usd_W, `${(P_BOL_W / 1e3).toFixed(0)} kW BOL × $${p.cell_usd_W}/W`, 'Power'],
    ['Array blanket & deployment', r.A_sa * p.array_usd_m2 + p.n_sa_wings * p.wing_usd + r.m_boom_sa * p.boom_usd_kg, `${r.A_sa.toFixed(0)} m² × $${p.array_usd_m2}/m² + ${p.n_sa_wings} wings × $${k(p.wing_usd)} + ${r.m_boom_sa.toFixed(0)} kg boom × $${p.boom_usd_kg}/kg`, 'Power'],
    ['PMAD', r.P_bus_in * p.pmad_usd_W, `${(r.P_bus_in / 1e3).toFixed(0)} kW × $${p.pmad_usd_W}/W`, 'Power'],
    ['Power harness', r.m_pharness * p.harness_usd_kg, `${r.m_pharness.toFixed(0)} kg (I²R-sized at ${p.bus_voltage_V} V) × $${p.harness_usd_kg}/kg`, 'Power'],
    ['Battery', r.E_batt_kWh * p.batt_usd_kWh, `${r.E_batt_kWh.toFixed(1)} kWh × $${p.batt_usd_kWh}/kWh`, 'Power'],
    ['Radiator panel fabrication', r.A_rad * (p.rad_fab_usd_m2 + p.sides * p.coat_usd_m2_side), `${r.A_rad.toFixed(0)} m² × ($${p.rad_fab_usd_m2} fab + ${p.sides}×$${p.coat_usd_m2_side} coating)/m²`, 'Thermal'],
    ['Radiator fin material', r.m_facesheet * fm.usd_kg, `${r.m_facesheet.toFixed(0)} kg ${fm.name} × $${fm.usd_kg}/kg`, 'Thermal'],
    ['Radiator tubes & joints', r.L_tube * p.tube_usd_m, `${r.L_tube.toFixed(0)} m of tube × $${p.tube_usd_m}/m`, 'Thermal'],
    ['Radiator deployment', n_panels * p.panel_hinge_usd + p.n_rad_wings * p.wing_usd + r.m_boom_rad * p.boom_usd_kg, `${n_panels} panels × $${k(p.panel_hinge_usd)} + ${p.n_rad_wings} wings × $${k(p.wing_usd)} + ${r.m_boom_rad.toFixed(0)} kg boom`, 'Thermal'],
    ['Coolant, pumps & valves', p.pump_usd_fixed + p.pump_usd_per_kW * r.Q_cold / 1e3 + r.m_fluid * fl.usd_kg, `$${k(p.pump_usd_fixed)} + ${(r.Q_cold / 1e3).toFixed(0)} kW × $${p.pump_usd_per_kW}/kW + ${r.m_fluid.toFixed(0)} kg fluid × $${fl.usd_kg}/kg`, 'Thermal'],
    ['Heat pump', r.W_hp / 1e3 * p.hp_usd_kWe, `${(r.W_hp / 1e3).toFixed(1)} kWe × $${p.hp_usd_kWe}/kWe`, 'Thermal'],
    ['Radiation shielding', r.sub['Radiation shield'] * p.shield_usd_kg, `${r.sub['Radiation shield'].toFixed(0)} kg × $${p.shield_usd_kg}/kg`, 'Payload'],
    ['Core structure', r.sub['Core structure'] * p.struct_usd_kg, `${r.sub['Core structure'].toFixed(0)} kg × $${p.struct_usd_kg}/kg`, 'Structure'],
    ['Signal harness', r.sub['Signal harness'] * p.harness_usd_kg, `${r.sub['Signal harness'].toFixed(0)} kg × $${p.harness_usd_kg}/kg`, 'Structure'],
    ['ADCS', p.adcs_usd_fixed + p.wheel_usd_per_Nms * r.H_req * 2 + p.mtq_usd_per_Am2 * r.D_mtq * 3, `$${k(p.adcs_usd_fixed)} + ${r.H_req.toFixed(0)} N·m·s wheels + ${r.D_mtq.toFixed(0)} A·m² torquers`, 'GNC'],
    ['Avionics', p.avionics_usd, 'fixed per satellite', 'Avionics'],
    ['Comms terminals', r.n_term * (p.isl_usd_fixed + p.isl_usd_per_ch * r.ch_used) + p.gnd_term_usd, `${r.n_term} optical × ($${k(p.isl_usd_fixed)} + ${r.ch_used} ch × $${k(p.isl_usd_per_ch)}) + ground $${k(p.gnd_term_usd)}`, 'Comms'],
    ['Propulsion & propellant', p.thr_usd_fixed + p.thr_usd_W * r.P_thr + r.m_prop * p.prop_usd_kg, `$${k(p.thr_usd_fixed)} + ${r.P_thr.toFixed(0)} W × $${p.thr_usd_W}/W + ${r.m_prop.toFixed(0)} kg × $${p.prop_usd_kg}/kg`, 'Propulsion'],
  ];
  const hw = items.reduce((s, x) => s + x[1], 0);
  const ait = p.ait_usd_fixed + p.ait_frac * hw;
  items.push(['Integration & test', ait, `$${k(p.ait_usd_fixed)} + ${(p.ait_frac * 100).toFixed(0)}% of hardware`, 'AI&T']);
  const reserve = p.cost_reserve * (hw + ait);
  items.push(['Cost reserve', reserve, `${(p.cost_reserve * 100).toFixed(0)}% of hardware + AI&T`, 'Margin']);
  const b = Math.log(Math.min(0.999, p.learning_rate)) / Math.log(2);
  const lf = Math.pow(N / p.ref_qty, b) / (1 + b);
  const out = items.map(([key, val, drv, grp]) => ({ k: key, v: val * lf, drv, grp }));
  return { items: out, learning_factor: lf, total: (hw + ait + reserve) * lf, hw: hw * lf };
}

function objectiveOf(r) {
  if (r.infeasible) return Infinity;
  if (r.p.objective === 'npv') {           // maximise space NPV per kW (minimise its negative)
    const base = -r.time.npv_s; r.objective_raw = base;
    return r.viol.length ? base + 1e5 * r.viol.length : base;
  }
  const pen = 1 + 0.5 * r.viol.length;
  const base = r.p.objective === 'mass' ? r.kg_per_kW : r.usd_per_kWyr;
  r.objective_raw = base;
  return r.viol.length ? base * pen * 10 : base;
}

const DESIGN_VARS = [
  { key: 'P_IT_kW', label: 'IT power per satellite (kW)', lo: 10, hi: 3000, log: true },
  { key: 'Tj_max_C', label: 'Design junction temperature (°C)', lo: 55, hi: 115 },
  { key: 'dT_loop', label: 'Radiator loop ΔT (K)', lo: 2, hi: 50 },
  { key: 'dT_hx', label: 'Intermediate HX ΔT (K)', lo: 0, hi: 15 },
  { key: 'hp_lift_K', label: 'Heat-pump lift (K)', lo: 0, hi: 80 },
  { key: 'tube_pitch_m', label: 'Radiator tube pitch (m)', lo: 0.04, hi: 0.5, log: true },
  { key: 'tube_ID_mm', label: 'Radiator tube ID (mm)', lo: 3, hi: 20, log: true },
  { key: 'fin_t_mm', label: 'Fin / facesheet thickness (mm)', lo: 0.2, hi: 2.0, log: true },
  { key: 'sa_wing_width_m', label: 'Solar wing width (m)', lo: 2, hi: 9 },
  { key: 'rad_wing_width_m', label: 'Radiator wing width (m)', lo: 2, hi: 9 },
  { key: 'n_sa_wings', label: 'Solar array wings (#)', lo: 2, hi: 8, int: true },
  { key: 'n_rad_wings', label: 'Radiator wings (#)', lo: 2, hi: 8, int: true },
  { key: 'boom_D_m', label: 'Boom diameter (m)', lo: 0.1, hi: 1.0, log: true },
  { key: 'bus_voltage_V', label: 'Bus voltage (V)', lo: 28, hi: 400, log: true },
  { key: 'alt_km', label: 'Altitude (km)', lo: 450, hi: 1200 },
];

function gridVals(v, lo, hi, n) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    out.push(v.log ? Math.exp(Math.log(lo) + t * (Math.log(hi) - Math.log(lo))) : lo + t * (hi - lo));
  }
  return v.int ? [...new Set(out.map(Math.round))] : out;
}

function discreteSet() {
  const fluidLoops = [
    ...Object.keys(FLUIDS).map(f => ({ fluid: f, loop: 'single' })),
    ...Object.keys(FLUIDS).filter(f => FLUIDS[f].hfg > 0).map(f => ({ fluid: f, loop: 'twophase' })),
  ];
  const out = [];
  const cpOpts = [{ cp_fluid: 'same', cp_loop: 'twophase' }, { cp_fluid: 'r1234ze', cp_loop: 'twophase' }, { cp_fluid: 'r1233', cp_loop: 'twophase' }, { cp_fluid: 'water', cp_loop: 'single' }];
  for (const fL of fluidLoops) for (const fin of Object.keys(FIN_MATS)) for (const ori of ['ram', 'nadir']) for (const cp of cpOpts)
    out.push(Object.assign({}, fL, cp, { fin_mat: fin, rad_orient: ori, cp_mat: 'al' }));
  return out;
}

// Coordinate descent on shrinking 1-D grids, optional enumeration of discrete choices (two-stage: screen, then refine best few)
function optimize(pin, active, opts = {}) {
  const vars = DESIGN_VARS.filter(v => active.includes(v.key));
  const descend = (x0, sweeps, n) => {
    let x = x0, f = evaluate(x).objective, ev = 1;
    const span = {}; vars.forEach(v => span[v.key] = [v.lo, v.hi]);
    for (let s = 0; s < sweeps; s++) for (const v of vars) {
      const [lo, hi] = span[v.key];
      for (const val of gridVals(v, lo, hi, n)) {
        const y = Object.assign({}, x, { [v.key]: val }); const fy = evaluate(y).objective; ev++;
        if (fy < f) { f = fy; x = y; }
      }
      const c = x[v.key];
      if (v.int) { span[v.key] = [Math.max(v.lo, c - 2), Math.min(v.hi, c + 2)]; }
      else if (v.log) { const w = Math.sqrt(hi / lo) ** 0.5; span[v.key] = [Math.max(v.lo, c / w), Math.min(v.hi, c * w)]; }
      else { const w = (hi - lo) / 4; span[v.key] = [Math.max(v.lo, c - w), Math.min(v.hi, c + w)]; }
    }
    return { x, f, ev };
  };
  const base = Object.assign({}, DEFAULTS, pin);
  let evals = 0;
  if (!opts.discrete) { const o = descend(base, 4, 21); return { x: o.x, f: o.f, evals: o.ev, result: evaluate(o.x) }; }
  const screened = discreteSet().map(dsc => { const o = descend(Object.assign({}, base, dsc), 1, 9); evals += o.ev; return o; })
    .sort((a, b) => a.f - b.f).slice(0, 4);
  let best = null;
  for (const s of screened) { const o = descend(s.x, 3, 17); evals += o.ev; if (!best || o.f < best.f) best = o; }
  // multi-start: random restarts of the continuous variables around the best discrete choice
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let k = 0; k < (opts.restarts ?? 4); k++) {
    const x0 = Object.assign({}, best.x);
    for (const v of vars) { const t = rnd(); x0[v.key] = v.log ? Math.exp(Math.log(v.lo) + t * (Math.log(v.hi) - Math.log(v.lo))) : v.lo + t * (v.hi - v.lo); if (v.int) x0[v.key] = Math.round(x0[v.key]); }
    const o = descend(x0, 3, 17); evals += o.ev; if (o.f < best.f) best = o;
  }
  return { x: best.x, f: best.f, evals, result: evaluate(best.x) };
}

function sensitivity(pin0, keys, frac = 0.2) {
  const pin = Object.assign({}, DEFAULTS, pin0);
  // Raw metric (no constraint penalty); flags when a perturbation violates a constraint
  const raw = q => q.infeasible ? Infinity : q.objective_raw;
  const r0 = evaluate(pin), base = raw(r0), nv0 = r0.viol ? r0.viol.length : 0;
  return keys.map(k => {
    const ql = evaluate(Object.assign({}, pin, { [k]: pin[k] * (1 - frac) }));
    const qh = evaluate(Object.assign({}, pin, { [k]: pin[k] * (1 + frac) }));
    const vl = ql.infeasible || (ql.viol.length > nv0) ? (ql.infeasible || ql.viol[ql.viol.length - 1]) : '';
    const vh = qh.infeasible || (qh.viol.length > nv0) ? (qh.infeasible || qh.viol[qh.viol.length - 1]) : '';
    return { key: k, lo: (raw(ql) - base) / Math.abs(base), hi: (raw(qh) - base) / Math.abs(base), vl, vh };
  });
}

// Input presets. Each overrides DEFAULTS. 'spacex' follows SpaceX's published AI1 figures (Jun 2026):
// 150 kW peak / 120 kW avg, 600 km, ~250 W/m2 silicon (HJT) array, ~1,400 W/m2 double-sided pumped-liquid radiators,
// 70 m span, 70 kW/t, Starlink-style mass production, Starship launch, GB300-class compute. Items SpaceX has not
// published (fluid, Tj, HBM limit, margins, costs) are our best reading of their design choices.
const PRESETS = {
  baseline: { _name: 'Generic baseline' },
  spacex: { _name: 'SpaceX AI1-aligned',
    P_IT_kW: 150, alt_km: 600, total_GW: 1,
    chip_TDP_W: 1400, IT_W_per_chip: 1950, hbm_W_per_chip: 200, compute_kg_per_kW: 3.5,
    Tj_max_C: 95, hbm_max_C: 105,
    eta_cell: 0.23, tempco_rel: -0.0025, cell_usd_W: 0.5, n_sa_wings: 2, sa_wing_width_m: 10,
    fluid: 'r1234ze', loop: 'twophase', cp_fluid: 'same', dT_hx: 0, eps: 0.92,
    fin_mat: 'cfrp', fin_t_mm: 0.2, tube_ID_mm: 3.5, tube_pitch_m: 0.131, n_rad_wings: 2, rad_wing_width_m: 6, boom_D_m: 0.15,
    bus_voltage_V: 400, margin: 0.05, core_struct_frac: 0.08,
    space_premium: 0, ops_usd_sat_yr: 5000, learning_rate: 0.85,
    launch_usd_kg: 200, launch_cadence_yr: 100,
  },
};

const API = { DEFAULTS, PRESETS, FLUIDS, FIN_MATS, CP_MATS, DESIGN_VARS, evaluate, optimize, sensitivity, atmRho, gridVals, F_vertical, F_nadir, psat };
if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.ODC = API;
})(typeof window !== 'undefined' ? window : globalThis);
