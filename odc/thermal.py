"""Optional thermal design equations. SI units throughout, temperatures in K."""
import json
import math
from pathlib import Path
from functools import lru_cache
from .constants import FLUIDS


def exchanger(inner_drop, outer_drop, minimum, requested=0):
    """Counterflow. Zero stream temperature change means phase change."""
    if min(inner_drop, outer_drop) < 0 or minimum <= 0:
        raise ValueError("Invalid exchanger temperatures")
    hot = max(requested, minimum, minimum + inner_drop - outer_drop)
    cold = hot + outer_drop - inner_drop
    lmtd = hot if abs(hot-cold) < 1e-9 else (hot-cold)/math.log(hot/cold)
    return hot, cold, lmtd


def condenser(fl, flux, diameter, length, quality, cells=12):
    """Lockhart-Martinelli/Chisholm friction, Shah (1979) condensation.
    Uniform heat per length, no gravity or acceleration recovery.
    """
    if min(flux, diameter, length, cells) <= 0 or not 0 < quality <= 1:
        raise ValueError('Invalid condenser geometry or quality')
    re = flux*diameter/fl['mu']
    pr = fl['mu']*fl['cp']/fl['k']
    h0 = .023*re**.8*pr**.4*fl['k']/diameter
    reduced = fl['P']/fl['Pc']
    if not 0 < reduced < 1:
        raise ValueError('Invalid reduced pressure')
    def grad(g, rho, mu):
        reynolds = g*diameter/mu
        turbulent = reynolds >= 2300
        f = .3164/reynolds**.25 if turbulent else 64/reynolds
        return f*g*g/(2*rho*diameter), turbulent
    dp = inv = 0
    for i in range(cells):
        x = quality*(i+.5)/cells
        a, tl = grad(flux*(1-x), fl['rho'], fl['mu'])
        b, tv = grad(flux*x, fl['rv'], fl['muv'])
        c = ((5,12),(10,20))[tl][tv]
        dp += a + c*math.sqrt(a*b) + b
        inv += 1/(h0*((1-x)**.8 + 3.8*x**.76*(1-x)**.04/reduced**.38))
    return dp*length/cells, cells/inv


def architectures():
    """Enumerate every supported radiator and isolated electronics loop."""
    modes = [(f,m) for f,v in FLUIDS.items() for m in ('single','twophase')
             if m == 'single' or v['hfg']]
    for f,m in modes:
        for inner,im in modes:
            if inner == 'ammonia':
                continue
            for transport in ('pumped','heat_pipe','loop_heat_pipe'):
                if inner == f and im == m:
                    yield dict(fluid=f, loop=m, cp_fluid='same', cp_loop=im, transport=transport)
                yield dict(fluid=f, loop=m, cp_fluid=inner, cp_loop=im, transport=transport)


@lru_cache(maxsize=1)
def tables():
    return json.loads(Path(__file__).with_name('thermal_data.json').read_text())


def properties(key, T, pressure=None):
    """Interpolate at T, then in liquid overpressure (Pa). Never extrapolate."""
    if not 278.15 <= T <= 368.15:
        raise ValueError('Outside property grid (5–95 C)')
    x = (T-278.15)/5
    i = min(int(x),17)
    a,b = tables()[key][i:i+2]
    vals = [u+(v-u)*(x-i) if u is not None and v is not None else None
            for u,v in zip(a,b)]
    p = vals[0]
    w = 0 if pressure is None else (pressure-p)/1e6
    if not 0 <= w <= 1:
        raise ValueError('Liquid pressure outside grid')
    fl = FLUIDS[key].copy()
    fl.update(P=p, hfg=vals[5], rv=vals[6], muv=vals[7], sigma=vals[8])
    for j,k in enumerate(('rho','cp','mu','k')):
        fl[k] = vals[j+1]*(1-w)+vals[j+9]*w
    if key == 'r1233':
        fl['sigma'] = .06112*(1-T/439.60)**1.27
    if key == 'hfe':
        fl['sigma'] = .0108*((442.15-T)/144)**1.26
        fl.update(name='Novec 649 proxy', Pc=1869000., M=.31604)
    return fl


def hardware(p, heat, lmtd, pump_mass):
    """Screening allowances, no vendor sizing implied."""
    n = p.zones
    ua = heat/lmtd if lmtd else 0
    # Parallel heat transport modules sized to an assumed qualified power.
    capacity, kg, cost, drop = {'pumped':(0,0,0,0),
        'heat_pipe':(500,.12,600,3), 'loop_heat_pipe':(2500,.65,3500,5)}[p.transport]
    count = n*math.ceil(heat/(n*capacity)) if capacity else 0
    trains = 2 if lmtd else 1
    spares = trains*p.spares
    extra = ua/1500 + (n-1)*1.2 + (spares+trains-1)*pump_mass + count*kg
    price = ua*5 + (n-1)*3500 + (spares+trains-1)*(p.pump_usd_fixed+p.pump_usd_per_kW*heat/1000)+count*cost
    return extra, price, ua, count, drop


