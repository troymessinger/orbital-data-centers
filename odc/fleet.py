"""Monthly fleet cohort simulation, with explicit launch and production constraints."""
import math


def simulate_fleet(target_units, months, units_per_launch, launches_per_month,
                   production_per_month, unit_capacity, unit_capex, launch_cost,
                   annual_hazard, lifetime_months, annual_discount=0.0,
                   annual_ops_per_unit=0.0, utilization=1.0,
                   network_efficiency=1.0, replenish=True):
    """Capacity units may be kW or throughput; output is capacity-years.
    Failures are expected values, launches and manufactured units are integers.
    No shared power satellites or refurbishment modeled here.
    """
    if min(target_units, months, units_per_launch, lifetime_months) <= 0 or any(
            int(x) != x for x in (target_units, months, units_per_launch, lifetime_months)):
        raise ValueError("Positive integer fleet sizes and durations required")
    if min(launches_per_month, production_per_month, unit_capex, launch_cost,
           annual_hazard, annual_discount, annual_ops_per_unit) < 0 or unit_capacity <= 0:
        raise ValueError("Invalid fleet economics")
    if not 0 <= utilization <= 1 or not 0 <= network_efficiency <= 1:
        raise ValueError("Invalid utilization or network efficiency")
    cohorts, rows = [], []
    inventory = production_credit = launch_credit = 0.0
    total_launched = 0
    pv_cost = pv_output = 0.0
    for month in range(int(months)):
        cohorts = [(born, n) for born, n in cohorts if month - born < lifetime_months]
        available = sum(n * math.exp(-annual_hazard * (month-born)/12) for born,n in cohorts)
        production_credit += production_per_month
        production_slots = math.floor(production_credit)
        production_credit -= production_slots
        need = max(0, math.ceil(target_units - (available if replenish else total_launched)))
        # Make to demand: do not manufacture indefinitely once target is reached.
        produced = min(production_slots, max(0, need - int(inventory)))
        inventory += produced
        launch_credit += launches_per_month
        slots = math.floor(launch_credit)
        launch_credit -= slots  # unused launch opportunities expire
        launched = min(need, int(inventory), slots * units_per_launch)
        launches = math.ceil(launched / units_per_launch)
        inventory -= launched
        total_launched += launched
        if launched:
            cohorts.append((month, launched))
        active = available + launched
        # Exact expected survival integral over this month.
        interval = -math.expm1(-annual_hazard / 12) / annual_hazard if annual_hazard else 1/12
        output = active * interval * unit_capacity * utilization * network_efficiency
        cost = produced * unit_capex + launches * launch_cost + active * interval * annual_ops_per_unit
        pv_cost += cost / (1 + annual_discount)**(month/12)
        pv_output += output / (1 + annual_discount)**((month+0.5)/12)
        rows.append(dict(month=month, produced=produced, launched=launched, launches=launches,
                         active=active, inventory=inventory, output=output, cost=cost))
    return dict(monthly=rows, pv_cost=pv_cost, pv_output=pv_output,
                levelized_cost=pv_cost/pv_output if pv_output else math.inf)
