# -*- coding: utf-8 -*-
"""ENAF Ziel-H6/H7 - Neue Aufgabe aus einer Musterloesung erzeugen.

Die Lehrkraft baut die Topologie in GNS3 und loest sie einmal selbst. Aus dem ausgelesenen Ist-Stand
(Get-EnafDeviceState.ps1, inkl. .gns3-Projektdatei und Pings) entstehen:
  * die Topologie-Datei fuer H2 (ueber tools/gns3_to_yaml.py von Henry - gleiches Format)
  * ein vollstaendiges Bewertungsschema (Format: evaluation/README.md, Schema: schemas/enaf-bewertung.schema.json)

Filter:
  enaf_aufgabe_topologie(projekt_json, klasse, beschreibung, name) -> {'yaml', 'topo', 'warnungen'}
  enaf_aufgabe_ping_jobs(state, max_pings)                         -> {vpcs: [ziel-ip, ...]}
  enaf_aufgabe_bewertung(state, topo, optionen)                    -> Bewertungsschema (dict)
  enaf_aufgabe_yaml(bewertung)                                     -> YAML-Text mit Kommentaren
Wird auch von tools/enaf_aufgabe.py (Kommandozeile) verwendet.
"""
from __future__ import absolute_import, division, print_function

import datetime
import importlib.util
import ipaddress
import json
import os
import re
from collections import OrderedDict

import yaml

__metaclass__ = type

_HERE = os.path.dirname(os.path.abspath(__file__))
_MODULES = {}


def _load(name, path):
    if name not in _MODULES:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODULES[name] = mod
    return _MODULES[name]


def _py(o):
    """Ansible >= 2.19 reicht Werte als getaggte Unterklassen (str, int, dict ...) weiter.
    PyYAML kann diese nicht schreiben -> rekursiv in reine Python-Typen umwandeln."""
    if isinstance(o, dict):
        return OrderedDict((str(k), _py(v)) for k, v in o.items())
    if isinstance(o, (list, tuple)):
        return [_py(v) for v in o]
    if isinstance(o, bool):
        return bool(o)
    if isinstance(o, int):
        return int(o)
    if isinstance(o, float):
        return float(o)
    if isinstance(o, str):
        return str(o)
    return o


def _core():
    return _load('enaf_eval_core', os.path.join(_HERE, 'enaf_eval.py'))


def _converter():
    return _load('enaf_gns3_to_yaml', os.path.join(_HERE, '..', '..', '..', 'tools', 'gns3_to_yaml.py'))


# ---------------------------------------------------------------------------------------------
# Topologie (H2-Format, Konverter von Henry)
# ---------------------------------------------------------------------------------------------
def enaf_aufgabe_topologie(projekt_json, klasse=None, beschreibung=None, name=None):
    projekt_json, klasse, beschreibung, name = _py(projekt_json), _py(klasse), _py(beschreibung), _py(name)
    conv = _converter()
    proj = json.loads(projekt_json) if isinstance(projekt_json, str) else projekt_json
    if name:
        proj['name'] = name
    klasse = int(re.sub(r'\D', '', str(klasse))) if klasse not in (None, '') else None
    topo, warnings, _raw = conv.convert(proj, {}, klasse, beschreibung or None, 'GNS3-Projekt ' + str(proj.get('name')))
    text = conv.to_yaml(topo)
    back = yaml.safe_load(text)
    plan = conv.gns3topo.gns3topo_plan(back, dict((t, t) for t in set(n['type'] for n in back['nodes'])))
    return {'yaml': text, 'topo': back, 'warnungen': list(warnings) + list(plan['errors'])}


# ---------------------------------------------------------------------------------------------
# Ping-Matrix: jedes Endgeraet -> jedes andere Endgeraet und das eigene Gateway
# ---------------------------------------------------------------------------------------------
def _vpcs_hosts(state):
    E = _core()
    out = OrderedDict()
    for name in sorted((state or {}).get('devices', {}) or {}):
        dev = state['devices'][name]
        if dev.get('kind') == 'vpcs' and dev.get('ok'):
            v = E.parse_vpcs(dev.get('show_ip', ''))
            if v['ip']:
                out[name] = v
    return out


def enaf_aufgabe_ping_jobs(state, max_pings=40):
    state = _core().check_state(_py(state) or {})
    hosts = _vpcs_hosts(state)
    jobs, count = OrderedDict(), 0
    for src, v in hosts.items():
        targets = []
        if v['gateway']:
            targets.append(v['gateway'])
        targets += [w['ip'] for dst, w in hosts.items() if dst != src and w['ip'] not in targets]
        for t in targets:
            if count >= int(max_pings):
                break
            jobs.setdefault(src, []).append(t)
            count += 1
    return dict(jobs)


