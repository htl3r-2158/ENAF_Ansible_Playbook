# -*- coding: utf-8 -*-
"""Simulierte GNS3-Umgebung fuer Tests ohne echte Router (ENAF H6).

- HTTP:  /v2/projects, /v2/projects/<id>/nodes, /v2/projects/<id>/links  (Teilmenge der GNS3-2.2-API)
- Telnet-Konsolen je Geraet:
    IOS:  Setup-Dialog beim ersten Verbinden, Konsolen-Passwort (login), enable secret, Config-Modus,
          terminal length, show running-config / ip interface brief / vlan brief, ping, disable, exit
    VPCS: show ip, ping
  Am Verbindungsanfang werden Telnet-Optionen (IAC WILL ECHO ...) gesendet, wie bei GNS3.

Aufruf:  python3 tests/sim/gns3_sim.py --port 38080 --console-base 45000 [--scenario broken] [--password cisco]
Die Szenarien kommen aus tests/unit/fixtures.py (NovaTech, x = 5).
"""
import argparse
import json
import os
import re
import socketserver
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'unit'))
import fixtures as F  # noqa: E402

PROJECT_ID = '11111111-2222-3333-4444-555555555555'
IAC_INIT = bytes([255, 251, 1, 255, 251, 3, 255, 253, 24, 255, 250, 24, 1, 255, 240])
LOG = []


def build(scenario, x):
    state = F.novatech_broken(x) if scenario == 'broken' else F.novatech_solution(x)
    return state['devices']


class Device(object):
    def __init__(self, name, data, port, password):
        self.name, self.data, self.port = name, data, port
        self.kind = data.get('kind', 'ios')
        self.password = password
        self.booted = False
        self.stopped = not data.get('ok', True)


def make_handler(dev):
    class Handler(socketserver.BaseRequestHandler):
        def send(self, text):
            self.request.sendall(text.replace('\n', '\r\n').encode('ascii', 'replace'))

        def lines(self):
            buf = b''
            while True:
                chunk = self.request.recv(1024)
                if not chunk:
                    return
                buf += chunk
                while b'\r' in buf or b'\n' in buf:
                    idx = min(i for i in (buf.find(b'\r'), buf.find(b'\n')) if i >= 0)
                    line, buf = buf[:idx], buf[idx + 1:]
                    if buf[:1] in (b'\n', b'\0'):
                        buf = buf[1:]
                    clean = bytes(b for b in line if b < 128 and b not in (0,)).decode('ascii')
                    yield clean.strip()

        def handle(self):
            self.request.sendall(IAC_INIT)
            LOG.append((dev.name, 'connect'))
            if dev.kind == 'vpcs':
                return self.vpcs()
            return self.ios()

        def vpcs(self):
            prompt = '\n%s> ' % dev.name
            for cmd in self.lines():
                LOG.append((dev.name, cmd))
                if cmd == 'show ip':
                    self.send('\n' + dev.data.get('show_ip', '') + 'LPORT       : 20000\nMTU         : 1500\n')
                m = re.match(r'^ping (\S+)', cmd)
                if m:
                    ok = dev.data.get('pings', {}).get(m.group(1), {}).get('ok', False)
                    if ok:
                        self.send('\n84 bytes from %s icmp_seq=1 ttl=62 time=10.1 ms\n84 bytes from %s icmp_seq=2 ttl=62 time=9.8 ms\n' % (m.group(1), m.group(1)))
                    else:
                        self.send('\n%s icmp_seq=1 timeout\n%s icmp_seq=2 timeout\n' % (m.group(1), m.group(1)))
                self.send(prompt)

        def ios(self):
            mode = 'setup' if not dev.booted else ('login' if dev.password else 'user')
            dev.booted = True
            if mode == 'setup':
                self.send('\n         --- System Configuration Dialog ---\n\nWould you like to enter the initial configuration dialog? [yes/no]: ')
            host = dev.name
            pw_wait = None
            for cmd in self.lines():
                LOG.append((dev.name, cmd if pw_wait is None else '<password>'))
                if pw_wait:
                    if cmd == dev.password:
                        mode = 'priv' if pw_wait == 'enable' else 'user'
                        pw_wait = None
                    else:
                        self.send('\n% Bad secrets\n' if pw_wait == 'enable' else '\n% Login invalid\n')
                        self.send('\nPassword: ')
                        continue
                elif mode == 'setup':
                    if cmd == 'no':
                        mode = 'login' if dev.password else 'user'
                        self.send('\n\nPress RETURN to get started!\n')
                        continue
                    self.send("\n% Please answer 'yes' or 'no'.\nWould you like to enter the initial configuration dialog? [yes/no]: ")
                    continue
                elif mode == 'login':
                    pw_wait = 'login'
                    self.send('\n\nUser Access Verification\n\nPassword: ')
                    continue
                elif cmd == 'enable' and mode == 'user':
                    if dev.password:
                        pw_wait = 'enable'
                        self.send('\nPassword: ')
                        continue
                    mode = 'priv'
                elif cmd == 'disable':
                    mode = 'user'
                elif cmd == 'exit':
                    LOG.append((dev.name, 'logout'))
                    return
                elif cmd == 'end':
                    mode = 'priv'
                elif cmd == 'show running-config':
                    cfg = dev.data['config']
                    self.send('\n' + cfg.rstrip() + '\n')
                elif cmd == 'show ip interface brief':
                    self.send('\nInterface              IP-Address      OK? Method Status                Protocol\n'
                              'GigabitEthernet0/0     unassigned      YES unset  up                    up\n')
                elif cmd.startswith('show '):
                    self.send('\n' + dev.data.get('outputs', {}).get(cmd, '% Invalid input detected') + '\n')
                elif cmd.startswith('ping '):
                    target = cmd.split()[1]
                    ok = dev.data.get('pings', {}).get(target, {}).get('ok', False)
                    self.send('\nType escape sequence to abort.\nSending 3, 100-byte ICMP Echos to %s, timeout is 1 seconds:\n%s\n'
                              'Success rate is %s percent (%s/3)\n' % (target, '!!!' if ok else '...',
                                                                       100 if ok else 0, 3 if ok else 0))
                elif cmd in ('', 'terminal length 0', 'terminal no length'):
                    pass
                elif cmd.startswith('conf'):
                    LOG.append((dev.name, 'VERBOTEN: ' + cmd))
                self.send('\n%s%s' % (host, '#' if mode == 'priv' else '>'))
    return Handler


