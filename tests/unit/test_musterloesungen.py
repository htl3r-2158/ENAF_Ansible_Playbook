# -*- coding: utf-8 -*-
"""Alle Musterloesungen unter evaluation/<klasse>/musterloesungen/ muessen mit ihrem Schema 100 % ergeben.

Die Musterloesungen sind Befehlsskripte (enable / configure terminal / ... / end / write memory) bzw. VPCS-Befehle.
Der Test macht daraus das, was das Geraet in "show running-config" bzw. "show ip" zeigen wuerde, und bewertet es
mit dem Schema - inklusive automatischer Erkennung der Katalognummer x.
"""
import glob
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

BASIS = os.path.join(ROOT, 'evaluation', 'klasse1', 'musterloesungen')


def geraetename(path):
    return re.sub(r'^\d+_', '', os.path.splitext(os.path.basename(path))[0])


def als_show_run(text):
    """Befehlsskript -> Darstellung wie in show running-config (soweit fuer die Bewertung relevant)."""
    out, block = ['Building configuration...', '', 'Current configuration : 1 bytes', '!'], None
    for raw in text.splitlines():
        line = raw.rstrip()
        s = line.strip()
        if not s or s.startswith('!') or s in ('enable', 'configure terminal', 'end', 'write memory', 'exit'):
            continue
        if s == 'no shutdown':
            continue
        if not line.startswith(' '):
            line = re.sub(r'^line console 0$', 'line con 0', line)
            line = re.sub(r'^interface vlan ?(\d+)$', r'interface Vlan\1', line, flags=re.I)
            if line == 'line vty 0 15':          # IOS zeigt das als zwei Bloecke
                block = []
                out.append('line vty 0 4')
                continue
            if block is not None:
                out.append('line vty 5 15')
                out.extend(block)
                block = None
        elif block is not None:
            block.append(line)
        out.append(line)
    if block is not None:
        out.append('line vty 5 15')
        out.extend(block)
    return '\n'.join(out + ['end', ''])


def zustand(ordner):
    devices = {}
    for path in sorted(glob.glob(os.path.join(ordner, '*.txt'))):
        name = geraetename(path)
        if name == 'ALLE_GERAETE':
            continue
        with open(path, encoding='utf-8') as fh:
            text = fh.read()
        m = re.search(r'^ip (\d+\.\d+\.\d+\.\d+)/(\d+) (\S+)', text, re.M)
        if m and 'configure terminal' not in text:      # VPCS
            dns = re.search(r'^ip dns (\S+)', text, re.M)
            devices[name] = F.vpcs(name, m.group(1), int(m.group(2)), m.group(3), dns.group(1) if dns else '')
        else:
            devices[name] = {'kind': 'ios', 'ok': True, 'config': als_show_run(text), 'ip_brief': '',
                             'outputs': {}, 'pings': {}}
    return {'project': os.path.basename(ordner), 'devices': devices, 'nodes': [], 'links': [], 'time': 'test'}


def bewerten(state, schema):
    with open(os.path.join(ROOT, 'evaluation', 'klasse1', schema), encoding='utf-8') as fh:
        rubric = yaml.safe_load(fh)
    params = E.enaf_eval_detect_params(state, rubric)
    rendered = E.enaf_eval_render(rubric, params['values'])
    # Pings: in der Musterloesung sind alle geforderten Ziele erreichbar
    for src, targets in E.enaf_eval_ping_jobs(rendered).items():
        for t in targets:
            state['devices'][src]['pings'][t] = {'ok': True}
    return params, E.enaf_evaluate(state, rendered, host='test')


def fehler(res):
    return [(i['check'], i['geraet'], i.get('gefunden')) for c in res['kategorien'] for i in c['items']
            if not i['ok'] and i['max'] > 0]


class TestMusterloesungen(unittest.TestCase):
    def test_novatech_alle_katalognummern(self):
        ordner = sorted(glob.glob(os.path.join(BASIS, 'plf_vorbereitung_novatech', 'x-[0-9]*')))
        self.assertEqual(len(ordner), 40)
        for d in ordner:
            x = int(d.rsplit('-', 1)[1])
            with self.subTest(x=x):
                params, res = bewerten(zustand(d), 'plf_vorbereitung_novatech.yml')
                self.assertEqual(params['values'], {'x': x})
                self.assertEqual(res['punkte'], res['max'], fehler(res))

    def test_berlin_paris(self):
        params, res = bewerten(zustand(os.path.join(BASIS, 'statisches_default_routing_berlin_paris')),
                               'statisches_default_routing_berlin_paris.yml')
        self.assertEqual(res['punkte'], res['max'], fehler(res))

    def test_schema_kennt_die_uebungspasswoerter(self):
        with open(os.path.join(ROOT, 'evaluation', 'klasse1', 'plf_vorbereitung_novatech.yml'), encoding='utf-8') as fh:
            rubric = yaml.safe_load(fh)
        self.assertEqual(sorted(rubric['zugang']['passwoerter']), ['cisco', 'class'])


if __name__ == '__main__':
    unittest.main()
