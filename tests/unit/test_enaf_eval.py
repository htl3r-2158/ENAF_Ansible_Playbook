# -*- coding: utf-8 -*-
"""Unit-Tests fuer roles/enaf_eval/filter_plugins/enaf_eval.py

Aufruf (Repo-Root):  python3 -m unittest discover -s tests/unit -v
"""
import os
import sys
import unittest

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'roles', 'enaf_eval', 'filter_plugins'))
sys.path.insert(0, os.path.dirname(__file__))

import enaf_eval as E  # noqa: E402
import fixtures as F  # noqa: E402


def load(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as fh:
        return yaml.safe_load(fh)


def run(state, rubric_path, topo_path=None, overrides=None):
    rubric = load(rubric_path)
    params = E.enaf_eval_detect_params(state, rubric, overrides or {})
    rendered = E.enaf_eval_render(rubric, params['values'])
    topo = load(topo_path) if topo_path else None
    return E.enaf_evaluate(state, rendered, topo, 'pc-test', params), params


def items(result, check_id):
    return [i for c in result['kategorien'] for i in c['items'] if i['check'] == check_id]


NOVA = 'evaluation/klasse1/plf_vorbereitung_novatech.yml'


class TestHelpers(unittest.TestCase):
    def test_norm_iface(self):
        self.assertEqual(E.norm_iface('Gi0/1'), 'GigabitEthernet0/1')
        self.assertEqual(E.norm_iface('gi 0/1'), 'GigabitEthernet0/1')
        self.assertEqual(E.norm_iface('Gi0/0.10'), 'GigabitEthernet0/0.10')
        self.assertEqual(E.norm_iface('vlan1'), 'Vlan1')
        self.assertEqual(E.norm_iface('Fa0/1'), 'FastEthernet0/1')
        self.assertEqual(E.norm_iface('e0'), 'Ethernet0')
        self.assertEqual(E.norm_iface('Po1'), 'Port-channel1')

    def test_mask_secrets(self):
        txt = 'enable secret 9 $9$abc\n password 7 0822455D0A16\nusername admin privilege 15 secret 5 $1$x\n'
        out = E.mask_secrets(txt)
        self.assertNotIn('$9$abc', out)
        self.assertNotIn('0822455D0A16', out)
        self.assertNotIn('$1$x', out)
        self.assertIn('enable secret', out)

    def test_parse_ios(self):
        p = E.parse_ios(F.novatech_solution()['devices']['R-ZENTRALE']['config'])
        self.assertEqual(p['hostname'], 'R-ZENTRALE')
        self.assertEqual(p['interfaces']['GigabitEthernet0/1']['ip'], '172.31.5.34')
        self.assertEqual(len(p['routes']), 4)
        self.assertIn('motd', p['banners'])
        self.assertTrue(any(s['parent'] == 'line vty 0 4' for s in p['sections']))

    def test_parse_vpcs_unconfigured(self):
        v = E.parse_vpcs('NAME        : PC1[1]\nIP/MASK     : 0.0.0.0/0\nGATEWAY     : 0.0.0.0\nDNS         : \n')
        self.assertIsNone(v['ip'])
        self.assertIsNone(v['gateway'])

    def test_commands_only_show(self):
        bad = {'kategorien': [{'checks': [{'id': 'x', 'typ': 'ausgabe', 'geraete': 'R1', 'befehl': 'reload'}]}]}
        with self.assertRaises(ValueError):
            E.enaf_eval_commands(bad)
        ok = {'kategorien': [{'checks': [{'id': 'x', 'typ': 'ausgabe', 'geraete': 'R1', 'befehl': 'show  vlan brief'}]}]}
        self.assertEqual(E.enaf_eval_commands(ok), {'R1': ['show vlan brief']})


class TestNovaTech(unittest.TestCase):
    def test_solution_full_score(self):
        res, params = run(F.novatech_solution(5), NOVA, 'topologies/klasse1/plf_vorbereitung_novatech.yml')
        self.assertEqual(params['values'], {'x': 5})
        self.assertEqual(params['errors'], [])
        failed = [(i['check'], i['geraet'], i['gefunden'], i['diagnose']) for c in res['kategorien']
                  if c['id'] != 'topologie' for i in c['items'] if not i['ok']]
        self.assertEqual(failed, [])
        self.assertEqual(res['punkte'], res['max'])
        self.assertEqual(res['prozent'], 100.0)
        self.assertTrue(res['note'].startswith('Sehr gut'))
        self.assertEqual(res['max'], 95.0)

    def test_param_detection_other_number(self):
        res, params = run(F.novatech_solution(17), NOVA)
        self.assertEqual(params['values']['x'], 17)
        self.assertEqual(res['prozent'], 100.0)

    def test_param_override(self):
        res, params = run(F.novatech_solution(17), NOVA, overrides={'x': 3})
        self.assertEqual(params['values']['x'], 3)
        self.assertLess(res['prozent'], 60)

    def test_broken_feedback(self):
        res, _ = run(F.novatech_broken(5), NOVA)
        self.assertLess(res['punkte'], res['max'])

        z1 = [i for i in items(res, 'if_zentrale_emp')][0]
        self.assertFalse(z1['ok'])
        self.assertIn('falsche Hostadresse', z1['diagnose'])

        z2 = items(res, 'if_zentrale_ent')[0]
        self.assertFalse(z2['ok'])
        self.assertIn('shutdown', z2['diagnose'])

        rt = items(res, 'rt_z_ent')[0]
        self.assertFalse(rt['ok'])
        self.assertIn('falscher Maske/Netzadresse', rt['diagnose'])

        prov = items(res, 'rt_provider_privat')[0]
        self.assertFalse(prov['ok'])
        self.assertIn('10.0.0.0 255.0.0.0', prov['gefunden'])
        self.assertIn('RFC 1918', prov['warum'])

        gw = items(res, 'sw_emp_gw')[0]
        self.assertFalse(gw['ok'])

        sec = [i for i in items(res, 'enable_secret') if i['geraet'] == 'SW-EMPFANG'][0]
        self.assertFalse(sec['ok'])
        self.assertNotIn('0822455D0A16', sec['gefunden'])
        self.assertIn('enable password', sec['diagnose'])
        self.assertNotIn('0.0.0.0', rt['gefunden'])

        lap = items(res, 'pc_ent')[0]
        self.assertFalse(lap['ok'])
        self.assertIn('10.12.5.0/25 statt 10.12.5.128/25', lap['diagnose'])

        ver = items(res, 'pc_ver')[0]
        self.assertFalse(ver['ok'])
        self.assertIn('nicht auswertbar', ver['gefunden'])

    def test_unconfigured_gets_no_free_points(self):
        st = F.novatech_solution(5)
        for name, d in st['devices'].items():
            if d['kind'] == 'ios':
                # wie am UCS-Client (E4, Task #55): IOSv-Router haben "no ip domain lookup" ab Werk
                d['config'] = '\n'.join(['Building configuration...', 'hostname Router', '!'] +
                                        (['no ip domain lookup', '!'] if name.startswith('R-') else []) + ['end', ''])
            else:
                d['show_ip'] = '\n'.join(['NAME        : PC1[1]', 'IP/MASK     : 0.0.0.0/0', 'GATEWAY     : 0.0.0.0',
                                          'DNS         : ', ''])
                d['pings'] = {}
        res, _ = run(st, NOVA, overrides={'x': 5})
        self.assertEqual(res['punkte'], 0, [(i['check'], i['geraet']) for c in res['kategorien'] for i in c['items'] if i['ok'] and i['max'] > 0])
        prov = items(res, 'rt_provider_privat')[0]
        self.assertIn('zählt erst', prov['diagnose'])

    def test_text_and_html_do_not_leak_secrets(self):
        res, _ = run(F.novatech_broken(5), NOVA)
        text = '\n'.join(E.enaf_eval_text(res))
        page = E.enaf_eval_html([res, dict(res, host='pc-2')])
        for out in (text, page):
            self.assertNotIn('0822455D0A16', out)
            self.assertNotIn('$9$', out)
        self.assertIn('ERGEBNIS', text)
        self.assertIn('<!doctype html>', page)
        self.assertIn('Warum ist das ein Fehler?', page)
        no_points = E.enaf_eval_html(res, show_points=False)
        self.assertNotIn('Punkte ·', no_points)

    def test_topology_check(self):
        topo = load('topologies/klasse1/plf_vorbereitung_novatech.yml')
        st = F.novatech_solution(5)
        nid = {}
        nodes = []
        for i, n in enumerate(topo['nodes']):
            nid[n['name']] = 'id%d' % i
            ports = []
            if n['type'] in ('iosv', 'iosvl2'):
                for a in range(4):
                    ports.append({'name': 'GigabitEthernet0/%d' % a, 'short_name': 'Gi0/%d' % a,
                                  'adapter_number': a, 'port_number': 0})
            else:
                for p in range(8):
                    ports.append({'name': 'Ethernet%d' % p, 'short_name': 'e%d' % p,
                                  'adapter_number': 0, 'port_number': p})
            nodes.append({'name': n['name'], 'node_id': nid[n['name']], 'status': 'started', 'ports': ports})

        def end(dev, port):
            m = port[-1]
            if port.startswith('Gi'):
                return {'node_id': nid[dev], 'adapter_number': int(m), 'port_number': 0}
            return {'node_id': nid[dev], 'adapter_number': 0, 'port_number': int(m)}
        links = [{'nodes': [end(*l['a']), end(*l['b'])]} for l in topo['links']]
        links[3] = {'nodes': [end('R-ZENTRALE', 'Gi0/3'), end('R-PROVIDER', 'Gi0/0')]}  # falsch gesteckt
        st['nodes'], st['links'] = nodes, links
        res, _ = run(st, NOVA, 'topologies/klasse1/plf_vorbereitung_novatech.yml')
        tcat = res['kategorien'][0]
        self.assertEqual(tcat['id'], 'topologie')
        bad = [i for i in tcat['items'] if not i['ok']]
        self.assertEqual(len(bad), 1)  # ZENTRALE<->PROVIDER auf falschem Port
        self.assertIn('falscher Port', bad[0]['diagnose'])


class TestOtherRubrics(unittest.TestCase):
    def test_all_rubrics_load_and_render(self):
        for dirpath, _d, files in os.walk(os.path.join(ROOT, 'evaluation')):
            for f in files:
                if not f.endswith('.yml'):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, f), ROOT).replace(os.sep, '/')
                rubric = load(rel)
                params = dict((k, (v or {}).get('standard', 1)) for k, v in (rubric.get('parameter') or {}).items())
                rendered = E.enaf_eval_render(rubric, params)
                E.enaf_eval_commands(rendered)
                E.enaf_eval_ping_jobs(rendered)
                res = E.enaf_evaluate({'devices': {}}, rendered, None, 'leer', {'values': params})
                self.assertEqual(res['punkte'], 0, rel)
                self.assertGreater(res['max'], 0, rel)
                for _cat, chk in E._iter_checks(rubric):
                    self.assertIn(chk.get('typ'), E.CHECKS, '%s: %s' % (rel, chk.get('id')))
                    self.assertTrue(chk.get('warum'), '%s: Check %s ohne "warum"' % (rel, chk.get('id')))


if __name__ == '__main__':
    unittest.main()
