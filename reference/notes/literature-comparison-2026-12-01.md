# Orbital data centers: our model vs published analyses (2026-12-01)

| Analysis | Mass per kW | Cost vs ground | Launch view | Notes |
|---|---|---|---|---|
| **Our model** (optimum, 2030 case) | 16.9 kg/kW wet | 1.82× today; ~1.5–1.6× by 2030–35 | Below ~$100/kg, launch is <3% of cost | Radiator panels 1.7 kg/m², two-sided, ~1.15 m²/kW |
| BCG (2026) | 50% lighter satellites in 5–10 yr scenario | 2.5–3× today; ~1.5× in a decade; 1.1–1.2× aggressive | ~1/5 of TCO; $1,500/kg today → ~$100/kg | GPUs ~half of TCO; cooling TRL 6, maintenance TRL 4–5; 10–15% of AI DC market by 2040 |
| Turyshev, JPL (arXiv:2604.27197) | 29.4 kg/kW power+thermal; 34–59 kg/kW total | Launch+build must be $250–1,000/kg | 3.4–13.5× below Falcon 9 price needed | 2,500 m² radiator per MW (5 kg/m², 77 °C, 150 W/m² environment) |
| McCalip (via IEEE Spectrum) | ~30 kg/kW (30,000 t per GW) | ~3× ($51.1B vs $16B per GW, 5 yr) | n/a | 4,300 satellites per GW |
| Google Suncatcher (arXiv:2511.19468) | n/a | Launch+ops ≈ ground energy cost at ≲$200/kg (mid-2030s) | ≲$200/kg by mid-2030s | TPUs survived 15 krad without hard failure |
| SpaceX / Musk | ~10 kg/kW (100 kW per ton) | "most economically compelling" by ~2028 | $10–100/kg | |

## Cross-check
Re-running our model with literature radiator assumptions:
- Commercial panels (~4.5 kg/m²): 21.0 kg/kW, 1.68×.
- One-sided, 150 W/m² environment, commercial panels: 42 kg/kW, 2.26× — inside Turyshev's 34–59 range.
The gap between analyses is assumptions (radiator panel areal mass, sides, environment), not physics.

## Where we differ from the literature
- Our radiator panel areal mass (1.7 kg/m²) is optimistic vs commercial 3.5–4.9 kg/m²; research designs reach <2.
- We favour cool chips (60–67 °C) for reliability; Turyshev and others favour hot electronics for mass.
- We find launch below ~$100/kg nearly irrelevant; BCG agrees launch is ~1/5 of TCO; SemiAnalysis reports launch as the largest capex driver ($1.6M of $3.1M datacenter capital cost).