def capillary_margin(kind, T):
    """Pa available after wick and vapor losses in one rated ammonia module."""
    if kind == 'pumped':
        return math.inf
    f = properties('ammonia', T)
    # W, vapor line m, wick m, effective pore radius m, permeability m²,
    # wick flow area m², vapor diameter m. Fully wetting, zero static head.
    q,L,l,r,K,A,d = {'heat_pipe':(500,1,.8,3e-5,3e-9,1.5e-4,.014),
                     'loop_heat_pipe':(2500,5,.005,2e-6,1e-13,.012,.016)}[kind]
    mdot = q/f['hfg']
    wick = f['mu']*l*mdot/(K*A*f['rho'])
    g = 4*mdot/(math.pi*d*d)
    re = g*d/f['muv']
    vapor = (.3164/re**.25 if re>2300 else 64/re)*L/d*g*g/(2*f['rv'])
    return 2*f['sigma']/r - wick - vapor


def transient(r, step=30, shutdown_s=3600, heater_W=None, idle_fraction=.02,
              failed_zones=0):
    """Lumped cold-end equivalent. Track heat over eclipse, safe mode and ramp."""
    if step <= 0 or shutdown_s < 0 or not 0 <= idle_fraction <= 1:
        raise ValueError('Invalid transient inputs')
    p = r.p
    if not 0 <= failed_zones <= p.zones:
        raise ValueError('Invalid number of failed zones')
    heater = p.reserve_W if heater_W is None else heater_W
    if heater < 0:
        raise ValueError('Invalid heater')
    # Estimate coupled thermal capacitance of panels, fluid and cold plates.
    cap = (900*(r.m_facesheet+r.m_tubes+r.sub['Cold plates'])+
           r.m_fluid*properties(p.fluid,r.T_rout)['cp'])
    active = 1-failed_zones/p.zones
    limit = FLUIDS[p.fluid]['Tmin']
    if r.sepInner:
        limit = max(limit, FLUIDS[p.cp_fluid]['Tmin']-(r.T_hot-
                    (0 if r.innerTwo else p.dT_cp_K)-r.T_rout))
    # Use nominal energy balance to calibrate the equivalent emitting temperature.
    absorb = r.A_rad*r.qAbs
    coef = len(r.F_sides)*r.eta_fin*p.eps*5.670374419e-8*r.A_rad
    offset = ((r.Q_rej+absorb)/coef)**.25-r.T_rout
    temp = r.T_rout
    low = high = temp
    energy = elapsed = 0
    trace = []
    for mode, duration in [('sun',300),('eclipse',r.t_max),('shutdown',shutdown_s),
                           ('startup',300),('recovery',600)]:
        t = 0
        while t < duration:
            dt = min(step,duration-t)
            load = {'sun':1,'eclipse':float(p.ecl_strategy=='ride'),'shutdown':0,
                    'startup':(t+dt/2)/duration,'recovery':1}[mode]
            power = r.P_house + load*max(0,active*r.Q_rej-r.P_house)
            env = absorb*(.7 if mode=='eclipse' else 1)
            full = max(0,active*(coef*(temp+offset)**4-env))
            # Variable rejection with a nonzero standby loss and finite authority.
            reject = min(full,max(idle_fraction*full,power+(temp-r.T_rout)*cap/90))
            heat = min(heater,max(0,(limit+2-temp)*cap/dt + reject-power))
            temp += (power+heat-reject)*dt/cap
            low,high = min(low,temp),max(high,temp)
            energy += heat*dt
            t += dt
            elapsed += dt
        trace.append((mode,elapsed,temp-273.15,energy/3.6e6))
    return dict(min_K=low,max_K=high,freeze_margin_K=low-limit,
                heater_kWh=energy/3.6e6,trace=trace,
                recovery_error_K=temp-r.T_rout,capacity=active)


def cooling_fraction(r, years, pump_rate=.04, leak_rate=.004, common_rate=.002,
                     isolation=.98, module_rate=.005):
    """Expected deliverable fraction. Constant hazards per year, no repair."""
    if min(years,pump_rate,leak_rate,common_rate,module_rate)<0 or not 0<=isolation<=1:
        raise ValueError('Invalid hazard inputs')
    p = r.p
    trains = 1+int(r.sepInner)
    # Parallel independent pumps per train. All trains must operate.
    pump = 1-(-math.expm1(-pump_rate*years))**(1+p.spares)
    impact = -math.log(p.pnp_target)/p.life_yr
    leaks = impact + p.zones*leak_rate
    common = common_rate + leaks*(1-isolation)
    local = leaks*isolation/p.zones
    if r.modules:
        local += module_rate
    return pump**trains * math.exp(-(common+local)*years)


def lifecycle(r, utilization=.85, network_efficiency=.95, months=None, **hazards):
    """PV dollars per PV useful reference kW-year, per commissioned satellite."""
    p = r.p
    if r.viol or not 0 < utilization <= 1 or not 0 < network_efficiency <= 1:
        raise ValueError('Require feasible design and positive efficiency fractions')
    count = round(12*p.life_yr) if months is None else months
    if count < 1:
        raise ValueError('Invalid integration grid')
    dt = p.life_yr/count
    cost = r.usd_sat-r.usd_ops
    output = 0
    for i in range(count):
        t = (i+.5)*dt
        pv = dt/(1+p.wacc)**t
        cost += pv*p.ops_usd_sat_yr
        fraction = cooling_fraction(r,t,**hazards)*((1-r.afr_eff)*(1-p.afr_bus))**t
        output += pv*fraction*p.P_IT_kW*r.duty*utilization*network_efficiency
    return dict(cost=cost/output if output else math.inf,pv_usd=cost,
                pv_useful_kWyr=output,cooling_eol=cooling_fraction(r,p.life_yr,**hazards))

