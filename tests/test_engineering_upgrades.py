import math
import unittest
from unittest.mock import patch
from odc import evaluate, preset
from odc.model import AttrDict
from odc.optimize import smooth_metric, margins
from odc.architecture import (eclipse_fraction, thermal_area, multi_loop_area,
                              euler_buckling_margin, allreduce_efficiency,
                              useful_compute, survival, packing_with_growth)
from odc.robust import scenario_score
from odc.fleet import simulate_fleet
from odc.study import evaluate_system


class EngineeringTests(unittest.TestCase):
    def test_eclipse(self):
        self.assertAlmostEqual(eclipse_fraction(600, 0), math.asin(6371/6971)/math.pi)
        self.assertEqual(eclipse_fraction(600, 90), 0)

    def test_thermal(self):
        a = thermal_area(1000, 300)
        self.assertAlmostEqual(a, 1000/(2*.9*5.670374e-8*300**4))
        self.assertAlmostEqual(multi_loop_area([dict(heat_W=1000, surface_K=300)]*2)['total_m2'], 2*a)
        self.assertTrue(math.isinf(thermal_area(1000, 300, absorbed_W_m2=2000)))

    def test_structure(self):
        self.assertAlmostEqual(euler_buckling_margin(1, 1, 1, math.pi**2/4), 0)

    def test_network(self):
        self.assertEqual(allreduce_efficiency(1, 1e9, 100, 1)['efficiency'], 1)
        self.assertAlmostEqual(allreduce_efficiency(2, 1e9, 8, 1)['efficiency'], .5)
        self.assertEqual(useful_compute(100, .5, .8, .5), 20)

    def test_survival_packing(self):
        self.assertAlmostEqual(survival(2, [.1, .2]), math.exp(-.6))
        self.assertEqual(packing_with_growth(5402, 100, 100, 1, mass_growth=.01), 53)

    def test_fleet(self):
        r = simulate_fleet(2, 12, 2, 1, 2, 100, 0, 0, 0, 12)
        self.assertAlmostEqual(r['pv_output'], 200)
        self.assertEqual(sum(row['launched'] for row in r['monthly']), 2)
        self.assertEqual(sum(row['produced'] for row in r['monthly']), 2)

    def test_integrated_system(self):
        r = evaluate_system(preset('baseline'), beta_deg=90, nodes=2,
                            gradient_bytes=1e9, link_Gbps=8, compute_s=1,
                            mass_growth=.1, utilization=.8)
        self.assertFalse(r['spacecraft'].get('infeasible'))
        self.assertEqual(r['spacecraft'].f_avg, 0)
        self.assertAlmostEqual(r['workload_factor'], .4)
        self.assertLessEqual(r['reserve_sats_per_launch'], r['spacecraft'].sats_per_launch)

    def test_risk(self):
        with patch('odc.robust.evaluate', side_effect=[
            AttrDict(viol=[], usd_per_kWyr=10),
            AttrDict(viol=[], usd_per_kWyr=20),
            AttrDict(viol=['bad'])]):
            r = scenario_score({}, [{}, {}, {}], alpha=.5, risk_weight=1,
                               min_feasibility=.5, failure_cost=50)
        self.assertAlmostEqual(r['feasibility'], 2/3)
        self.assertAlmostEqual(r['cvar'], 40)

    def test_baseline_convergence_and_cost(self):
        r = evaluate(preset('spacex'))
        self.assertFalse(r.get('infeasible'), r.get('infeasible'))
        self.assertLess(r.convergence_residual, 1e-7)
        self.assertEqual(r.launches_total, r.launches)
        self.assertAlmostEqual(r.usd_sat, r.usd_compute+r.usd_bus+r.usd_launch+r.usd_ops)
        self.assertIn('safe_coolant', margins(r))

    def test_power_objective(self):
        r = evaluate(preset('spacex'), power_mode='mirror')
        self.assertFalse(r.get('infeasible'), r.get('infeasible'))
        self.assertGreater(r.N_power, 0)
        self.assertEqual(r.launches_total, r.launches + r.launches_power)
        self.assertAlmostEqual(r.usd_power_ops, r.p.ps_ops_usd_yr*r.p.life_yr*r.N_power/r.N)
        spl = min(r.payload_eff_t*1000/r.m_wet, r.p.fairing_m3/r.V_stow)
        relaxed = r.p.launch_usd_kg*r.p.launch_payload_t*1000/spl
        self.assertAlmostEqual(smooth_metric(r, 'cost'),
            (r.usd_sat-r.usd_launch+relaxed)/r.kWyr)
        self.assertEqual(smooth_metric(r, 'mass'), r.kg_per_kW_system)


if __name__ == '__main__':
    unittest.main()