def build_links(nodes, topology_file):
    """Kabel wie in der H2-Topologiedatei (Portnamen -> Adapter/Port der simulierten Nodes)."""
    if not topology_file or not os.path.exists(topology_file):
        return []
    import yaml
    with open(topology_file, encoding='utf-8') as fh:
        topo = yaml.safe_load(fh)
    by_name = dict((n['name'], n) for n in nodes)
    links = []
    for lk in topo.get('links', []):
        ends = []
        for dev, port in (lk['a'], lk['b']):
            node = by_name.get(dev)
            if not node:
                break
            want = port.lower().replace(' ', '')
            match = next((p for p in node['ports'] if want in (p['name'].lower(), p['short_name'].lower())), None)
            if match is None:
                break
            ends.append({'node_id': node['node_id'], 'adapter_number': match['adapter_number'],
                         'port_number': match['port_number']})
        if len(ends) == 2:
            links.append({'link_id': 'l%02d' % len(links), 'nodes': ends})
    return links


IMAGES = {'iosv': 'vios-adventerprisek9-m.spa.159-3.m6.qcow2',
          'iosvl2': 'vios_l2-adventerprisek9-m.ssa.high_iron_20200929.qcow2'}


def build_project_file(nodes, links, topology_file, name):
    """.gns3-Projektdatei wie GNS3 2.2 sie schreibt (Teilmenge, die tools/gns3_to_yaml.py braucht)."""
    import yaml
    topo = {}
    if topology_file and os.path.exists(topology_file):
        with open(topology_file, encoding='utf-8') as fh:
            topo = yaml.safe_load(fh)
    meta = dict((n['name'], n) for n in topo.get('nodes', []))
    out_nodes = []
    for n in nodes:
        t = meta.get(n['name'], {})
        typ = t.get('type') or ('vpcs' if n['node_type'] == 'vpcs' else 'iosv')
        e = {'node_id': n['node_id'], 'name': n['name'], 'x': t.get('x', 0), 'y': t.get('y', 0), 'z': 1,
             'symbol': t.get('symbol', ''), 'compute_id': 'vm',
             'label': {'x': (t.get('label') or {}).get('x', 0), 'y': (t.get('label') or {}).get('y', -25),
                       'text': n['name'], 'rotation': 0,
                       'style': topo.get('node_label_style', 'font-family: TypeWriter;font-size: 10.0;')}}
        if n['node_type'] == 'qemu':
            e.update({'node_type': 'qemu', 'port_name_format': 'Gi0/{0}' if typ == 'iosv' else 'Gi{1}/{0}',
                      'port_segment_size': 0 if typ == 'iosv' else 4,
                      'properties': {'hda_disk_image': IMAGES.get(typ, IMAGES['iosv']),
                                     'adapters': 4 if typ == 'iosv' else 8}})
        elif n['node_type'] == 'ethernet_switch':
            e.update({'node_type': 'ethernet_switch', 'properties': {'ports_mapping': [
                {'name': 'Ethernet%d' % k, 'port_number': k, 'type': 'access', 'vlan': 1} for k in range(8)]}})
        else:
            e.update({'node_type': n['node_type'], 'properties': {}})
        out_nodes.append(e)
    return json.dumps({'name': name, 'project_id': PROJECT_ID, 'type': 'topology', 'revision': 9, 'version': '2.2.61',
                       'scene_width': topo.get('project', {}).get('scene_width', 2000),
                       'scene_height': topo.get('project', {}).get('scene_height', 1000),
                       'topology': {'nodes': out_nodes, 'links': [dict(l, link_style={}) for l in links],
                                    'drawings': [], 'computes': []}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=38080)
    ap.add_argument('--console-base', type=int, default=45000)
    ap.add_argument('--scenario', default='solution')
    ap.add_argument('--password', default='')
    ap.add_argument('--x', type=int, default=5)
    ap.add_argument('--log', default='')
    ap.add_argument('--topology', default=os.path.join(os.path.dirname(__file__), '..', '..', 'topologies', 'klasse1',
                                                       'plf_vorbereitung_novatech.yml'))
    a = ap.parse_args()

    devices = []
    for i, (name, data) in enumerate(sorted(build(a.scenario, a.x).items())):
        devices.append(Device(name, data, a.console_base + i, a.password))
    servers = []
    for d in devices:
        if d.stopped:
            continue
        srv = socketserver.ThreadingTCPServer(('127.0.0.1', d.port), make_handler(d))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)

    nodes = [{
        'name': d.name, 'node_id': 'n%02d' % i, 'node_type': 'vpcs' if d.kind == 'vpcs' else 'qemu',
        'status': 'stopped' if d.stopped else 'started', 'console': d.port, 'console_host': '0.0.0.0',
        'console_type': 'telnet',
        'ports': ([{'name': 'Ethernet0', 'short_name': 'e0', 'adapter_number': 0, 'port_number': 0}] if d.kind == 'vpcs'
                  else [{'name': 'GigabitEthernet%d/%d' % (k // 4, k % 4), 'short_name': 'Gi%d/%d' % (k // 4, k % 4),
                         'adapter_number': k, 'port_number': 0} for k in range(8)])} for i, d in enumerate(devices)]
    nodes.append({'name': 'SW-INTERNET', 'node_id': 'sw', 'node_type': 'ethernet_switch', 'status': 'started',
                  'console': None, 'console_host': '0.0.0.0', 'console_type': 'none',
                  'ports': [{'name': 'Ethernet%d' % k, 'short_name': 'e%d' % k, 'adapter_number': 0, 'port_number': k}
                            for k in range(8)]})
    links = build_links(nodes, a.topology)
    project_file = build_project_file(nodes, links, a.topology, 'PLF_Vorbereitung_NovaTech')

    class Api(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            p = self.path
            if p == '/v2/projects':
                body = [{'name': 'PLF_Vorbereitung_NovaTech', 'project_id': PROJECT_ID, 'status': 'opened',
                         'filename': 'PLF_Vorbereitung_NovaTech.gns3'},
                        {'name': 'Anderes', 'project_id': 'x', 'status': 'closed'}]
            elif p == '/v2/projects/%s/nodes' % PROJECT_ID:
                body = nodes
            elif p == '/v2/projects/%s/links' % PROJECT_ID:
                body = links
            elif p == '/v2/projects/%s/files/PLF_Vorbereitung_NovaTech.gns3' % PROJECT_ID:
                data = project_file.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            elif p == '/_log':          # nur Simulator: alle empfangenen Konsolenbefehle
                body = LOG
            else:
                self.send_response(404)
                self.end_headers()
                return
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    api = ThreadingHTTPServer(('127.0.0.1', a.port), Api)
    print('GNS3-Simulator laeuft: http://127.0.0.1:%d (%d Konsolen ab %d)' % (a.port, len(servers), a.console_base),
          flush=True)
    try:
        api.serve_forever()
    finally:
        if a.log:
            with open(a.log, 'w') as fh:
                json.dump(LOG, fh)


if __name__ == '__main__':
    main()
