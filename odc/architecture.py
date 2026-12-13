"""First-order architecture disciplines for exploratory studies.

All inputs are SI unless explicitly named otherwise. These functions are
independent screening models, not calibrated flight predictions.
"""
import math


def eclipse_fraction(alt_km, beta_deg, earth_radius_km=6371.0):
    """Circular orbit, cylindrical Earth shadow; no penumbra."""
    if alt_km <= 0 or not -90 <= beta_deg <= 90:
        raise ValueError("Invalid orbit geometry")
    ratio = earth_radius_km / (earth_radius_km + alt_km)
    beta = math.radians(beta_deg)
    if abs(math.sin(beta)) >= ratio:
        return 0.0
    return math.acos(math.sqrt(1 - ratio**2) / math.cos(beta)) / math.pi


def thermal_area(heat_W, surface_K, emissivity=0.9, faces=2,
                 absorbed_W_m2=0.0, efficiency=1.0):
    """Isothermal loop area; absorbed heat is per unit planform area."""
    if heat_W < 0 or surface_K <= 0 or not 0 < emissivity <= 1 or not 0 < efficiency <= 1 or faces not in (1, 2) or absorbed_W_m2 < 0:
        raise ValueError("Invalid thermal inputs")
    flux = faces * efficiency * emissivity * 5.670374e-8 * surface_K**4 - absorbed_W_m2
    return heat_W / flux if flux > 0 else math.inf


def multi_loop_area(loops):
    """Independent temperature-grade loops, each described by thermal_area kwargs."""
    areas = [thermal_area(**loop) for loop in loops]
    return {"areas_m2": areas, "total_m2": sum(areas)}


def euler_buckling_margin(length_m, E_Pa, I_m4, load_N, K=2.0):
    """Ideal straight column; K=2 fixed-free. No local buckling or imperfections."""
    if min(length_m, E_Pa, I_m4, load_N, K) <= 0:
        raise ValueError("Positive structural inputs required")
    return math.pi**2 * E_Pa * I_m4 / (K * length_m)**2 / load_N - 1


def allreduce_efficiency(nodes, gradient_bytes, link_Gbps, compute_s,
                         hop_latency_s=0.0, contention=1.0):
    """Ring all-reduce, full-duplex effective bottleneck bandwidth, no overlap."""
    if nodes < 1 or int(nodes) != nodes or gradient_bytes < 0 or min(link_Gbps, compute_s) <= 0 or hop_latency_s < 0 or contention < 1:
        raise ValueError("Invalid network inputs")
    communication = (2 * (nodes - 1) / nodes * gradient_bytes * 8 /
                     (link_Gbps * 1e9) * contention + 2 * (nodes - 1) * hop_latency_s)
    return {"communication_s": communication,
            "efficiency": compute_s / (compute_s + communication)}


def useful_compute(peak_per_s, utilization, availability, network_efficiency,
                   workload_efficiency=1.0):
    """Delivered throughput in the same units as peak_per_s."""
    factors = (utilization, availability, network_efficiency, workload_efficiency)
    if peak_per_s < 0 or any(not 0 <= f <= 1 for f in factors):
        raise ValueError("Invalid compute factors")
    return peak_per_s * math.prod(factors)


def survival(years, annual_hazards):
    """Independent constant hazards in failures per year, not annual probabilities."""
    if years < 0 or any(h < 0 for h in annual_hazards):
        raise ValueError("Negative exposure or hazard")
    return math.exp(-years * sum(annual_hazards))


def packing_with_growth(payload_kg, fairing_m3, mass_kg, volume_m3,
                        mass_growth=0.0, volume_growth=0.0):
    """Integer capacity under specified growth reserves; no geometric fit claim."""
    if min(payload_kg, fairing_m3, mass_kg, volume_m3) <= 0 or min(mass_growth, volume_growth) < 0:
        raise ValueError("Invalid packing inputs")
    return math.floor(min(payload_kg / (mass_kg * (1 + mass_growth)),
                          fairing_m3 / (volume_m3 * (1 + volume_growth))))
