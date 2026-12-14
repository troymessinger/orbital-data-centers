"""Build compact saturation and compressed-liquid tables with CoolProp."""
import json
from pathlib import Path

FLUID_NAMES = dict(water='Water', ammonia='Ammonia', r1233='R1233zd(E)',
                   r1234ze='R1234ze(E)', pgw='INCOMP::MPG-50%', hfe='Novec649')
# Novec649 is a specific dielectric surrogate, not a generic HFE.
KEYS = 'P rho cp mu k hfg rv muv sigma'.split()


def build():
    from CoolProp.CoolProp import PropsSI
    data = {}
    for key, fluid in FLUID_NAMES.items():
        table = []
        for c in range(5, 96, 5):
            def val(prop, axis, value):
                try:
                    return PropsSI(prop, 'T', c+273.15, axis, value, fluid)
                except ValueError:
                    return None
            glycol = key == 'pgw'
            p = 2e5 if glycol else val('P','Q',0)
            if not p:
                raise ValueError((fluid,c))
            def liquid(offset):
                return [val(k,'P',p+offset) for k in ('D','C','V','L')]
            sat = [p] + (liquid(0) if glycol else [val(k,'Q',0) for k in ('D','C','V','L')])
            if not glycol:
                sat += [val('H','Q',1)-val('H','Q',0),val('D','Q',1),
                        val('V','Q',1),val('I','Q',0)]
            else:
                sat += [0,None,None,None]
            table.append([float(f'{v:.7g}') if v is not None else None
                          for v in sat+liquid(1e6)])
        data[key] = table
    return data


if __name__ == '__main__':
    data = build()
    for key, table in data.items():
        print('PROPS_'+key+'='+json.dumps(table,separators=(',',':')))
    Path('odc/thermal_data.json').write_text(json.dumps(data,indent=1)+'\n')