# ---------------------------------------------------------------------------------------------
# Bewertungsschema aus der Musterloesung
# ---------------------------------------------------------------------------------------------
NOISE_IF_LINES = re.compile(r'^(no ip address|duplex auto|speed auto|media-type rj45|negotiation auto|shutdown|'
                            r'no shutdown|no mop enabled|no mop sysid|no keepalive|description .*|ip address .*|'
                            r'no ip route-cache.*|no cdp enable|cdp enable)$')
DEFAULT_HOSTNAMES = ('router', 'switch', 'ios', 'iosv', 'vios')
# Zeilen, die IOSv/IOSvL2 schon ab Werk in der Running-Config haben -> keine (Gratis-)Punkte dafuer
DEFAULT_GLOBAL_LINES = ('spanning-tree mode pvst', 'spanning-tree extend system-id',
                        'vlan internal allocation policy ascending', 'vtp mode server', 'vtp domain ')

WARUM = {
    'hostname': 'Der Hostname identifiziert das Gerät im Prompt, in Logs und bei CDP. Mit dem Standardnamen ist '
                'bei mehreren Geräten nicht erkennbar, auf welchem man arbeitet.',
    'enable_secret': 'Schützt den privilegierten Modus. "enable secret" speichert das Passwort als Hash, '
                     '"enable password" nur im Klartext bzw. leicht umkehrbar.',
    'console': 'Ohne Passwort und "login" hat jeder mit Konsolenzugang sofort eine Sitzung am Gerät.',
    'vty': 'Über VTY (Telnet/SSH) kommt man über das Netz auf das Gerät. Ohne Passwort/Login ist der '
           'Fernzugang ungeschützt bzw. gar nicht möglich.',
    'banner': 'Das Banner warnt vor unbefugtem Zugriff.',
    'spe': 'Ohne "service password-encryption" stehen Konsolen- und VTY-Passwörter im Klartext in der Konfiguration.',
    'domain_lookup': 'Tippfehler im Exec-Modus werden sonst per DNS als Hostname aufgelöst und blockieren die Konsole.',
    'global': 'Laut Musterlösung gehört diese Einstellung zur Konfiguration von {dev}.',
    'interface': 'Laut Musterlösung hat {dev} {iface} die Adresse {ip} (Netz {net}). Falsche Adresse/Maske oder ein '
                 'deaktiviertes Interface trennt dieses Netz vom Rest der Topologie.',
    'interface_up': 'Das Interface muss aktiv sein ("no shutdown"), sonst funktionieren der Link und alle '
                    'Subinterfaces darauf nicht.',
    'interface_cfg': 'Diese Einstellungen von {dev} {iface} sind Teil der Musterlösung (z. B. VLAN-Zuordnung, '
                     'Trunk, Router-on-a-Stick, DHCP-Relay, NAT oder ACL).',
    'route': 'Ohne diese Route kennt {dev} das Netz {net} nicht – Pakete dorthin werden verworfen oder nehmen '
             'den falschen Weg.',
    'default_route': 'Ohne Default-Route schickt {dev} Pakete in unbekannte Netze nicht weiter.',
    'default_gateway': 'Ein Layer-2-Switch routet nicht. Ohne "ip default-gateway" ist er aus anderen Netzen '
                       'nicht erreichbar (Fernwartung).',
    'routing_protocol': 'Diese Einstellungen bestimmen, welche Netze {dev} mit den anderen Routern austauscht.',
    'dhcp_pool': 'Der DHCP-Pool verteilt Adresse, Gateway und DNS an die Endgeräte des Netzes.',
    'dhcp_excluded': 'Statisch vergebene Adressen (Gateway, Server, Switch) dürfen nicht per DHCP verteilt werden.',
    'acl': 'Die Zugriffsliste setzt die Sicherheitsvorgabe der Angabe um.',
    'vlans': 'Ein Switch leitet Frames nur für VLANs weiter, die in seiner VLAN-Datenbank existieren – auch als '
             'reiner Transit-Switch.',
    'etherchannel': '"(SU)" bedeutet: Bündel in Betrieb. Sonst laufen die Leitungen einzeln und STP blockiert '
                    'einen Teil davon.',
    'vtp': 'VTP-Domain und -Modus müssen stimmen, damit VLANs zwischen den Switches verteilt werden.',
    'vpcs': 'Ohne passende Adresse und Gateway kann das Endgerät sein Netz nicht verlassen.',
    'vpcs_dhcp': 'Das Endgerät muss per DHCP eine Adresse aus dem richtigen Netz erhalten (Pool, VLAN, Relay).',
    'ping_ok': 'In der Musterlösung erreicht {src} das Ziel {dst}. Scheitert der Ping, stimmt auf dem Weg etwas nicht '
               '(Adresse, Gateway, Route, VLAN, Trunk).',
    'ping_nok': 'In der Musterlösung ist {dst} von {src} aus NICHT erreichbar (z. B. ACL oder bewusst fehlende '
                'Route laut Angabe). Ist es erreichbar, fehlt eine geforderte Einschränkung.',
}

