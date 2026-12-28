from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class InterfaceLabChecks(unittest.TestCase):
    def test_lab_route_is_loopback_only_and_has_no_seed_data(self):
        app = (ROOT / 'app.py').read_text(encoding='utf-8')
        template = (ROOT / 'templates' / 'laboratorio.html').read_text(encoding='utf-8')
        self.assertIn('@app.get("/laboratorio")', app)
        self.assertIn('request.remote_addr not in {"127.0.0.1", "::1"}', app)
        self.assertIn('usuario@itemfy.test', template)
        self.assertIn('empresa@itemfy.test', template)
        self.assertIn('entregador@itemfy.test', template)
        self.assertIn('não cria itens, correspondências, conversas ou entregas fictícias', template)

if __name__ == '__main__':
    unittest.main()
