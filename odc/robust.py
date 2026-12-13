"""Explicit scenario evaluation; no claim of calibrated probability distributions."""
import math
import numpy as np
from .model import evaluate


def scenario_score(design, scenarios, alpha=0.95, risk_weight=0.0,
                   min_feasibility=0.95, failure_cost=math.inf):
    """Equal-weight joint scenarios; failure_cost is an explicit USD/kW-year penalty.
    Infinite penalty excludes any candidate with an infeasible scenario from
    finite risk-adjusted rankings. Use identical scenarios for all candidates.
    """
    if not 0 <= alpha < 1 or not 0 <= min_feasibility <= 1 or risk_weight < 0:
        raise ValueError("Invalid risk parameters")
    if failure_cost < 0 or math.isnan(failure_cost):
        raise ValueError("Invalid failure cost")
    costs, feasible = [], []
    for scenario in scenarios:
        r = evaluate({**design, **scenario})
        ok = not r.get('infeasible') and not r.viol and math.isfinite(r.usd_per_kWyr)
        feasible.append(ok)
        costs.append(r.usd_per_kWyr if ok else failure_cost)
    if not costs:
        raise ValueError("At least one scenario required")
    costs = np.asarray(costs)
    probability = float(np.mean(feasible))
    mean = float(np.mean(costs))
    # Fractional weight for the final observation in the empirical upper tail.
    tail_n = (1 - alpha) * len(costs)
    ordered = np.sort(costs)[::-1]
    whole = int(tail_n)
    fraction = tail_n - whole
    tail_sum = float(np.sum(ordered[:whole]))
    if fraction > 0:
        tail_sum += fraction * float(ordered[whole])
    cvar = tail_sum / tail_n
    objective = mean + risk_weight * cvar if risk_weight else mean
    if probability < min_feasibility:
        objective = math.inf
    return dict(objective=objective, mean=mean, cvar=cvar,
                feasibility=probability, scenario_count=len(costs))


def rank_candidates(designs, scenarios, **risk):
    """Discrete robust optimization over an explicit set of candidate designs."""
    scenarios = list(scenarios)
    ranked = [(design, scenario_score(design, scenarios, **risk)) for design in designs]
    return sorted(ranked, key=lambda item: item[1]['objective'])