KATEGORIEN = [('grund', 'Grundkonfiguration'), ('schnittstellen', 'Schnittstellen und Adressen'),
              ('switching', 'Switching (VLANs, Trunks, STP, EtherChannel)'), ('routing', 'Routing'),
              ('dienste', 'Dienste (DHCP, NAT, ACL, DNS)'), ('endgeraete', 'Endgeräte'),
              ('tests', 'Erreichbarkeit (Ping-Tests aus der Musterlösung)')]

GLOBAL_PREFIXES = [
    ('routing', ('ip routing', 'ipv6 unicast-routing')),
    ('switching', ('spanning-tree ', 'vtp ')),
    ('dienste', ('ip dhcp excluded-address ', 'ip nat ', 'access-list ', 'ip name-server ', 'ip dns server',
                 'ip host ', 'ntp server ')),
    ('grund', ('ip domain name ', 'ip domain-name ', 'ip ssh version ', 'username ', 'login block-for ')),
]
SECTION_PREFIXES = [
    ('routing', re.compile(r'^router (ospf|rip|eigrp|bgp)\b')),
    ('dienste', re.compile(r'^ip dhcp pool \S+')),
    ('dienste', re.compile(r'^ip access-list (standard|extended) \S+')),
]


def _slug(text):
    return re.sub(r'_+', '_', re.sub(r'[^a-z0-9]+', '_', str(text).lower())).strip('_')


_RX_SPECIAL = '.^$*+?{}[]\\|()'


def _esc(text):
    """Wie re.escape, aber nur echte Regex-Sonderzeichen - Leerzeichen und Bindestriche bleiben lesbar."""
    return ''.join('\\' + ch if ch in _RX_SPECIAL else ch for ch in str(text))


def _rx_line(line):
    return '^' + _esc(line.strip()) + '$'


class _Builder(object):
    def __init__(self, punkte):
        self.cats = OrderedDict((k, []) for k, _t in KATEGORIEN)
        self.ids = set()
        self.punkte = punkte

    def add(self, cat, chk):
        base = _slug(chk['id'])[:60] or 'check'
        cid, n = base, 2
        while cid in self.ids:
            cid, n = '%s_%d' % (base, n), n + 1
        self.ids.add(cid)
        chk['id'] = cid
        chk.setdefault('punkte', self.punkte.get(cat, 1))
        ordered = OrderedDict()
        for key in ('id', 'titel', 'typ', 'geraete'):
            if key in chk:
                ordered[key] = chk[key]
        for key, val in chk.items():
            if key not in ordered and key not in ('punkte', 'warum', 'hinweis'):
                ordered[key] = val
        ordered['punkte'] = chk['punkte']
        ordered['warum'] = chk.get('warum', '')
        if chk.get('hinweis'):
            ordered['hinweis'] = chk['hinweis']
        self.cats[cat].append(dict(ordered))


def _device_types(state, topo):
    """Router/Switch/PC aus der Topologie (type) bzw. der Konfiguration ableiten."""
    E = _core()
    types = {}
    for n in (topo or {}).get('nodes', []) or []:
        types[n['name']] = n.get('type')
    out = {}
    for name, dev in sorted(((state or {}).get('devices', {}) or {}).items()):
        if not dev.get('ok'):
            continue
        if dev.get('kind') == 'vpcs':
            out[name] = 'pc'
            continue
        t = types.get(name, '')
        cfg = E.parse_ios(dev.get('config', ''))
        is_switch = t == 'iosvl2' or any(c.startswith('switchport') for i in cfg['interfaces'].values()
                                         for c in i['children'])
        out[name] = 'switch' if is_switch and 'ip routing' not in cfg['global'] else 'router'
    return out


