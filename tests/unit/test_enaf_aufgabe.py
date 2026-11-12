# -*- coding: utf-8 -*-
"""Unit-Tests: neue Aufgabe aus Musterloesung (roles/enaf_eval/filter_plugins/enaf_aufgabe.py, tools/enaf_aufgabe.py)."""
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.dirname(__file__))
import fixtures as F  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A = _load('enaf_aufgabe_t', os.path.join(ROOT, 'roles', 'enaf_eval', 'filter_plugins', 'enaf_aufgabe.py'))
E = A._core()
CLI = _load('enaf_aufgabe_cli_t', os.path.join(ROOT, 'tools', 'enaf_aufgabe.py'))
TOPO = yaml.safe_load(io.open(os.path.join(ROOT, 'topologies', 'klasse1', 'plf_vorbereitung_novatech.yml'), encoding='utf-8'))
PARAM = {'name': 'x', 'wert': 5, 'muster': ['172.31.x.', '10.11.x.', '10.12.x.', '10.13.x.']}


def evaluate(rubric, state):
    r = yaml.safe_load(A.enaf_aufgabe_yaml(rubric)) if '_warnungen' in rubric else rubric
    params = E.enaf_eval_detect_params(state, r, {})
    return E.enaf_evaluate(state, E.enaf_eval_render(r, params['values']), None, 'pc', params), params


def ids(rubric):
    return dict((c['id'], c) for cat in rubric['kategorien'] for c in cat['checks'])


# Kleine Klasse-3-Loesung: Router-on-a-Stick + DHCP + ACL, Switch mit VLANs/Trunk, DHCP-Client
R1 = """Building configuration...
hostname R1
!
enable secret 9 $9$x
no ip domain lookup
ip dhcp excluded-address 192.168.10.1 192.168.10.10
!
ip dhcp pool VLAN10
 network 192.168.10.0 255.255.255.0
 default-router 192.168.10.1
 dns-server 8.8.8.8
!
interface GigabitEthernet0/0
 no ip address
 duplex auto
 media-type rj45
!
interface GigabitEthernet0/0.10
 encapsulation dot1Q 10
 ip address 192.168.10.1 255.255.255.0
 ip access-group GAESTE in
!
interface GigabitEthernet0/0.99
 encapsulation dot1Q 99 native
 ip address 192.168.99.1 255.255.255.0
!
interface GigabitEthernet0/1
 no ip address
 shutdown
!
ip access-list standard GAESTE
 deny   192.168.10.50
 permit any
!
router ospf 1
 network 192.168.10.0 0.0.0.255 area 0
!
line con 0
 password 7 0822455D0A16
 login
line vty 0 4
 password 7 0822455D0A16
 login
!
end
"""
SW1 = """Building configuration...
hostname SW1
!
spanning-tree mode pvst
spanning-tree extend system-id
spanning-tree vlan 10,99 priority 4096
!
vlan internal allocation policy ascending
!
interface GigabitEthernet0/0
 switchport trunk encapsulation dot1q
 switchport trunk native vlan 99
 switchport mode trunk
 negotiation auto
!
interface GigabitEthernet0/1
 switchport access vlan 10
 switchport mode access
 negotiation auto
!
interface GigabitEthernet0/2
 negotiation auto
!
interface Vlan99
 ip address 192.168.99.2 255.255.255.0
!
ip default-gateway 192.168.99.1
!
end
"""
VLAN_BRIEF = """VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
1    default                          active    Gi0/2, Gi0/3
10   GAESTE                           active    Gi0/1
99   ADMIN                            active
1002 fddi-default                     act/unsup
"""
PC1 = ("NAME        : PC1[1]\nIP/MASK     : 192.168.10.11/24\nGATEWAY     : 192.168.10.1\nDNS         : 8.8.8.8\n"
       "DHCP SERVER : 192.168.10.1\nDHCP LEASE  : 86395, 86400/43200/75600\nMAC         : 00:50:79:66:68:00\n")


def klasse3_state():
    return {'project': 'Klasse3_Test', 'ok': True, 'devices': {
        'R1': {'kind': 'ios', 'ok': True, 'config': R1, 'outputs': {'show vlan brief': '% Invalid input detected'}},
        'SW1': {'kind': 'ios', 'ok': True, 'config': SW1, 'outputs': {'show vlan brief': VLAN_BRIEF}},
        'PC1': {'kind': 'vpcs', 'ok': True, 'show_ip': PC1, 'pings': {'192.168.10.1': {'ok': True},
                                                                      '192.168.99.2': {'ok': False}}},
    }}


