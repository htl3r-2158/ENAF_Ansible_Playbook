# -*- coding: utf-8 -*-
"""Regressionstests aus dem Ende-zu-Ende-Test am UCS-Client (Testmatrix Teil E).

E4 (Semaphore-Task #53): ansible.windows.win_powershell gibt Ergebnisse standardmaessig nur bis Tiefe 2
zurueck - Pings, show-Ausgaben und Ports kamen als 'System.Collections.Hashtable' an und die Bewertung brach
mit "'str' object has no attribute 'get'" ab. Der Simulator-Test rief das Skript direkt auf und sah das nicht.
"""
import copy
import glob
import os
import sys
import unittest

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'roles', 'enaf_eval', 'filter_plugins'))
sys.path.insert(0, os.path.dirname(__file__))

import enaf_eval as E  # noqa: E402
import fixtures as F  # noqa: E402

MIN_DEPTH = 6   # result.devices.<geraet>.pings.<ziel>.ok bzw. result.nodes[i].ports[j].name


def load(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as fh:
        return yaml.safe_load(fh)


def truncated_like_depth_2(state):
    """So sieht der Ist-Stand aus, wenn win_powershell ohne 'depth' zurueckgibt."""
    st = copy.deepcopy(state)
    for dev in st['devices'].values():
        for key in ('pings', 'outputs'):
            if key in dev:
                dev[key] = 'System.Collections.Hashtable'
    return st


class TestStateCheck(unittest.TestCase):
    def test_valid_state_passes(self):
        st = F.novatech_solution()
        self.assertIs(E.check_state(st), st)

    def test_truncated_state_gives_clear_error(self):
        rubric = load('evaluation/klasse1/plf_vorbereitung_novatech.yml')
        st = truncated_like_depth_2(F.novatech_solution())
        for call in (lambda: E.enaf_evaluate(st, E.enaf_eval_render(rubric, {'x': 5})),
                     lambda: E.enaf_eval_detect_params(st, rubric)):
            with self.assertRaises(ValueError) as ctx:
                call()
            self.assertIn('depth', str(ctx.exception))
            self.assertIn('pings', str(ctx.exception))

    def test_stringified_ports_are_reported(self):
        st = F.novatech_solution()
        st['nodes'] = [{'name': 'R1', 'ports': 'System.Object[]'}]
        with self.assertRaises(ValueError):
            E.check_state(st)


class TestPreconditionPerDevice(unittest.TestCase):
    """E4 (Task #55): 2,5 Gratispunkte im unkonfigurierten Netz - IOSv hat "no ip domain lookup" ab Werk."""

    def test_factory_default_counts_only_on_configured_device(self):
        rubric = E.enaf_eval_render(load('evaluation/klasse1/plf_vorbereitung_novatech.yml'), {'x': 5})
        st = F.novatech_solution(5)
        for name, d in st['devices'].items():
            if name.startswith('R-') and name != 'R-PROVIDER':
                d['config'] = 'Building configuration...\nhostname Router\n!\nno ip domain lookup\n!\nend\n'
        res = E.enaf_evaluate(st, rubric)
        dl = dict((i['geraet'], i) for c in res['kategorien'] for i in c['items'] if i['check'] == 'domain_lookup')
        self.assertTrue(dl['R-PROVIDER']['ok'])
        self.assertTrue(dl['SW-EMPFANG']['ok'])
        self.assertFalse(dl['R-ZENTRALE']['ok'])
        self.assertEqual(dl['R-ZENTRALE']['punkte'], 0)
        self.assertIn('auf diesem Gerät', dl['R-ZENTRALE']['diagnose'])

    def test_generator_adds_precondition(self):
        import enaf_aufgabe as A
        rubric = A.enaf_aufgabe_bewertung(F.novatech_solution(5))
        dl = [c for k in rubric['kategorien'] for c in k['checks'] if c['id'] == 'domain_lookup']
        self.assertEqual(dl[0].get('voraussetzung'), 'hostname')


class TestParamHintStoppedDevices(unittest.TestCase):
    """Semaphore-Task #74: Projekt mit gestoppten Geraeten -> Meldung soll die Ursache nennen."""

    def test_hint_names_stopped_devices(self):
        rubric = load('evaluation/klasse1/plf_vorbereitung_novatech.yml')
        st = F.novatech_solution(5)
        for d in st['devices'].values():
            d.clear()
            d.update({'ok': False, 'error': 'nicht gestartet (Status: stopped)'})
        res = E.enaf_eval_detect_params(st, rubric)
        self.assertEqual(len(res['errors']), 1)
        self.assertIn('13 von 13 Geräten nicht auslesbar', res['errors'][0])
        self.assertIn('bitte beim Start vorgeben', res['errors'][0])


class TestOverviewSelfCheck(unittest.TestCase):
    """E10 (Task #70): Die Klassenuebersicht nannte im Modus Selbstkontrolle in der Kopfzeile noch Punkte/Note."""

    def test_header_without_points(self):
        rubric = E.enaf_eval_render(load('evaluation/klasse1/plf_vorbereitung_novatech.yml'), {'x': 5})
        res = E.enaf_evaluate(F.novatech_solution(5), rubric, host='pc1')
        lines = E.enaf_eval_overview([res], show_points=False)
        self.assertNotIn('Punkte', lines[0])
        self.assertNotIn('Note', lines[0])
        self.assertIn('Checks erfüllt', lines[1])
        self.assertIn('Note', E.enaf_eval_overview([res])[0])


def _win_powershell_tasks(obj):
    if isinstance(obj, dict):
        if 'ansible.windows.win_powershell' in obj:
            yield obj
        for value in obj.values():
            for t in _win_powershell_tasks(value):
                yield t
    elif isinstance(obj, list):
        for value in obj:
            for t in _win_powershell_tasks(value):
                yield t


class TestWinPowershellDepth(unittest.TestCase):
    """Jeder ENAF-Aufruf von win_powershell muss die Rueckgabetiefe setzen."""

    FILES = ['roles/enaf_eval/tasks/*.yml', 'tests/e2e/*.yml']

    def test_default_depth_is_enough(self):
        self.assertGreaterEqual(int(load('roles/enaf_eval/defaults/main.yml')['enaf_eval_result_depth']), MIN_DEPTH)

    def test_every_call_sets_depth(self):
        checked = 0
        for pattern in self.FILES:
            for path in sorted(glob.glob(os.path.join(ROOT, pattern))):
                for task in _win_powershell_tasks(load(os.path.relpath(path, ROOT)) or []):
                    depth = task['ansible.windows.win_powershell'].get('depth')
                    where = '%s: %s' % (os.path.relpath(path, ROOT), task.get('name'))
                    self.assertIsNotNone(depth, 'depth fehlt - ' + where)
                    if isinstance(depth, int):
                        self.assertGreaterEqual(depth, MIN_DEPTH, where)
                    else:
                        self.assertIn('enaf_eval_result_depth', str(depth), where)
                    checked += 1
        self.assertGreaterEqual(checked, 6)


if __name__ == '__main__':
    unittest.main()