def _grund(b, parsed, names):
    feats = OrderedDict()

    def mark(key, dev):
        feats.setdefault(key, []).append(dev)

    for dev in names:
        p = parsed[dev]
        host = p['hostname']
        if host and host.lower() not in DEFAULT_HOSTNAMES:
            mark('hostname' if host.lower() == dev.lower() else 'hostname_anders', dev)
        g = p['global']
        if any(l.startswith('enable secret ') for l in g):
            mark('enable_secret', dev)
        elif any(l.startswith('enable password ') for l in g):
            mark('enable_password', dev)
        for sec in p['sections']:
            if sec['parent'] == 'line con 0' and any(c.startswith('password ') for c in sec['children']):
                mark('console', dev)
            if sec['parent'].startswith('line vty 0 ') and any(c.startswith(('password ', 'login local'))
                                                               for c in sec['children']):
                mark('vty:' + sec['parent'] + ':' + '|'.join(
                    c for c in sec['children'] if c.startswith(('login', 'transport input ssh', 'access-class'))), dev)
        if 'banner motd' in g:
            mark('banner', dev)
        if 'service password-encryption' in g:
            mark('spe', dev)
        if any(re.match(r'^no ip domain[- ]lookup', l) for l in g):
            mark('domain_lookup', dev)

    for key, devs in feats.items():
        if key == 'hostname':
            b.add('grund', {'id': 'hostname', 'titel': 'Hostname laut Plan', 'typ': 'hostname', 'geraete': devs,
                            'warum': WARUM['hostname']})
        elif key == 'hostname_anders':
            for dev in devs:
                b.add('grund', {'id': 'hostname_' + dev, 'titel': 'Hostname %s' % dev, 'typ': 'hostname',
                                'geraete': dev, 'erwartet': parsed[dev]['hostname'], 'warum': WARUM['hostname']})
        elif key == 'enable_secret':
            b.add('grund', {'id': 'enable_secret', 'titel': 'Privileged-Mode mit enable secret', 'typ': 'config',
                            'geraete': devs, 'muss': '^enable secret ', 'erwartet_text': 'enable secret <Passwort>',
                            'warum': WARUM['enable_secret'],
                            'typische_fehler': [{'regex': '^enable password ',
                                                 'diagnose': '"enable password" statt "enable secret" verwendet'}]})
        elif key == 'enable_password':
            b.add('grund', {'id': 'enable_password', 'titel': 'Privileged-Mode mit Passwort', 'typ': 'config',
                            'geraete': devs, 'eines_von': ['^enable secret ', '^enable password '],
                            'erwartet_text': 'enable secret/password <Passwort>', 'warum': WARUM['enable_secret']})
        elif key == 'console':
            b.add('grund', {'id': 'console', 'titel': 'Konsole mit Passwort und login', 'typ': 'abschnitt',
                            'geraete': devs, 'abschnitt': '^line con 0$', 'muss': ['^password ', '^login'],
                            'warum': WARUM['console']})
        elif key.startswith('vty:'):
            _v, parent, extra = key.split(':', 2)
            muss = ['^password '] if 'login local' not in extra else []
            muss += [_rx_line(c) for c in extra.split('|') if c]
            b.add('grund', {'id': 'vty', 'titel': 'VTY-Zugang (%s)' % parent, 'typ': 'abschnitt', 'geraete': devs,
                            'abschnitt': '^' + _esc(parent) + '$', 'muss': muss or ['^password '],
                            'warum': WARUM['vty']})
        elif key == 'banner':
            b.add('grund', {'id': 'banner', 'titel': 'Banner (MOTD)', 'typ': 'config', 'geraete': devs,
                            'muss': '^banner motd', 'erwartet_text': 'banner motd #...#', 'warum': WARUM['banner']})
        elif key == 'spe':
            b.add('grund', {'id': 'spe', 'titel': 'Passwörter verschlüsselt', 'typ': 'config', 'geraete': devs,
                            'muss': '^service password-encryption', 'warum': WARUM['spe']})
        elif key == 'domain_lookup':
            chk = {'id': 'domain_lookup', 'titel': 'no ip domain-lookup', 'typ': 'config', 'geraete': devs,
                   'muss': '^no ip domain[- ]lookup', 'erwartet_text': 'no ip domain-lookup',
                   'warum': WARUM['domain_lookup']}
            if set(devs) <= set(feats.get('hostname', [])):
                chk['voraussetzung'] = 'hostname'   # IOSv hat die Zeile ab Werk -> keine Gratispunkte
            b.add('grund', chk)


