import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import HTTPServer
from odc import preset
from serve_model import Handler, compare, MODES


class PowerComparison(unittest.TestCase):
    def test_current_design(self):
        rows = compare(dict(inputs=preset('spacex'), distance=1, clients=4))
        self.assertEqual(tuple(row[0] for row in rows), MODES)
        self.assertEqual(rows[0][2], '0')
        self.assertIn('CHF', rows[0][-1])
        self.assertIn('Concentrated array', rows[1][-1])
        with self.assertRaises(ValueError):
            compare(dict(inputs={}, distance=1, clients=2.5))

    def test_local_endpoint(self):
        with HTTPServer(('127.0.0.1', 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                conn = HTTPConnection(*server.server_address, timeout=5)
                conn.request('GET', '/')
                self.assertIn(b'data-power="local"', conn.getresponse().read())
                body = json.dumps(dict(inputs=preset('baseline'), distance=1, clients=4))
                conn.request('POST', '/compare', body, {'Origin': f'http://127.0.0.1:{server.server_port}'})
                rows = json.loads(conn.getresponse().read())
                self.assertEqual(rows[0][-1], 'Pass')
                conn.request('POST', '/compare', body)
                self.assertEqual(conn.getresponse().status, 403)
                conn.close()
            finally:
                server.shutdown()
                worker.join()