class TestGeneratorNovaTech(unittest.TestCase):
    def test_solution_100_percent_for_any_x(self):
        rubric = A.enaf_aufgabe_bewertung(F.novatech_solution(5), TOPO, {'name': 'N', 'parameter': PARAM})
        for x in (5, 17, 31):
            res, params = evaluate(rubric, F.novatech_solution(x))
            self.assertEqual(params['values'], {'x': x})
            self.assertEqual(res['prozent'], 100.0, [i for c in res['kategorien'] for i in c['items'] if not i['ok']])

    def test_broken_detected(self):
        rubric = A.enaf_aufgabe_bewertung(F.novatech_solution(5), TOPO, {'name': 'N', 'parameter': PARAM})
        res, _ = evaluate(rubric, F.novatech_broken(5))
        failed = set(i['check'] for c in res['kategorien'] for i in c['items'] if not i['ok'])
        for must in ('if_r_zentrale_gi0_1', 'if_r_zentrale_gi0_2', 'rt_r_zentrale_10_12_5_128_25', 'gw_sw_empfang',
                     'pc_laptop_entwicklung', 'pc_pc_verwaltung', 'ping_pc_empfang_laptop_entwicklung'):
            self.assertIn(must, failed)

    def test_parameter_templated(self):
        rubric = A.enaf_aufgabe_bewertung(F.novatech_solution(5), TOPO, {'name': 'N', 'parameter': PARAM})
        c = ids(rubric)
        self.assertEqual(c['if_r_zentrale_gi0_1']['ip'], '172.31.{{ x }}.34/30')
        self.assertEqual(c['if_r_provider_gi0_0']['ip'], '81.217.64.33/28')     # nicht parametrisiert
        self.assertIn('{{ x }}', c['rt_r_zentrale_10_12_5_128_25']['ziel'])

    def test_yaml_roundtrip_and_schema(self):
        rubric = A.enaf_aufgabe_bewertung(F.novatech_solution(5), TOPO, {'name': 'N', 'parameter': PARAM,
                                                                          'passwoerter': ['cisco']})
        text = A.enaf_aufgabe_yaml(rubric)
        self.assertTrue(text.startswith('# yaml-language-server: $schema='))
        data = yaml.safe_load(text)
        self.assertEqual(CLI.schema_errors(data), [])
        self.assertEqual(data['zugang'], {'passwoerter': ['cisco']})
        self.assertIn('geraete: [R-EMPFANG, R-ENTWICKLUNG', text)               # kurze Listen einzeilig

    def test_loesung_masked(self):
        st = F.novatech_solution(5)
        st['project_file'] = '{"x": 1}'
        out = json.loads(A.enaf_aufgabe_loesung(st))
        self.assertNotIn('project_file', out)
        self.assertNotIn('0822455D0A16', json.dumps(out))
        self.assertNotIn('$9$', json.dumps(out))