def _interfaces(b, dev, p, role):
    E = _core()
    subif_parents = set(n.split('.')[0] for n in p['interfaces'] if '.' in n)
    for name, itf in p['interfaces'].items():
        if itf['shutdown']:
            continue
        short = E.short_iface(name)
        if itf['ip']:
            net = E.to_network(itf['ip'], itf['mask'])
            b.add('schnittstellen', {
                'id': 'if_%s_%s' % (dev, short), 'titel': '%s %s' % (dev, short), 'typ': 'interface', 'geraete': dev,
                'interface': short, 'ip': net.with_prefixlen,
                'warum': WARUM['interface'].format(dev=dev, iface=short, ip=net.with_prefixlen, net=net.network)})
        elif role == 'router' and name in subif_parents:
            b.add('schnittstellen', {'id': 'if_%s_%s_aktiv' % (dev, short), 'titel': '%s %s aktiv' % (dev, short),
                                     'typ': 'interface', 'geraete': dev, 'interface': short,
                                     'warum': WARUM['interface_up']})
        extra = [c for c in itf['children'] if not NOISE_IF_LINES.match(c)]
        if not extra:
            continue
        first = extra[0]
        cat = 'switching' if first.startswith(('switchport', 'channel-group', 'spanning-tree')) else (
            'schnittstellen' if first.startswith('encapsulation') else 'dienste')
        b.add(cat, {'id': 'cfg_%s_%s' % (dev, short), 'titel': '%s %s: %s' % (dev, short, ', '.join(
            sorted(set(c.split()[0] if not c.startswith('switchport') else ' '.join(c.split()[:2]) for c in extra)))),
            'typ': 'abschnitt', 'geraete': dev, 'abschnitt': '^interface ' + _esc(name) + '$',
            'muss': [_rx_line(c) for c in extra],
            'warum': WARUM['interface_cfg'].format(dev=dev, iface=short)})


def _routing_and_services(b, dev, p):
    for r in p['routes']:
        if not r.get('network'):
            continue
        net = ipaddress.IPv4Network(r['network'])
        chk = {'id': 'rt_%s_%s' % (dev, 'default' if net.prefixlen == 0 else str(net)), 'typ': 'route',
               'geraete': dev, 'ziel': str(net)}
        if r['next_hop']:
            chk['next_hop'] = r['next_hop']
        if r['interface']:
            chk['interface'] = _core().short_iface(r['interface'])
        if net.prefixlen == 0:
            chk['titel'] = '%s Default-Route' % dev
            chk['warum'] = WARUM['default_route'].format(dev=dev)
        else:
            chk['titel'] = '%s -> %s' % (dev, net)
            chk['warum'] = WARUM['route'].format(dev=dev, net=net)
        b.add('routing', chk)
    if p['default_gateway']:
        b.add('switching', {'id': 'gw_%s' % dev, 'titel': '%s Default-Gateway' % dev, 'typ': 'default_gateway',
                            'geraete': dev, 'ip': p['default_gateway'], 'warum': WARUM['default_gateway']})
    for sec in p['sections']:
        parent = sec['parent']
        if sec['children']:
            for cat, rx in SECTION_PREFIXES:
                if rx.match(parent):
                    kind = 'routing_protocol' if cat == 'routing' else (
                        'dhcp_pool' if parent.startswith('ip dhcp pool') else 'acl')
                    b.add(cat, {'id': '%s_%s' % (dev, parent), 'titel': '%s: %s' % (dev, parent), 'typ': 'abschnitt',
                                'geraete': dev, 'abschnitt': _rx_line(parent),
                                'muss': [_rx_line(c) for c in sec['children']],
                                'warum': WARUM[kind].format(dev=dev),
                                'hinweis': 'Automatisch aus der Musterlösung - gleichwertige Schreibweisen ggf. als '
                                           'eines_von ergänzen.'})
                    break
            continue
        if parent.startswith(DEFAULT_GLOBAL_LINES):
            continue
        for cat, prefixes in GLOBAL_PREFIXES:
            if parent.startswith(prefixes):
                kind = 'dhcp_excluded' if parent.startswith('ip dhcp excluded') else (
                    'acl' if parent.startswith('access-list') else 'global')
                b.add(cat, {'id': '%s_%s' % (dev, parent[:40]), 'titel': '%s: %s' % (dev, parent if not parent.startswith(
                    'username ') else ' '.join(parent.split()[:2])), 'typ': 'config', 'geraete': dev,
                    'muss': _rx_line(parent) if not parent.startswith('username ') else
                    '^' + _esc(' '.join(parent.split()[:2])) + ' ',
                    'warum': WARUM[kind].format(dev=dev)})
                break


