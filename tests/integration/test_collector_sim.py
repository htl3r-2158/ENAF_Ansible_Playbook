# -*- coding: utf-8 -*-
"""Integrationstest: PowerShell-Sammler (Get-EnafDeviceState.ps1) gegen den GNS3/Cisco-Simulator.

Laeuft unter Windows (powershell.exe) und Linux (pwsh, z. B. in GitHub Actions). Ohne PowerShell: uebersprungen.
Aufruf (Repo-Root):  python -m unittest discover -s tests/integration -v
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'roles', 'enaf_eval', 'filter_plugins'))
sys.path.insert(0, os.path.join(ROOT, 'tests', 'unit'))
import enaf_eval as E  # noqa: E402
import fixtures as F  # noqa: E402
import yaml  # noqa: E402

PS = shutil.which('pwsh') or shutil.which('powershell')


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@unittest.skipIf(PS is None, 'keine PowerShell vorhanden')
class TestCollectorAgainstSimulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port, cls.console = free_port(), free_port() + 100
        cls.sim = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tests', 'sim', 'gns3_sim.py'), '--scenario',
                                    'broken', '--password', 'cisco', '--port', str(cls.port),
                                    '--console-base', str(cls.console)], stdout=subprocess.DEVNULL)
        cls.url = 'http://127.0.0.1:%d' % cls.port
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.url + '/v2/projects', timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        cls.tmp = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        cls.sim.terminate()
        cls.sim.wait(5)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def collect(self, name, **env):
        out = os.path.join(self.tmp, name + '.json')
        e = dict(os.environ, ENAF_SIM_URL=self.url, ENAF_OUT=out, **env)
        subprocess.run([PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                        os.path.join(ROOT, 'tests', 'sim', 'collect.ps1')], env=e, check=True, timeout=240)
        with open(out, encoding='utf-8-sig') as fh:
            return json.load(fh)

    def sim_log(self):
        with urllib.request.urlopen(self.url + '/_log') as r:
            return [entry[1] for entry in json.load(r)]

    def test_full_cycle(self):
        t0 = time.time()
        state = self.collect('state', ENAF_PASSWORDS='["falsch", "cisco"]')
        self.assertTrue(state['ok'], state.get('error'))
        self.assertEqual(len(state['links']), 13)
        self.assertLess(time.time() - t0, 120)
        ok = [n for n, d in state['devices'].items() if d.get('ok')]
        self.assertEqual(len(ok), 12)                       # PC-Verwaltung ist gestoppt
        self.assertIn('nicht gestartet', state['devices']['PC-Verwaltung']['error'])
        for d in state['devices'].values():                 # Passwort nie im Transcript
            self.assertNotIn('cisco', d.get('transcript') or '')

        rubric = yaml.safe_load(open(os.path.join(ROOT, 'evaluation', 'klasse1', 'plf_vorbereitung_novatech.yml'),
                                     encoding='utf-8'))
        params = E.enaf_eval_detect_params(state, rubric, {})
        rendered = E.enaf_eval_render(rubric, params['values'])
        pings = self.collect('pings', ENAF_PASSWORDS='["cisco"]', ENAF_CONFIG='false',
                             ENAF_PINGS=json.dumps(E.enaf_eval_ping_jobs(rendered)))
        state = E.enaf_eval_merge_pings(state, pings)
        topo = yaml.safe_load(open(os.path.join(ROOT, 'topologies', 'klasse1', 'plf_vorbereitung_novatech.yml'),
                                   encoding='utf-8'))
        res = E.enaf_evaluate(state, rendered, topo, 'sim', params)
        ref = E.enaf_evaluate(F.novatech_broken(5), rendered, None, 'ref', params)
        self.assertEqual(res['punkte'], ref['punkte'])      # identisch mit direkt bewerteten Testdaten
        self.assertEqual(params['values'], {'x': 5})

        cmds = self.sim_log()
        allowed = ('', 'no', 'enable', 'disable', 'exit', 'terminal length 0', 'terminal no length', '<password>',
                   'connect', 'logout')
        bad = [c for c in cmds if c not in allowed and not c.startswith(('show ', 'ping '))]
        self.assertEqual(bad, [], 'nicht erlaubte Befehle an die Konsole gesendet')


if __name__ == '__main__':
    unittest.main()
