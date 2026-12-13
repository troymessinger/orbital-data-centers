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
| Onboard solar | 9,620 | 1.45× | 111 | 60 | 1,816 | 0 | 16.3 | 471 | 0 | 0 | — | 18.2 % | — | — |
| Laser beaming | 12,171 | 1.83× | 111 | 60 | 1,594 | 5,846 | 66.9 | 93 | 2,089 | 412 | 95 % | 4.1 % | 1.0 | — |
| Microwave beaming | 10,274 | 1.55× | 253 | 69 | 3,188 | 4,671 | 31.1 | 164 | 2,276 | 144 | 95 % | 8.6 % | 0.2 | — |
| Mirror (concentrated sunlight) | 9,458 | 1.43× | 111 | 60 | 1,704 | 78 | 16.1 | 301 | 0 | 0 | 95 % | 12.2 % | 0.3 | — |

![cost by mode](../figures/09a_power_modes_cost.png)

## Efficiency chain for the electrical beams

| Mode | Array (sun → DC) | PMAD | Transmitter | Capture | Receiver | DC → DC | Sunlight → compute DC | Power-sat array m²/kW | Power-sat radiator m²/kW |
|---|---|---|---|---|---|---|---|---|---|
| Laser beaming | 18.2 % | 95 % | 45 % | 95 % | 55 % | 23.5 % | 4.1 % | 18.8 | 3.71 |
| Microwave beaming | 18.2 % | 95 % | 65 % | 95 % | 80 % | 49.4 % | 8.6 % | 9.0 | 0.57 |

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
| Onboard solar | 22,079 | 15,141 | 9,620 | 7,257 |
| Laser beaming | 24,446 | 17,581 | 12,164 | 10,040 |
| Microwave beaming | 22,255 | 15,648 | 10,404 | 8,155 |
| Mirror (concentrated sunlight) | 21,516 | 14,874 | 9,458 | 7,167 |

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

## Interpretation

| Architecture | Screening | Cost per kW-year |
|---|---|---|
| Onboard solar | Pass | $9,620 |
| Laser beaming | Pass | $12,171 |
| Microwave beaming | Pass | $10,274 |
| Mirror (concentrated sunlight) | Pass | $9,458 |

Mirror (concentrated sunlight) has the lowest cost among the 4 passing designs.

The comparison includes power satellite hardware, launches and operations. Laser and microwave
systems lose energy during conversion and transmission. Mirror concentration increases array
temperature. The sweeps illustrate sensitivity to these assumptions. A cost crossover alone does
not establish thermal feasibility, formation stability or continuous service.
