# -*- coding: utf-8 -*-
"""Schreibt simulierte Ist-Staende (NovaTech, x=5) als JSON fuer Ansible-Testlaeufe ohne Windows-PC.

python3 tests/sim/make_state.py <zielordner>
  -> solution.json, broken.json   (fuer playbooks/h6_auswertung.yml)
  -> capture.json                 (Musterloesung inkl. .gns3-Projektdatei und Ping-Matrix fuer
                                   playbooks/enaf_aufgabe_erfassen.yml)
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'unit'))
import fixtures as F  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def capture_state():
    sim = _load('gns3_sim_t', os.path.join(HERE, 'gns3_sim.py'))
    aufgabe = _load('enaf_aufgabe_t', os.path.join(ROOT, 'roles', 'enaf_eval', 'filter_plugins', 'enaf_aufgabe.py'))
    state = F.novatech_solution(5)
    topo = os.path.join(ROOT, 'topologies', 'klasse1', 'plf_vorbereitung_novatech.yml')
    nodes = []
    for i, (name, dev) in enumerate(sorted(state['devices'].items())):
        ports = ([{'name': 'Ethernet0', 'short_name': 'e0', 'adapter_number': 0, 'port_number': 0}] if dev['kind'] == 'vpcs'
                 else [{'name': 'GigabitEthernet%d/%d' % (k // 4, k % 4), 'short_name': 'Gi%d/%d' % (k // 4, k % 4),
                        'adapter_number': k, 'port_number': 0} for k in range(8)])
        nodes.append({'name': name, 'node_id': 'n%02d' % i, 'node_type': 'vpcs' if dev['kind'] == 'vpcs' else 'qemu',
                      'status': 'started', 'ports': ports})
    nodes.append({'name': 'SW-INTERNET', 'node_id': 'sw', 'node_type': 'ethernet_switch', 'status': 'started',
                  'ports': [{'name': 'Ethernet%d' % k, 'short_name': 'e%d' % k, 'adapter_number': 0, 'port_number': k}
                            for k in range(8)]})
    links = sim.build_links(nodes, topo)
    state.update({'ok': True, 'nodes': nodes, 'links': links,
                  'project_file': sim.build_project_file(nodes, links, topo, state['project'])})
    # Ping-Matrix: Gateway und Ziele aus den Testdaten erreichbar, alles andere (z. B. DNS ohne NAT) nicht
    for src, targets in aufgabe.enaf_aufgabe_ping_jobs(state).items():
        dev = state['devices'][src]
        known = dev.get('pings') or {}
        gw = aufgabe._core().parse_vpcs(dev['show_ip'])['gateway']
        dev['pings'] = dict((t, {'ok': bool(known.get(t, {}).get('ok')) or t == gw}) for t in targets)
    return state


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    os.makedirs(out, exist_ok=True)
    states = {'solution': F.novatech_solution(5), 'broken': F.novatech_broken(5), 'capture': capture_state()}
    for name, state in states.items():
        state['ok'] = True
        with open(os.path.join(out, name + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(state, fh)
    print('geschrieben:', out, ', '.join(sorted(states)))


if __name__ == '__main__':
    main()