def _outputs(b, dev, st):
    out = (st.get('outputs') or {})
    vlan = (out.get('show vlan brief') or '').replace('\r', '')
    if vlan and 'Invalid input' not in vlan:
        vl = []
        for line in vlan.split('\n'):
            m = re.match(r'^(\d+)\s+(\S+)\s+(active|act/lshut|suspended)', line)
            if m and int(m.group(1)) not in (1, 1002, 1003, 1004, 1005):
                vl.append((m.group(1), m.group(2)))
        if vl:
            b.add('switching', {'id': 'vlans_%s' % dev, 'titel': '%s: VLANs %s' % (dev, ', '.join(v for v, _n in vl)),
                                'typ': 'ausgabe', 'geraete': dev, 'befehl': 'show vlan brief',
                                'muss': ['^%s\\s+%s\\s' % (v, _esc(n)) for v, n in vl],
                                'erwartet_text': ', '.join('VLAN %s (%s)' % (v, n) for v, n in vl),
                                'warum': WARUM['vlans']})
    ec = (out.get('show etherchannel summary') or '').replace('\r', '')
    pos = sorted(set(re.findall(r'\b(Po\d+)\((S[UD])\)', ec)))
    if pos and 'Invalid input' not in ec:
        b.add('switching', {'id': 'etherchannel_%s' % dev, 'titel': '%s: EtherChannel %s' % (dev, ', '.join(p for p, _s in pos)),
                            'typ': 'ausgabe', 'geraete': dev, 'befehl': 'show etherchannel summary',
                            'muss': ['%s\\(SU\\)' % p for p, _s in pos], 'warum': WARUM['etherchannel']})
    vtp = (out.get('show vtp status') or '').replace('\r', '')
    dom = re.search(r'VTP Domain Name\s*:\s*(\S+)', vtp)
    mode = re.search(r'VTP Operating Mode\s*:\s*(\S+)', vtp)
    if dom and mode and 'Invalid input' not in vtp:
        b.add('switching', {'id': 'vtp_%s' % dev, 'titel': '%s: VTP %s (%s)' % (dev, mode.group(1), dom.group(1)),
                            'typ': 'ausgabe', 'geraete': dev, 'befehl': 'show vtp status',
                            'muss': ['VTP Domain Name\\s*:\\s*%s' % _esc(dom.group(1)),
                                     'VTP Operating Mode\\s*:\\s*%s' % _esc(mode.group(1))],
                            'warum': WARUM['vtp']})


def _parametrize(obj, param):
    """Literale wie 172.31.5. durch 172.31.{{ x }}. ersetzen (auch in Regex-Texten)."""
    name, wert, muster = param['name'], str(param['wert']), param.get('muster') or []
    rules = []
    for m in muster:
        m = m.strip()
        if not m or name not in m:
            continue
        lit, tpl = m.replace(name, wert), m.replace(name, '{{ %s }}' % name)
        rules.append((re.compile(r'(?<![0-9.])' + re.escape(lit)), tpl))
        esc_lit = _esc(lit)
        esc_tpl = _esc(m.split(name)[0]) + '{{ %s }}' % name + _esc(m.split(name)[1])
        rules.append((re.compile(r'(?<![0-9.\\])' + re.escape(esc_lit)), esc_tpl))

    def walk(o):
        if isinstance(o, dict):
            return OrderedDict((k, o[k] if k in ('id',) else walk(v)) for k, v in o.items())
        if isinstance(o, list):
            return [walk(v) for v in o]
        if isinstance(o, str):
            for rx, tpl in rules:
                o = rx.sub(lambda _m, t=tpl: t, o)
            return o
        return o
    return walk(obj), rules


