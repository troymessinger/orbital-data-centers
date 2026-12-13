# 09 — Separate power satellites: beaming power to generic compute satellites

The idea: build the power plant once, as long-lived power satellites (15 years), and let compute satellites be
small, generic and refreshed with each chip generation, the way a data center plugs into the grid. Three ways to
deliver the power were added to the model as `power_mode`:

* **laser**: power satellite array → DC → diode lasers (~808 nm, 45 % wall-plug) → GaAs laser power converters
  (55 % system) on the compute satellite. This is the architecture Star Catcher and Aetherflux are pursuing.
* **microwave**: array → DC → 5.8 GHz GaN phased array (65 %) → rectenna (80 %). Long wavelength means big apertures
  and close formation.
* **mirror**: thin-film mirrors (0.2 kg/m²) reflect extra sunlight onto the compute satellite's own, smaller array
  (onto the rear face of bifacial cells; see below). Star Catcher's network similarly delivers concentrated light to
  clients' existing panels.
  No conversion losses, but sunlight diverges at the Sun's 9.3 mrad, so mirrors must fly within about 1 km, and
  the array runs hot under concentration.

The compute satellite's receiver radiates its own conversion loss from both faces (like a solar array does), so the
compute satellite's coolant loop and radiator are unchanged. Power satellites carry arrays, transmitters, a radiator
for transmitter waste heat, apertures and a bus; they are sized for pooled demand (90 % of peak, since not every
client peaks at once) plus 10 % spares, shared by 4 clients, amortised over 15 years, and launched at the same $/kg.
Each design below is re-optimised (SLSQP) including formation range, aperture or concentration.

## Results (SpaceX-aligned inputs, 5-year compute life)

| Mode | $/kW-yr | Space ÷ ground | kW/sat | Tj °C | Compute sat kg | Power-sat kg per client | System kg/kW | Receiver / array m² | Power-sat array or mirror m² | Power-sat radiator m² | Beam capture | Sunlight → compute DC | Range km | Violations |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Onboard solar | 9,530 | 1.44× | 111 | 63 | 1,751 | 0 | 15.7 | 472 | 0 | 0 | — | 18.2 % | — | — |
| Laser beaming | 11,966 | 1.80× | 111 | 63 | 1,493 | 5,859 | 66.0 | 94 | 2,094 | 413 | 95 % | 4.1 % | 1.0 | — |
| Microwave beaming | 11,284 | 1.70× | 143 | 64 | 1,762 | 4,837 | 46.1 | 92 | 1,277 | 81 | 95 % | 8.6 % | 0.5 | — |
| Mirror (concentrated sunlight) | 9,284 | 1.40× | 111 | 61 | 1,576 | 99 | 15.1 | 265 | 0 | 0 | 95 % | 11.6 % | 0.3 | — |

![cost by mode](../figures/09a_power_modes_cost.png)

## Efficiency chain for the electrical beams

| Mode | Array (sun → DC) | PMAD | Transmitter | Capture | Receiver | DC → DC | Sunlight → compute DC | Power-sat array m²/kW | Power-sat radiator m²/kW |
|---|---|---|---|---|---|---|---|---|---|
| Laser beaming | 18.2 % | 95 % | 45 % | 95 % | 55 % | 23.5 % | 4.1 % | 18.8 | 3.71 |
| Microwave beaming | 18.2 % | 95 % | 65 % | 95 % | 80 % | 49.4 % | 8.6 % | 8.9 | 0.57 |

Onboard needs 4.2 m² of array per kW. Each conversion in the beam chain turns a large share of its input
into heat that needs its own radiator, so the power satellites need about
2.1× (microwave) to
4.4× (laser) the collecting area of onboard solar,
plus radiators at the cool temperatures diode lasers need. (For the mirror row, "sunlight → compute DC" is for the
reflected light only; direct sunlight on the array converts as onboard.)

## The grid argument: chips refreshed faster than the power plant wears out

Compute-satellite life (chip refresh) varies; power satellites stay at 15 years. Each point is re-optimised.

