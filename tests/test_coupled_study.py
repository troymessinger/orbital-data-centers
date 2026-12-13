import json
import math
from pathlib import Path
import subprocess
import unittest

from odc import evaluate, preset
from odc.study import evaluate_system


def scenario(rate, beta=75, energy=25):
    return evaluate_system(preset('baseline'), beta_deg=beta, nodes=64,
                           gradient_bytes=1e9, size_ring=True, link_Gbps=rate,
                           switch_pJ_bit=energy, utilization=.85,
                           mass_growth=.1, volume_growth=.1)


class CoupledStudy(unittest.TestCase):
    def test_heat_and_communication_trade(self):
        low, high = scenario(100), scenario(4000)
        self.assertEqual(high['switch_W'], 200)
        self.assertGreater(high['network']['efficiency'], low['network']['efficiency'])
        for key in ('P_comms', 'Q_rej', 'A_rad', 'A_sa', 'm_wet'):
            self.assertGreater(high['spacecraft'][key], low['spacecraft'][key])
        off = scenario(4000, energy=0)['spacecraft']
        self.assertGreater(high['spacecraft'].Q_rej - off.Q_rej, 199)
        self.assertLess(scenario(4000, beta=0)['useful_ref_kWyr'], high['useful_ref_kWyr'])

    def test_paired_terminals_and_invalid_inputs(self):
        self.assertEqual(scenario(1800)['spacecraft'].n_term, 6)
        for rate in (0, -1, math.inf):
            with self.assertRaises(ValueError):
                scenario(rate)
        with self.assertRaises(ValueError):
            scenario(100, energy=-1)
        self.assertFalse(evaluate_system(preset('baseline'), nodes=1000000)['feasible'])

    def test_coupled_js(self):
        cases = [scenario(rate, beta)['spacecraft'] for rate in (100, 1800, 4000)
                 for beta in (0, 75)]
        keys = ['Q_rej', 'A_rad', 'A_sa', 'm_wet', 'duty', 'n_term', 'P_comms']
        js = """const model=require('./reference/model.js');
        const {inputs,keys}=JSON.parse(require('fs').readFileSync(0,'utf8'));
        console.log(JSON.stringify(inputs.map(p=>{
          const r=model.evaluate(p);return keys.map(k=>r[k]);
        })));"""
        rows = json.loads(subprocess.check_output(['node','-e',js],
            cwd=Path(__file__).resolve().parents[1],
            input=json.dumps(dict(inputs=[x.p for x in cases], keys=keys)), text=True))
        for row, case in zip(rows, cases, strict=True):
            for key, value in zip(keys, row, strict=True):
                self.assertTrue(math.isclose(case[key], value, rel_tol=1e-9), key)

    def test_area_basis_and_screen(self):
        r = evaluate(preset('spacex'))
        self.assertAlmostEqual(r.A_wet*r.q_wet, r.p.chip_TDP_W*r.pw)
        self.assertAlmostEqual(r.A_wet, r.p.die_area_cm2*1e-4*r.p.wet_area_factor)
        self.assertGreater(r.q_wet, .8*r.q_chf)
        self.assertTrue(any('CHF' in violation for violation in r.viol))

    def test_isothermal_radiator_energy_balance(self):
        from scipy.constants import Stefan_Boltzmann
        r = evaluate(preset('spacex'))
        self.assertTrue(r.twoPhase)
        surface_K = r.T_rin - r.dT_film
        outgoing = len(r.F_sides)*r.eta_fin*r.p.eps*Stefan_Boltzmann*surface_K**4
        self.assertTrue(math.isclose((outgoing-r.qAbs)*r.A_rad, r.Q_rej, rel_tol=1e-6))
        self.assertTrue(math.isclose(r.P_gen-r.P_thr*r.p.thr_eff, r.Q_rej, rel_tol=1e-6))
