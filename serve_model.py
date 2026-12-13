"""Serve the interactive model and evaluate distributed power on loopback."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from odc import DEFAULTS, evaluate

PAGE = Path(__file__).parent / 'reference' / 'index.html'
MODES = ('onboard', 'mirror', 'laser', 'microwave')


def compare(data):
    distance, clients = data['distance'], data['clients']
    if not (0 < distance <= 100 and type(clients) is int and 1 <= clients <= 100):
        raise ValueError('Invalid range or client count')
    inputs = {k: v for k, v in data['inputs'].items() if k in DEFAULTS}
    rows = []
    for mode in MODES:
        r = evaluate(inputs, power_mode=mode, beam_range_km=distance, ps_clients=clients)
        if r.get('infeasible'):
            rows.append([mode, '—', '—', '—', '—', r.infeasible])
            continue
        rows.append([mode, f'{r.kg_per_kW_system:.2f}', f'{r.N_power:,}',
                     f'{r.launches_total:,}', f'${r.usd_per_kWyr:,.0f}',
                     ' · '.join(r.viol) or 'Pass'])
    return rows


class Handler(BaseHTTPRequestHandler):
    def reply(self, payload, mime):
        self.send_response(200)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path != '/':
            return self.send_error(404)
        self.reply(PAGE.read_bytes().replace(b'<html ', b'<html data-power="local" ', 1), 'text/html')

    def do_POST(self):
        origin = f'http://127.0.0.1:{self.server.server_port}'
        if self.path != '/compare' or self.headers.get('Origin') != origin:
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 65536:
                return self.send_error(413)
            rows = compare(json.loads(self.rfile.read(size)))
        except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
            return self.send_error(400)
        self.reply(json.dumps(rows).encode(), 'application/json')


if __name__ == '__main__':
    with HTTPServer(('127.0.0.1', 8765), Handler) as server:
        print('Open http://127.0.0.1:8765/ to compare power architectures.')
        server.serve_forever()
