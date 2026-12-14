import math
import unittest
from analyses.a11_thermal_lifecycle import BASE
from odc import evaluate
from odc.thermal import (architectures, capillary_margin, condenser, cooling_fraction,
                         exchanger, lifecycle, properties, tables, transient)


class ThermalStudy(unittest.TestCase):
    def water(self, **kw):
        return evaluate(BASE,thermal_v2=True,fluid='water',loop='single',cp_fluid='same',**kw)

    def test_counterflow(self):
        a,b,l = exchanger(10,0,3)
        self.assertEqual((a,b),(13,3))
        self.assertAlmostEqual(l,10/math.log(13/3))
        self.assertEqual(exchanger(10,10,3),(3,3,3))
        r = evaluate(BASE,thermal_v2=True)
        self.assertAlmostEqual(r.T_hot-r.p.dT_cp_K-r.T_rin,3)
        self.assertAlmostEqual(r.Q_rej,r.UA*r.lmtd)

    def test_properties(self):
        self.assertEqual(len(tables()),6)
        for key in tables():
            for c in range(5,96):
                f=properties(key,273.15+c)
                self.assertGreater(min(f[j] for j in ('rho','k','cp','mu')),0)
                if key!='pgw':
                    self.assertGreater(min(f[j] for j in ('rv','sigma','hfg','muv')),0)
        self.assertAlmostEqual(properties('water',298.15)['rho'],997,delta=.2)
        self.assertLess(properties('water',300)['mu'],properties('water',285)['mu'])
        self.assertGreater(properties('water',300,500000)['rho'],properties('water',300)['rho'])
        with self.assertRaises(ValueError):
            properties('water',270)

    def test_condenser_refinement(self):
        f = properties('ammonia',300)
        a = condenser(f,100,.005,4,.85)
        b = condenser(f,100,.005,8,.85)
        c = condenser(f,100,.005,4,.85,96)
        self.assertAlmostEqual(b[0],2*a[0])
        self.assertEqual(b[1],a[1])
        for i in range(2):
            self.assertTrue(math.isclose(a[i],c[i],rel_tol=.06))

    def test_startup_and_freeze(self):
        r = self.water()
        h = transient(r,idle_fraction=.05,heater_W=6000)
        self.assertLess(transient(r,idle_fraction=.05)['freeze_margin_K'],0)
        self.assertGreater(h['freeze_margin_K'],0)
        self.assertGreater(h['heater_kWh'],0)
        self.assertLess(abs(h['recovery_error_K']),.1)
        self.assertAlmostEqual(transient(r)['min_K'],transient(r,step=5)['min_K'],delta=.15)
        self.assertEqual(transient(r,failed_zones=1)['capacity'],.75)

    def test_reliability_and_cost(self):
        r = self.water()
        self.assertEqual(cooling_fraction(r,0),1)
        self.assertGreater(cooling_fraction(r,5),cooling_fraction(self.water(spares=0),5))
        self.assertGreater(cooling_fraction(r,5),cooling_fraction(self.water(zones=1),5))
        self.assertLess(cooling_fraction(r,5,isolation=0),cooling_fraction(r,5))
        self.assertGreater(lifecycle(r,pump_rate=.2)['cost'],lifecycle(r)['cost'])
        self.assertAlmostEqual(lifecycle(r,utilization=.425)['cost'],2*lifecycle(r)['cost'])
        self.assertTrue(math.isclose(lifecycle(r)['cost'],lifecycle(r,months=600)['cost'],rel_tol=.0001))

    def test_transport(self):
        self.assertEqual(len(list(architectures())),324)
        ref = self.water()
        for kind in ('heat_pipe','loop_heat_pipe'):
            r = self.water(transport=kind)
            self.assertGreater(r.modules,0)
            self.assertLess(r.L_tube,ref.L_tube)
            self.assertGreater(capillary_margin(kind,300),0)
            self.assertAlmostEqual(sum(r.sub.values()),r.m_wet,places=5)