def enaf_aufgabe_bewertung(state, topo=None, optionen=None):
    state, topo, optionen = _py(state), _py(topo), _py(optionen)
    E = _core()
    E.check_state(state or {})
    opt = dict(optionen or {})
    punkte = dict({'grund': 0.5, 'schnittstellen': 1, 'switching': 1, 'routing': 1, 'dienste': 1, 'endgeraete': 1,
                   'tests': 1}, **(opt.get('punkte') or {}))
    devices = (state or {}).get('devices', {}) or {}
    roles = _device_types(state, topo)
    parsed = dict((d, E.parse_ios(devices[d].get('config', ''))) for d, r in roles.items() if r != 'pc')
    b = _Builder(punkte)

    ios_names = [d for d in roles if roles[d] != 'pc']
    _grund(b, parsed, ios_names)
    for dev in ios_names:
        _interfaces(b, dev, parsed[dev], roles[dev])
        _routing_and_services(b, dev, parsed[dev])
        _outputs(b, dev, devices[dev])

    hosts = _vpcs_hosts(state)
    ip2name = dict((v['ip'], n) for n, v in hosts.items())
    for name, v in hosts.items():
        chk = {'id': 'pc_%s' % name, 'titel': name, 'typ': 'vpcs', 'geraete': name}
        if v['dhcp']:
            chk['netz'] = str(ipaddress.IPv4Interface(u'%s/%s' % (v['ip'], v['prefix'])).network)
            chk['warum'] = WARUM['vpcs_dhcp']
        else:
            chk['ip'] = '%s/%s' % (v['ip'], v['prefix'])
            chk['warum'] = WARUM['vpcs']
        if v['gateway']:
            chk['gateway'] = v['gateway']
        if v['dns']:
            chk['dns'] = v['dns']
        b.add('endgeraete', chk)
    for name in hosts:
        for target, res in sorted(((devices[name].get('pings') or {}).items())):
            ok = bool(res.get('ok'))
            dst = ip2name.get(target) or ('Gateway %s' % target if target == hosts[name]['gateway'] else target)
            chk = {'id': 'ping_%s_%s' % (name, dst), 'titel': '%s -> %s' % (name, dst), 'typ': 'ping', 'geraete': name,
                   'ziel': target, 'warum': WARUM['ping_ok' if ok else 'ping_nok'].format(src=name, dst=dst)}
            if not ok:
                # Nicht-Erreichbarkeit belohnt sonst auch ein unkonfiguriertes Netz -> nur Feedback, keine Punkte
                chk['erwartet_erreichbar'] = False
                chk['punkte'] = 0
                chk['hinweis'] = ('0 Punkte: in der Musterlösung nicht erreichbar. Nur Punkte vergeben, wenn die Sperre '
                                  'eine Vorgabe der Angabe ist (z. B. ACL).')
            b.add('tests', chk)

    gruppen = OrderedDict()
    for key, label in (('router', 'router'), ('switch', 'switch'), ('pc', 'pc')):
        members = [d for d in sorted(roles) if roles[d] == key]
        if members:
            gruppen[label] = members
    kategorien, nr = [], 0
    for key, titel in KATEGORIEN:
        if b.cats[key]:
            nr += 1
            kategorien.append(OrderedDict([('id', key), ('titel', '%d. %s' % (nr, titel)), ('checks', b.cats[key])]))

    rubric = OrderedDict()
    rubric['name'] = opt.get('name') or (state or {}).get('project') or 'Aufgabe'
    if opt.get('topologie'):
        rubric['topologie'] = opt['topologie']
    rubric['version'] = 1
    rubric['beschreibung'] = opt.get('beschreibung') or 'Automatisch aus der Musterlösung erzeugt'
    rubric['erstellt'] = 'automatisch aus der Musterlösung am %s - Punkte und Texte bitte prüfen' % (
        opt.get('datum') or datetime.date.today().isoformat())
    warnings = []
    param = opt.get('parameter') or {}
    if param.get('name') and str(param.get('wert', '')).strip() and param.get('muster'):
        kategorien, rules = _parametrize(kategorien, param)
        if not rules:
            warnings.append('Parameter-Muster enthalten "%s" nicht - nichts ersetzt' % param['name'])
        erkennen = []
        for m in param['muster']:
            if param['name'] in m:
                pre, post = m.split(param['name'], 1)
                erkennen.append({'regex': r'(?<![\d.])' + _esc(pre) + r'(\d+)' + _esc(post)})
        rubric['parameter'] = OrderedDict([(param['name'], OrderedDict([
            ('beschreibung', param.get('beschreibung') or 'Katalognummer'), ('typ', 'int'), ('bereich', [0, 255]),
            ('erkennen', erkennen)]))])
    if opt.get('passwoerter'):
        rubric['zugang'] = {'passwoerter': list(opt['passwoerter'])}
    rubric['gruppen'] = gruppen
    rubric['topologie_kontrolle'] = OrderedDict([('aktiv', True), ('punkte_pro_geraet', 0), ('punkte_pro_link', 0)])
    rubric['kategorien'] = kategorien
    rubric['_warnungen'] = warnings
    return rubric


# ---------------------------------------------------------------------------------------------
# YAML mit Kommentaren
# ---------------------------------------------------------------------------------------------
class _Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super(_Dumper, self).increase_indent(flow, False)


def _repr_odict(dumper, data):
    return dumper.represent_mapping('tag:yaml.org,2002:map', data.items())


def _repr_str(dumper, s):
    if '\n' in s:
        return dumper.represent_scalar('tag:yaml.org,2002:str', s, style='|')
    return dumper.represent_scalar('tag:yaml.org,2002:str', s)