| Mode | 2-yr compute life | 3-yr compute life | 5-yr compute life | 7-yr compute life |
|---|---|---|---|---|
| Onboard solar | 21,861 | 15,005 | 9,531 | 7,195 |
| Laser beaming | 24,139 | 17,327 | 11,959 | 9,762 |
| Microwave beaming | 22,837 | 16,393 | 11,282 | 9,190 |
| Mirror (concentrated sunlight) | 21,235 | 14,611 | 9,321 | 6,991 |

![refresh](../figures/09b_refresh_interval.png)

## How good would laser beaming have to get?

Laser-beamed cost relative to onboard as the DC-to-DC efficiency improves (transmitter and receiver scaled together),
for three power-satellite lives. Break-even: 10-yr power satellites: not reached below 80 %, 15-yr power satellites: not reached below 80 %, 25-yr power satellites: not reached below 80 %.

It never quite breaks even, even at 80 % DC-to-DC and 25-year power satellites. Two reasons. The power satellite
carries its own full-size array **plus** transmitters, apertures and radiators, so it duplicates hardware rather than
moving it. And the compute satellite still carries a receiver, replaced with every chip refresh: at an assumed
$2/W for GaAs laser converters, the receiver costs more per watt than the $0.50/W silicon array it replaces. Laser
beaming needs cheap receivers as much as it needs efficiency.

![laser breakeven](../figures/09c_laser_breakeven.png)

## Mirrors: concentration is limited by array temperature

![mirror](../figures/09d_mirror_concentration.png)

## What this says

1. **Beaming electricity loses to onboard solar.** A solar array is already the cheapest, lightest way to turn
   sunlight into DC, and it radiates its own waste heat for free. A laser or microwave link adds two more
   conversions at roughly 45–80 % each, so the power satellites need about 2× (microwave) to 4.5× (laser) the array
   area of onboard solar, plus radiators for the transmitter losses. Laser beaming optimises to $11,966/kW-yr and microwave to
   $11,284/kW-yr, against $9,530 for onboard solar.
2. **The grid analogy breaks on efficiency, not on lifetime.** The ground grid works because transmission loses a few
   percent. Here the "transmission" loses half (microwave) to three quarters (laser) of the DC. A 15-year power
   satellite does not pay for that. Refreshing chips faster does help the grid model, as the analogy predicts: laser
   beaming goes from about 26 % more expensive than onboard at a 5-year refresh to about 10 % at 2 years, and
   microwave from 18 % to 4 %. But neither crosses over.
3. **Mirrors are the exception.** Reflecting sunlight has no conversion loss, and a 0.2 kg/m² mirror is far lighter
   and cheaper than an array. Concentrating 2.2 suns onto a smaller compute array optimises to
   $9,284/kW-yr (1.40× ground vs 1.44× onboard). Limits: arrays
   heat up under concentration (cell temperature caps it near 2–3 suns without active cooling), and reflected
   sunlight spreads at 9.3 mrad, so mirrors must fly within about 1 km of the compute satellite.
   Geometry that works: in a dawn-dusk orbit the Sun is roughly normal to the orbit plane. Mirrors fly on the
   anti-Sun side, offset out of the array's shadow, and bounce light almost straight back onto the **rear face of
   bifacial cells** (heterojunction silicon, which SpaceX is tooling up for, is naturally ~90 % bifacial). The model's
   0.85 mirror factor is that bifaciality times a near-normal incidence. Radiation pressure on a 0.2 kg/m² mirror is
   about 3×10⁻⁵ m/s², but it points mostly out of the orbit plane, which in relative orbital motion only shifts the
   mirror's equilibrium position by about 30 m rather than demanding continuous thrust.
4. **Where beaming could still win** is outside this cost model: power on demand for satellites whose load is spiky,
   tiny compute satellites that cannot carry large wings, operation through eclipse from power satellites in
   different orbits, or receivers that are actively cooled at much higher flux. For a steady GW-scale compute
   fleet, generating power where it is used wins.