class TestGeneratorKlasse3(unittest.TestCase):
    def setUp(self):
        self.rubric = A.enaf_aufgabe_bewertung(klasse3_state(), None, {'name': 'Klasse3_Test'})
        self.c = ids(self.rubric)

    def test_features(self):
        c = self.c
        self.assertEqual(c['vlans_sw1']['muss'], ['^10\\s+GAESTE\\s', '^99\\s+ADMIN\\s'])
        self.assertIn('^switchport mode trunk$', c['cfg_sw1_gi0_0']['muss'])
        self.assertIn('^switchport trunk native vlan 99$', c['cfg_sw1_gi0_0']['muss'])
        self.assertIn('^switchport access vlan 10$', c['cfg_sw1_gi0_1']['muss'])
        self.assertNotIn('cfg_sw1_gi0_2', c)                                  # nur Werkseinstellungen
        self.assertEqual(c['if_r1_gi0_0_10']['ip'], '192.168.10.1/24')
        self.assertIn('^encapsulation dot1Q 99 native$', c['cfg_r1_gi0_0_99']['muss'])
        self.assertIn('^ip access-group GAESTE in$', c['cfg_r1_gi0_0_10']['muss'])
        self.assertEqual(c['if_r1_gi0_0_aktiv']['interface'], 'Gi0/0')         # Router-on-a-Stick: Gi0/0 aktiv
        self.assertNotIn('if_r1_gi0_1', c)                                     # shutdown -> kein Check
        self.assertEqual(c['r1_ip_dhcp_pool_vlan10']['typ'], 'abschnitt')
        self.assertIn('^default-router 192\\.168\\.10\\.1$', c['r1_ip_dhcp_pool_vlan10']['muss'])
        self.assertTrue(any(k.startswith('r1_ip_dhcp_excluded_address_192_168_10_1') for k in c))
        self.assertIn('r1_ip_access_list_standard_gaeste', c)
        self.assertIn('r1_router_ospf_1', c)
        self.assertIn('sw1_spanning_tree_vlan_10_99_priority_4096', c)
        self.assertNotIn('sw1_spanning_tree_mode_pvst', c)                    # Werkseinstellung
        self.assertEqual(c['gw_sw1']['ip'], '192.168.99.1')
        self.assertEqual(c['pc_pc1']['netz'], '192.168.10.0/24')               # DHCP -> Netz statt fixer IP
        self.assertNotIn('ip', c['pc_pc1'])
        self.assertFalse(c['ping_pc1_192_168_99_2']['erwartet_erreichbar'])    # in der Loesung NICHT erreichbar
        self.assertEqual(c['ping_pc1_192_168_99_2']['punkte'], 0)              # ... aber keine Gratispunkte
        self.assertNotIn('erwartet_erreichbar', c['ping_pc1_gateway_192_168_10_1'])

    def test_solution_scores_100(self):
        res, _ = evaluate(self.rubric, klasse3_state())
        self.assertEqual(res['prozent'], 100.0, [i for c in res['kategorien'] for i in c['items'] if not i['ok']])

    def test_student_errors(self):
        st = klasse3_state()
        st['devices']['SW1']['config'] = SW1.replace(' switchport access vlan 10\n', ' switchport access vlan 1\n')
        st['devices']['SW1']['outputs']['show vlan brief'] = VLAN_BRIEF.replace('99   ADMIN', '99   VLAN0099')
        st['devices']['PC1']['pings']['192.168.99.2'] = {'ok': True}           # ACL fehlt -> erreichbar
        res, _ = evaluate(self.rubric, st)
        failed = dict((i['check'], i) for c in res['kategorien'] for i in c['items'] if not i['ok'])
        self.assertEqual(set(failed), {'cfg_sw1_gi0_1', 'vlans_sw1', 'ping_pc1_192_168_99_2'})
        self.assertEqual(failed['ping_pc1_192_168_99_2']['max'], 0)
        self.assertIn('NICHT erreichbar', failed['ping_pc1_192_168_99_2']['erwartet'])

    def test_unconfigured_gets_no_ping_points(self):
        st = klasse3_state()
        for d in st['devices'].values():
            d['pings'] = dict((t, {'ok': False}) for t in (d.get('pings') or {}))
        res, _ = evaluate(self.rubric, st)
        tests = [c for c in res['kategorien'] if c['id'] == 'tests'][0]
        self.assertEqual(tests['punkte'], 0)

    def test_categories_numbered(self):
        titles = [c['titel'] for c in self.rubric['kategorien']]
        self.assertTrue(all(t.startswith('%d. ' % (i + 1)) for i, t in enumerate(titles)), titles)


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'enaf_aufgabe.py')] + list(args),
                              capture_output=True, text=True, encoding='utf-8', cwd=ROOT,
                              env=dict(os.environ, PYTHONIOENCODING='utf-8'))

    def test_pruefen_all(self):
        r = self.run_cli('pruefen', '--kurz')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('0 Fehler', r.stdout)

    def test_pruefen_finds_typo(self):
        bad = os.path.join(self.tmp, 'bad.yml')
        src = io.open(os.path.join(ROOT, 'evaluation', 'klasse1', 'statisches_default_routing_berlin_paris.yml'),
                      encoding='utf-8').read()
        io.open(bad, 'w', encoding='utf-8').write(src.replace('punkte: 2', 'punkt: 2', 1))
        r = self.run_cli('pruefen', bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn('punkt', r.stdout)

    def test_bewerten(self):
        st = os.path.join(self.tmp, 'zustand.json')
        io.open(st, 'w', encoding='utf-8').write(json.dumps(F.novatech_broken(5)))
        r = self.run_cli('bewerten', 'evaluation/klasse1/plf_vorbereitung_novatech.yml', st, '--html',
                         os.path.join(self.tmp, 'b.html'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('ERGEBNIS: 77.5 / 95', r.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, 'b.html')))


if __name__ == '__main__':
    unittest.main()
