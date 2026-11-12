# -*- coding: utf-8 -*-
"""Vorab-Pruefung der Durchlauf-Dateien (tests/durchlauf, NovaTech x = 12) mit dem Auswerter - ohne Geraete.

Die .cfg-Dateien werden so bewertet, als kaemen sie per show running-config von den Geraeten, die .vpc-Dateien als
VPCS "show ip". Nicht bearbeitete Geraete bekommen die echte Werkskonfiguration (IOSv: "no ip domain lookup").
Pings: Musterloesung alle erreichbar; Schuelerstand so, wie es die fehlenden Routen/Adressen ergeben.
"""
import os
import re
import sys
import unittest

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'roles', 'enaf_eval', 'filter_plugins'))
sys.path.insert(0, os.path.dirname(__file__))

import enaf_eval as E  # noqa: E402
import fixtures as F  # noqa: E402

BASIS = os.path.join(ROOT, 'tests', 'durchlauf', 'win-client', 'ENAF_Durchlauf_NovaTech')
IOS = ['R-PROVIDER', 'R-ZENTRALE', 'R-EMPFANG', 'R-ENTWICKLUNG', 'R-VERWALTUNG', 'SW-EMPFANG', 'SW-ENTWICKLUNG',
       'SW-VERWALTUNG']
VPCS = ['PC-Empfang', 'Laptop-Entwicklung', 'PC-Verwaltung', 'DNS-Server', 'Webserver']


def zustand(version, pings):
    devices = {}
    for name in IOS:
        path = os.path.join(BASIS, version, name + '.cfg')
        if os.path.exists(path):
            with open(path, encoding='utf-8') as fh:
                text = fh.read()
        else:   # nicht bearbeitet: Werkszustand wie am UCS-Client gesehen
            text = 'Building configuration...\nhostname %s\n!\n%send\n' % (
                'Router' if name.startswith('R-') else 'Switch',
                'no ip domain lookup\n!\n' if name.startswith('R-') else '')
        devices[name] = {'kind': 'ios', 'ok': True, 'config': text, 'ip_brief': '', 'outputs': {}, 'pings': {}}
    for name in VPCS:
        ip, prefix, gw, dns = '0.0.0.0', 0, '0.0.0.0', ''
        path = os.path.join(BASIS, version, name + '.vpc')
        if os.path.exists(path):
            with open(path, encoding='utf-8') as fh:
                for line in fh:
                    m = re.match(r'^ip (\d+\.\d+\.\d+\.\d+)/(\d+) (\S+)', line)
                    if m:
                        ip, prefix, gw = m.group(1), int(m.group(2)), m.group(3)
                    m = re.match(r'^ip dns (\S+)', line)
                    if m:
                        dns = m.group(1)
        devices[name] = F.vpcs(name, ip, prefix, gw, dns)
    for (src, dst), ok in pings.items():
        devices[src]['pings'][dst] = {'ok': ok}
    return {'project': 'ENAF_Durchlauf_NovaTech', 'devices': devices, 'nodes': [], 'links': [], 'time': 'test'}


def bewerten(state):
    with open(os.path.join(ROOT, 'evaluation', 'klasse1', 'plf_vorbereitung_novatech.yml'), encoding='utf-8') as fh:
        rubric = yaml.safe_load(fh)
    params = E.enaf_eval_detect_params(state, rubric)
    return params, E.enaf_evaluate(state, E.enaf_eval_render(rubric, params['values']), host='win-client')


def fehler(res):
    return sorted(set((i['check'], i['geraet']) for c in res['kategorien'] for i in c['items']
                      if not i['ok'] and i['max'] > 0))


class TestDurchlaufDateien(unittest.TestCase):
    def test_musterloesung_volle_punkte(self):
        pings = {('PC-Empfang', '10.12.12.129'): True, ('PC-Empfang', '10.13.12.225'): True,
                 ('Laptop-Entwicklung', '10.13.12.225'): True, ('Webserver', '81.217.64.46'): True}
        params, res = bewerten(zustand('musterloesung', pings))
        self.assertEqual(params['values'], {'x': 12})
        self.assertEqual(res['punkte'], res['max'], fehler(res))

    def test_unvollstaendig_genau_die_luecken(self):
        pings = {('PC-Empfang', '10.12.12.129'): False, ('PC-Empfang', '10.13.12.225'): False,
                 ('Laptop-Entwicklung', '10.13.12.225'): False, ('Webserver', '81.217.64.46'): True}
        params, res = bewerten(zustand('unvollstaendig', pings))
        self.assertEqual(params['values'], {'x': 12})
        f = fehler(res)
        erwartet = {('hostname', 'R-VERWALTUNG'), ('hostname', 'SW-VERWALTUNG'), ('vty', 'R-ZENTRALE'),
                    ('console', 'R-ENTWICKLUNG'), ('spe', 'R-ENTWICKLUNG'), ('domain_lookup', 'R-ENTWICKLUNG'),
                    ('domain_lookup', 'R-VERWALTUNG'), ('banner', 'R-ZENTRALE'), ('pc_ver', 'PC-Verwaltung'),
                    ('pc_ent', 'Laptop-Entwicklung'), ('ping_emp_ent', 'PC-Empfang')}
        ids = set((c, g) for c, g in f)
        self.assertTrue(erwartet <= ids, sorted(erwartet - ids))
        # was im Schuelerstand vollstaendig ist, darf nicht als Fehler erscheinen
        for ok in (('hostname', 'R-ZENTRALE'), ('banner', 'R-PROVIDER'), ('console', 'SW-ENTWICKLUNG')):
            self.assertNotIn(ok, ids)
        self.assertLess(res['punkte'], res['max'] * 0.75)
        self.assertGreater(res['punkte'], 0)


if __name__ == '__main__':
    unittest.main()