def _repr_list(dumper, data):
    """Kurze Listen einfacher Werte in einer Zeile: geraete: [R1, R2], bereich: [0, 255]"""
    simple = all(isinstance(v, (int, float)) or (isinstance(v, str) and '\n' not in v) for v in data)
    flow = simple and len(data) > 0 and sum(len(str(v)) + 2 for v in data) < 115
    return dumper.represent_sequence('tag:yaml.org,2002:seq', data, flow_style=flow)


_Dumper.add_representer(OrderedDict, _repr_odict)
_Dumper.add_representer(str, _repr_str)
_Dumper.add_representer(list, _repr_list)


def _dump(obj):
    return yaml.dump(obj, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=150, default_flow_style=False)


def _plain(o):
    if isinstance(o, dict):
        return OrderedDict((k, _plain(v)) for k, v in o.items())
    if isinstance(o, list):
        return [_plain(v) for v in o]
    return o


def enaf_aufgabe_yaml(rubric, schema_pfad='../../schemas/enaf-bewertung.schema.json'):
    rubric, schema_pfad = _py(rubric), _py(schema_pfad)
    r = _plain(dict(rubric))
    r.pop('_warnungen', None)
    lines = ['# yaml-language-server: $schema=%s' % schema_pfad,
             '# ENAF Bewertungsschema - %s' % r.get('erstellt', ''),
             '# Format: evaluation/README.md. Typische Anpassungen: punkte, titel, warum/hinweis-Texte,',
             '# unwichtige Checks loeschen. Pruefen: python3 tools/enaf_aufgabe.py pruefen <diese Datei>', '']
    head = OrderedDict((k, v) for k, v in r.items() if k != 'kategorien')
    lines.append(_dump(head).rstrip())
    lines.append('')
    lines.append('kategorien:')
    for cat in r.get('kategorien', []):
        n_checks = len(cat['checks'])
        lines.append('  # ' + '-' * 86)
        lines.append('  # %s (%d Checks)' % (cat['titel'], n_checks))
        body = _dump([cat]).rstrip().split('\n')
        lines.extend('  ' + l for l in body)
    return '\n'.join(lines) + '\n'


def enaf_aufgabe_loesung(state):
    """Musterloesung als JSON zum Ablegen: Passwoerter/Hashes maskiert, ohne Projektdatei und Konsolen-Mitschnitt."""
    state = _py(state)
    E = _core()
    out = json.loads(json.dumps(state or {}))
    out.pop('project_file', None)
    for dev in (out.get('devices') or {}).values():
        if dev.get('config'):
            dev['config'] = E.mask_secrets(dev['config'])
        dev.pop('transcript', None)
    return json.dumps(out, indent=1, ensure_ascii=False, sort_keys=True)


def enaf_aufgabe_selbsttest(rubric, state, topo=None):
    """Die Musterloesung mit dem frisch erzeugten Schema bewerten - muss 100 % ergeben."""
    rubric, state, topo = _py(rubric), _py(state), _py(topo)
    E = _core()
    r = dict(rubric)
    r.pop('_warnungen', None)
    params = E.enaf_eval_detect_params(state, r, {})
    if params['errors']:
        return {'ok': False, 'punkte': 0, 'max': 0, 'fehler': params['errors']}
    res = E.enaf_evaluate(state, E.enaf_eval_render(r, params['values']), topo, 'musterloesung', params)
    bad = ['%s / %s: %s' % (i['titel'], i['geraet'], i['gefunden']) for c in res['kategorien']
           for i in c['items'] if not i['ok'] and i['max'] > 0]
    return {'ok': not bad, 'punkte': res['punkte'], 'max': res['max'], 'fehler': bad,
            'parameter': params['values'], 'checks': sum(c['anzahl'] for c in res['kategorien'] if c['id'] != 'topologie')}


def enaf_aufgabe_maskiert(text, passwoerter):
    """Passwoerter in einem Text (z. B. dem Schema fuer das Log) durch *** ersetzen."""
    text, passwoerter = _py(text), _py(passwoerter)
    for p in passwoerter or []:
        if p:
            text = text.replace(str(p), '***')
    return text


class FilterModule(object):
    def filters(self):
        return {'enaf_aufgabe_topologie': enaf_aufgabe_topologie, 'enaf_aufgabe_ping_jobs': enaf_aufgabe_ping_jobs,
                'enaf_aufgabe_bewertung': enaf_aufgabe_bewertung, 'enaf_aufgabe_yaml': enaf_aufgabe_yaml,
                'enaf_aufgabe_loesung': enaf_aufgabe_loesung, 'enaf_aufgabe_selbsttest': enaf_aufgabe_selbsttest,
                'enaf_aufgabe_maskiert': enaf_aufgabe_maskiert}
