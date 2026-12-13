"""Run every analysis in order (about 10 minutes on a laptop). Results go to results/ and figures/.
Analysis 03 must run before 04-08: it writes results/best_design_cost.json, which they start from."""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding='utf-8')   # Windows consoles: allow °C, m², →
except Exception:
    pass
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'analyses'))
os.chdir(os.path.join(HERE, 'analyses'))

for name in ['a01_validate_against_js', 'a02_spacex_vs_baseline', 'a03_optimizer_comparison', 'a04_shadow_prices',
             'a05_pareto_nsga2', 'a06_monte_carlo', 'a07_hot_vs_cool_chips', 'a08_scenarios', 'a09_power_beaming']:
    t = time.time()
    print(f'=== {name}')
    importlib.import_module(name).main()
    print(f'    {time.time() - t:.0f} s')
