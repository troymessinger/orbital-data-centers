"""Integrated, opt-in system trade studies around the spacecraft MDO.

Screening assumptions are supplied explicitly rather than silently replacing
the legacy reference IT kW-year objective.
"""
import math
from .constants import DEFAULTS
from .architecture import eclipse_fraction, allreduce_efficiency, packing_with_growth
from .model import evaluate
from .fleet import simulate_fleet


def evaluate_system(design, *, beta_deg=None, nodes=1, gradient_bytes=0,
                    link_Gbps=None, compute_s=1, hop_latency_s=0,
                    contention=1, utilization=1, workload_efficiency=1,
                    mass_growth=0, volume_growth=0, fleet_months=None,
                    production_per_month=None, replenish=True,
                    size_ring=False, switch_pJ_bit=0):
    """Couple fixed-beta eclipse and operational assumptions to the existing MDO.

    Effective link bandwidth is user specified, or the modeled aggregate ISL
    bandwidth divided by two as a bidirectional screening proxy. Nominal
    delivered reference IT capacity is adjusted for workload and utilization.
    Fleet economics currently support onboard solar only.
    size_ring replaces aggregate traffic with two dedicated directions.
    Incremental switching dissipation is continuous at provisioned line rate.
    """
    if not 0 <= utilization <= 1 or not 0 <= workload_efficiency <= 1:
        raise ValueError("Utilization and workload efficiency must be fractions")
    p = dict(design)
    switch_W = 0
    if not math.isfinite(switch_pJ_bit) or switch_pJ_bit < 0 or (switch_pJ_bit and not size_ring):
        raise ValueError("Switch energy requires ring sizing and a nonnegative value")
    if size_ring:
        if nodes < 2 or link_Gbps is None or not math.isfinite(link_Gbps) or link_Gbps <= 0:
            raise ValueError("Ring sizing requires multiple nodes and positive bandwidth")
        p['paired_ring'] = True
        aggregate = 2 * link_Gbps
        switch_W = aggregate * switch_pJ_bit / 1000
        p['isl_Gbps_per_kW'] = aggregate / p.get('P_IT_kW', DEFAULTS['P_IT_kW'])
        p['avionics_W'] = p.get('avionics_W', DEFAULTS['avionics_W']) + switch_W
        p['isl_min_terms'] = max(2, p.get('isl_min_terms', DEFAULTS['isl_min_terms']))
    if beta_deg is not None:
        p['ecl_frac_override'] = eclipse_fraction(p.get('alt_km', 650), beta_deg)
    r = evaluate(p)
    if r.get('infeasible'):
        return dict(spacecraft=r, feasible=False, reason=r['infeasible'])
    # Use resolved defaults; this approximation is not a topology-aware fabric.
    effective_link = link_Gbps if link_Gbps is not None else r.isl_Gbps / 2
    network = allreduce_efficiency(nodes, gradient_bytes, effective_link,
                                  compute_s, hop_latency_s, contention)
    efficiency = utilization * workload_efficiency * network['efficiency']
    packed = packing_with_growth(r.payload_eff_t*1000, r.p.fairing_m3,
                                r.m_wet, r.V_stow, mass_growth, volume_growth)
    feasible = not r.viol and packed > 0 and efficiency > 0 and nodes <= r.N
    adjusted_kWyr = r.kWyr * efficiency
    result = dict(spacecraft=r, feasible=feasible, network=network, switch_W=switch_W,
                  effective_link_Gbps=effective_link,
                  workload_factor=efficiency, useful_ref_kWyr=adjusted_kWyr,
                  usd_per_useful_ref_kWyr=r.usd_sat/adjusted_kWyr if adjusted_kWyr and feasible else math.inf,
                  reserve_sats_per_launch=packed)
    if packed and feasible:
        launches = math.ceil(r.N/packed)
        adjusted_launch = launches*r.p.launch_usd_kg*r.p.launch_payload_t*1000/r.N
        result['reserve_adjusted_usd_per_useful_ref_kWyr'] = (
            r.usd_sat-r.usd_launch+adjusted_launch)/adjusted_kWyr
    if fleet_months is not None:
        if r.p.power_mode != 'onboard':
            raise ValueError("Fleet model does not yet support external power")
        if production_per_month is None:
            raise ValueError("Fleet simulation requires an explicit production rate")
        if feasible:
            hazard = -math.log1p(-r.p.afr_bus)-math.log1p(-r.afr_eff)
            result['fleet'] = simulate_fleet(
                r.N, fleet_months, packed, r.p.launch_cadence_yr/12,
                production_per_month, r.p.P_IT_kW*r.duty,
                r.usd_compute+r.usd_bus,
                r.p.launch_usd_kg*r.p.launch_payload_t*1000,
                hazard, max(1, round(r.p.life_yr*12)), r.p.wacc,
                r.p.ops_usd_sat_yr, utilization*workload_efficiency,
                network['efficiency'], replenish)
    return result


def rank_system_designs(designs, scenarios, *, min_feasibility=0.95):
    """Rank a finite candidate set with equal-weight joint system scenarios.

    An infeasible scenario gives an infinite objective; the feasibility
    threshold is also reported. This is conservative screening, not a
    continuous optimizer or calibrated probability model.
    """
    scenarios = list(scenarios)
    if not scenarios or not 0 <= min_feasibility <= 1:
        raise ValueError("Require joint scenarios and a valid threshold")
    results = []
    for d in designs:
        rows = [evaluate_system({**d, **s.get('design', {})}, **s.get('system', {}))
                for s in scenarios]
        probability = sum(r['feasible'] for r in rows)/len(rows)
        costs = [r.get('reserve_adjusted_usd_per_useful_ref_kWyr', math.inf)
                 for r in rows]
        score = sum(costs)/len(costs) if probability >= min_feasibility else math.inf
        results.append(dict(design=d, feasibility=probability, score=score))
    return sorted(results, key=lambda r: r['score'])
