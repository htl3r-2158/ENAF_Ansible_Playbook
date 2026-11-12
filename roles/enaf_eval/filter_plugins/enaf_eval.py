# -*- coding: utf-8 -*-
"""ENAF Ziel-H6/O4 - Auswertung der Schueler-Topologien (Filter-Plugin der Rolle enaf_eval).

Laeuft auf dem Ansible-Controller (Semaphore), nur Python-Standardbibliothek + Jinja2 (kommt mit Ansible).
Eingabe:  state  = vom Schueler-PC gesammelter Ist-Stand (Get-EnafDeviceState.ps1)
          rubric = Bewertungsschema evaluation/<klasse>/<topologie>.yml
          topo   = H2-Topologiedatei topologies/<klasse>/<topologie>.yml (fuer die Topologie-Kontrolle)
Ausgabe:  Ergebnis mit Punkten je Kategorie/Check, Note und Feedback (erwartet / gefunden / warum / Hinweis)

Filter:
  enaf_eval_detect_params(state, rubric, overrides)  -> {'values': {...}, 'info': [...], 'errors': [...]}
  enaf_eval_render(rubric, params)                   -> Schema mit eingesetzten Parametern (Sandbox-Jinja)
  enaf_eval_devices(rubric)                          -> Liste aller Geraete, die das Schema braucht
  enaf_eval_ping_jobs(rubric)                        -> {geraet: [ziel-ip, ...]}
  enaf_evaluate(state, rubric, topo, host, params)   -> Ergebnis (dict)
  enaf_eval_text(result, details)                    -> Zeilen fuer das Semaphore-Log
  enaf_eval_html(results, title, show_points)        -> HTML-Bericht (ein oder mehrere PCs)
  enaf_eval_overview(results)                        -> Zeilen der Klassenuebersicht
"""
from __future__ import absolute_import, division, print_function

import html
import ipaddress
import re
from collections import Counter

try:
    from jinja2.sandbox import SandboxedEnvironment
    from jinja2 import StrictUndefined
except ImportError:  # pragma: no cover - Jinja2 ist bei Ansible immer dabei
    SandboxedEnvironment = None

__metaclass__ = type

# ---------------------------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------------------------
_IFACE_FULL = ['GigabitEthernet', 'FastEthernet', 'Ethernet', 'Loopback', 'Vlan', 'Serial',
               'TenGigabitEthernet', 'Tunnel', 'Port-channel']

DEFAULT_GRADES = [
    {'ab': 89, 'note': 'Sehr gut (1)'},
    {'ab': 76, 'note': 'Gut (2)'},
    {'ab': 63, 'note': 'Befriedigend (3)'},
    {'ab': 50, 'note': 'Genügend (4)'},
    {'ab': 0, 'note': 'Nicht genügend (5)'},
]

_SECRET_PATTERNS = [
    (re.compile(r'^(\s*enable (?:secret|password)(?: level \d+)?(?: \d)?) .*$', re.M), r'\1 <maskiert>'),
    (re.compile(r'^(\s*(?:password|secret)(?: \d)?) .*$', re.M), r'\1 <maskiert>'),
    (re.compile(r'^(\s*username \S+(?: privilege \d+)? (?:secret|password)(?: \d)?) .*$', re.M), r'\1 <maskiert>'),
    (re.compile(r'^(\s*snmp-server community) \S+', re.M), r'\1 <maskiert>'),
    (re.compile(r'^(\s*key-string|\s*key \d+|\s*pre-shared-key)\s.*$', re.M), r'\1 <maskiert>'),
]


def mask_secrets(text):
    """Passwoerter/Hashes in Config-Zeilen unkenntlich machen (vor jeder Ausgabe)."""
    if not text:
        return text
    out = str(text)
    for rx, repl in _SECRET_PATTERNS:
        out = rx.sub(repl, out)
    return out


def norm_iface(name):
    """Gi0/1, gi 0/1, GigabitEthernet0/1 -> GigabitEthernet0/1"""
    if name is None:
        return ''
    n = str(name).strip().replace(' ', '')
    m = re.match(r'^([A-Za-z-]+)([\d/.:]+)$', n)
    if not m:
        return n
    pre, num = m.group(1).lower(), m.group(2)
    if pre == 'e':
        return 'Ethernet' + num
    if pre == 't':
        return 'Tunnel' + num
    for full in _IFACE_FULL:
        if full.lower().startswith(pre):
            return full + num
    return m.group(1) + num


def short_iface(name):
    full = norm_iface(name)
    for f, s in (('GigabitEthernet', 'Gi'), ('FastEthernet', 'Fa'), ('TenGigabitEthernet', 'Te'),
                 ('Ethernet', 'Eth'), ('Loopback', 'Lo'), ('Port-channel', 'Po'), ('Serial', 'Se')):
        if full.startswith(f):
            return s + full[len(f):]
    return full


def to_network(ip, mask):
    try:
        return ipaddress.IPv4Interface(u'%s/%s' % (ip, mask))
    except (ValueError, TypeError):
        return None


def parse_cidr(value):
    """'10.1.1.1/24' oder '10.1.1.1 255.255.255.0' -> IPv4Interface"""
    if value is None:
        return None
    v = str(value).strip()
    if ' ' in v:
        ip, mask = v.split(None, 1)
        return to_network(ip, mask.strip())
    try:
        return ipaddress.IPv4Interface(v)
    except ValueError:
        return None


def as_list(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def fmt_points(value):
    v = round(float(value), 2)
    return str(int(v)) if v == int(v) else ('%.2f' % v).rstrip('0').rstrip('.')


# ---------------------------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------------------------
def parse_ios(config):
    """Running-Config (IOS/IOSv/IOSvL2) in eine einfache Struktur zerlegen."""
    text = (config or '').replace('\r', '')
    lines = text.split('\n')
    res = {'hostname': None, 'global': [], 'sections': [], 'interfaces': {}, 'routes': [],
           'default_gateway': None, 'banners': {}, 'text': text}
    current = None
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        i += 1
        if not line.strip():
            continue
        m = re.match(r'^banner (\S+) (\^C|\S)(.*)$', line)
        if m:  # Banner ueber mehrere Zeilen bis zum Begrenzer
            kind, delim, rest = m.group(1), m.group(2), m.group(3)
            body = []
            if delim in rest:
                body.append(rest.split(delim)[0])
            else:
                body.append(rest)
                while i < len(lines):
                    nxt = lines[i]
                    i += 1
                    if delim in nxt:
                        body.append(nxt.split(delim)[0])
                        break
                    body.append(nxt)
            res['banners'][kind] = '\n'.join(b for b in body).strip()
            res['global'].append('banner %s' % kind)
            current = None
            continue
        if line.startswith(' '):
            if current is not None:
                current['children'].append(line.strip())
            continue
        if line.strip() == '!':
            current = None
            continue
        res['global'].append(line.strip())
        current = {'parent': line.strip(), 'children': []}
        res['sections'].append(current)

    for line in res['global']:
        m = re.match(r'^hostname (\S+)', line)
        if m:
            res['hostname'] = m.group(1)
        m = re.match(r'^ip default-gateway (\S+)', line)
        if m:
            res['default_gateway'] = m.group(1)
        m = re.match(r'^ip route (?:vrf \S+ )?(\d+\.\d+\.\d+\.\d+) (\d+\.\d+\.\d+\.\d+)\s+(.*)$', line)
        if m:
            route = {'prefix': m.group(1), 'mask': m.group(2), 'next_hop': None, 'interface': None,
                     'line': line}
            for tok in m.group(3).split():
                if re.match(r'^\d+\.\d+\.\d+\.\d+$', tok) and route['next_hop'] is None:
                    route['next_hop'] = tok
                elif re.match(r'^[A-Za-z]', tok) and route['interface'] is None and tok not in (
                        'name', 'permanent', 'tag', 'track', 'dhcp', 'global', 'multicast'):
                    route['interface'] = norm_iface(tok)
                elif tok in ('name', 'tag', 'track'):
                    break
            try:
                route['network'] = str(ipaddress.IPv4Network(u'%s/%s' % (route['prefix'], route['mask']),
                                                             strict=False))
            except ValueError:
                route['network'] = None
            res['routes'].append(route)

    for sec in res['sections']:
        m = re.match(r'^interface (\S+)', sec['parent'])
        if not m:
            continue
        name = norm_iface(m.group(1))
        itf = {'name': name, 'ip': None, 'mask': None, 'shutdown': False, 'description': None,
               'children': sec['children']}
        for c in sec['children']:
            mm = re.match(r'^ip address (\S+) (\S+)(\s+secondary)?$', c)
            if mm and not mm.group(3):
                itf['ip'], itf['mask'] = mm.group(1), mm.group(2)
            elif c == 'shutdown':
                itf['shutdown'] = True
            elif c.startswith('description '):
                itf['description'] = c[12:]
        res['interfaces'][name] = itf
    return res


def parse_ip_brief(text):
    """show ip interface brief -> {Interface: {'status':..., 'protocol':...}}"""
    out = {}
    for line in (text or '').replace('\r', '').split('\n'):
        m = re.match(r'^(\S+)\s+(\S+)\s+(YES|NO)\s+\S+\s+(administratively down|up|down)\s+(up|down)\s*$', line)
        if m:
            out[norm_iface(m.group(1))] = {'ip': m.group(2), 'status': m.group(4), 'protocol': m.group(5)}
    return out


def parse_vpcs(text):
    """VPCS 'show ip' -> {'ip':..., 'prefix':..., 'gateway':..., 'dns':...}"""
    res = {'ip': None, 'prefix': None, 'gateway': None, 'dns': None, 'name': None, 'dhcp': False}
    for line in (text or '').replace('\r', '').split('\n'):
        m = re.match(r'^\s*([A-Z/: ]+?)\s*:\s*(.*?)\s*$', line)
        if not m:
            continue
        key, val = m.group(1).strip(), m.group(2).strip()
        if key.startswith('DHCP SERVER') and val and val != '0.0.0.0':
            res['dhcp'] = True
        elif key == 'NAME':
            res['name'] = re.sub(r'\[\d+\]$', '', val)
        elif key == 'IP/MASK' and '/' in val:
            ip, pre = val.split('/', 1)
            if ip != '0.0.0.0':
                res['ip'], res['prefix'] = ip, int(pre)
        elif key == 'GATEWAY':
            res['gateway'] = val if val and val != '0.0.0.0' else None
        elif key == 'DNS':
            res['dns'] = val.split()[0] if val else None
    return res


# ---------------------------------------------------------------------------------------------
# Schema: Geraete-Gruppen, Parameter, Rendern
# ---------------------------------------------------------------------------------------------
def _expand_devices(spec, groups):
    out = []
    for item in as_list(spec):
        for part in str(item).split(','):
            part = part.strip()
            if not part:
                continue
            if part.startswith('@'):
                out.extend(_expand_devices(groups.get(part[1:], []), groups))
            else:
                out.append(part)
    seen, uniq = set(), []
    for d in out:
        if d not in seen:
            seen.add(d)
            uniq.append(d)
    return uniq


def _iter_checks(rubric):
    for cat in rubric.get('kategorien', []) or []:
        for chk in cat.get('checks', []) or []:
            yield cat, chk


def enaf_eval_devices(rubric):
    groups = rubric.get('gruppen', {}) or {}
    devs = []
    for _cat, chk in _iter_checks(rubric):
        for d in _expand_devices(chk.get('geraete'), groups):
            if d not in devs:
                devs.append(d)
    for p in (rubric.get('parameter', {}) or {}).values():
        for det in as_list((p or {}).get('erkennen')):
            for d in _expand_devices(det.get('geraete'), groups):
                if d not in devs:
                    devs.append(d)
    return devs


def check_state(state):
    """Ist-Stand vom PC auf Struktur pruefen, bevor bewertet wird.
    Kommen verschachtelte Werte als Text an (win_powershell mit zu kleinem 'depth' macht aus Tabellen
    'System.Collections.Hashtable'), wuerde sonst still falsch oder gar nicht bewertet."""
    if not isinstance(state, dict):
        raise ValueError('Ist-Stand vom PC fehlt oder ist kein Objekt (%s)' % type(state).__name__)
    bad = []
    for name, dev in (state.get('devices') or {}).items():
        if not isinstance(dev, dict):
            bad.append('devices.%s' % name)
            continue
        for key in ('pings', 'outputs'):
            if dev.get(key) is not None and not isinstance(dev[key], dict):
                bad.append('devices.%s.%s' % (name, key))
        pings = dev.get('pings')
        if isinstance(pings, dict):
            bad += ['devices.%s.pings.%s' % (name, t) for t, r in pings.items() if not isinstance(r, dict)]
    for key, sub in (('nodes', 'ports'), ('links', 'nodes')):
        for i, item in enumerate(state.get(key) or []):
            inner = item.get(sub) if isinstance(item, dict) else None
            if not isinstance(item, dict) or (inner is not None and not (
                    isinstance(inner, list) and all(isinstance(x, dict) for x in inner))):
                bad.append('%s[%d].%s' % (key, i, sub))
    if bad:
        raise ValueError('Ist-Stand vom PC unvollstaendig: %s%s kam als Text statt als Struktur an - '
                         'win_powershell braucht depth >= 6 (enaf_eval_result_depth)'
                         % (', '.join(bad[:4]), ' ...' if len(bad) > 4 else ''))
    return state


def _device_text(dev_state):
    if not dev_state:
        return ''
    if dev_state.get('kind') == 'vpcs':
        return dev_state.get('show_ip') or ''
    return dev_state.get('config') or ''


def enaf_eval_detect_params(state, rubric, overrides=None):
    """Parameter (z.B. x = Katalognummer) bestimmen: Override > automatische Erkennung > Default."""
    overrides = overrides or {}
    groups = rubric.get('gruppen', {}) or {}
    devices = check_state(state or {}).get('devices', {}) or {}
    values, info, errors = {}, [], []
    for name, spec in (rubric.get('parameter', {}) or {}).items():
        spec = spec or {}
        label = spec.get('beschreibung', name)
        ov = overrides.get(name)
        if ov not in (None, ''):
            values[name] = int(ov) if spec.get('typ', 'int') == 'int' else ov
            info.append('%s = %s (%s, vorgegeben)' % (name, values[name], label))
            continue
        votes = Counter()
        for det in as_list(spec.get('erkennen')):
            rx = re.compile(det['regex'], re.M)
            for dev in _expand_devices(det.get('geraete'), groups) or list(devices):
                for m in rx.finditer(_device_text(devices.get(dev))):
                    votes[m.group(1)] += 1
        if votes:
            ranked = votes.most_common()
            val = ranked[0][0]
            values[name] = int(val) if spec.get('typ', 'int') == 'int' else val
            total = sum(votes.values())
            note = '%s = %s (%s, automatisch erkannt: %d von %d Fundstellen)' % (
                name, values[name], label, ranked[0][1], total)
            if len(ranked) > 1:
                note += ' - ACHTUNG uneinheitlich: %s' % ', '.join('%s×%s' % (c, v) for v, c in ranked)
            info.append(note)
            rng = spec.get('bereich')
            if rng and isinstance(values[name], int) and not (rng[0] <= values[name] <= rng[1]):
                errors.append('%s = %s liegt nicht im erlaubten Bereich %s..%s' % (name, values[name], rng[0], rng[1]))
        elif 'standard' in spec:
            values[name] = spec['standard']
            info.append('%s = %s (%s, Standardwert - nicht erkannt)' % (name, values[name], label))
        else:
            # Hinweis auf die haeufigste Ursache: Geraete nicht gestartet bzw. nicht auslesbar
            # (Semaphore-Task #74: Projekt mit gestoppten Geraeten ausgewaehlt)
            down = sorted(n for n, d in devices.items() if isinstance(d, dict) and not d.get('ok'))
            hint = ''
            if down:
                hint = ' - %d von %d Geräten nicht auslesbar (z. B. nicht gestartet: %s%s)' % (
                    len(down), len(devices), ', '.join(down[:4]), ' …' if len(down) > 4 else '')
            errors.append('%s (%s) konnte nicht erkannt werden%s - bitte beim Start vorgeben' % (name, label, hint))
    return {'values': values, 'info': info, 'errors': errors}


def _render(obj, env, params):
    if isinstance(obj, dict):
        return dict((k, _render(v, env, params)) for k, v in obj.items())
    if isinstance(obj, list):
        return [_render(v, env, params) for v in obj]
    if isinstance(obj, str) and ('{{' in obj or '{%' in obj):
        return env.from_string(obj).render(**params)
    return obj


def enaf_eval_render(rubric, params):
    """Parameter in alle Texte des Schemas einsetzen (Jinja in einer Sandbox, nur Schema-Parameter)."""
    if SandboxedEnvironment is None:  # pragma: no cover
        raise RuntimeError('Jinja2 fehlt')
    env = SandboxedEnvironment(undefined=StrictUndefined)
    data = dict(rubric)
    head = dict((k, v) for k, v in data.items() if k != 'parameter')
    rendered = _render(head, env, dict(params or {}))
    rendered['parameter'] = rubric.get('parameter', {})
    return rendered


SAFE_COMMAND = re.compile(r'^show [A-Za-z0-9 ./:_|-]+$')


def enaf_eval_commands(rubric):
    """{geraet: [show-befehl, ...]} - nur lesende show-Befehle sind erlaubt."""
    groups = rubric.get('gruppen', {}) or {}
    jobs = {}
    for _cat, chk in _iter_checks(rubric):
        if chk.get('typ') != 'ausgabe':
            continue
        cmd = ' '.join(str(chk.get('befehl', '')).split())
        if not SAFE_COMMAND.match(cmd) or 'tech' in cmd:
            raise ValueError('Check %s: nur "show ..."-Befehle sind erlaubt (%r)' % (chk.get('id'), cmd))
        chk['befehl'] = cmd
        for dev in _expand_devices(chk.get('geraete'), groups):
            lst = jobs.setdefault(dev, [])
            if cmd not in lst:
                lst.append(cmd)
    return jobs


def enaf_eval_merge_pings(state, ping_state):
    """Ping-Ergebnisse aus dem zweiten Durchlauf in den Ist-Stand uebernehmen."""
    out = dict(state or {})
    devices = dict(out.get('devices', {}) or {})
    for name, dev in ((ping_state or {}).get('devices', {}) or {}).items():
        base = dict(devices.get(name) or {'kind': dev.get('kind'), 'ok': False, 'error': dev.get('error')})
        if dev.get('pings'):
            base['pings'] = dev['pings']
        elif dev.get('error') and base.get('ok'):
            base['pings'] = {}
            out.setdefault('warnings', [])
            out['warnings'] = list(out['warnings']) + ['Pings von %s nicht möglich: %s' % (name, dev['error'])]
        devices[name] = base
    out['devices'] = devices
    return out


def enaf_eval_gather(hosts, hostvars):
    """Ergebnisse aller PCs fuer die Klassenuebersicht (nicht erreichbare PCs als Fehler)."""
    out = []
    for h in hosts or []:
        hv = hostvars[h] if h in hostvars else {}
        res = hv.get('enaf_eval_result') if hasattr(hv, 'get') else None
        if res:
            out.append(res)
        else:
            err = (hv.get('enaf_eval_error') if hasattr(hv, 'get') else None) or 'nicht erreichbar oder Auslesen fehlgeschlagen'
            out.append({'host': h, 'fehler': str(err)})
    return out


def enaf_eval_ping_jobs(rubric):
    groups = rubric.get('gruppen', {}) or {}
    jobs = {}
    for _cat, chk in _iter_checks(rubric):
        if chk.get('typ') != 'ping':
            continue
        for dev in _expand_devices(chk.get('geraete'), groups):
            targets = jobs.setdefault(dev, [])
            for t in as_list(chk.get('ziel')):
                if t not in targets:
                    targets.append(str(t))
    return jobs


# ---------------------------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------------------------
class Outcome(object):
    def __init__(self, ok, expected='', found='', diag=''):
        self.ok, self.expected, self.found, self.diag = ok, expected, found, diag


def _ios(dev_state, cache):
    key = id(dev_state)
    if key not in cache:
        cache[key] = parse_ios(dev_state.get('config', ''))
    return cache[key]


def _check_hostname(chk, dev, st, cache):
    want = str(chk.get('erwartet') or dev)
    got = _ios(st, cache)['hostname']
    if got is None:
        return Outcome(False, want, 'kein Hostname (Standard "Router"/"Switch")')
    return Outcome(got.lower() == want.lower(), want, got)


def _check_config(chk, dev, st, cache):
    text = _ios(st, cache)['text']
    must = as_list(chk.get('muss'))
    anyof = as_list(chk.get('eines_von'))
    forbidden = as_list(chk.get('darf_nicht'))
    found, missing, bad = [], [], []
    for rx in must:
        m = re.search(rx, text, re.M)
        if m:
            found.append(m.group(0).strip())
        else:
            missing.append(rx)
    if anyof:
        hits = [re.search(rx, text, re.M) for rx in anyof]
        hits = [h for h in hits if h]
        if hits:
            found.append(hits[0].group(0).strip())
        else:
            missing.append(' oder '.join(anyof))
    for rx in forbidden:
        for m in re.finditer(rx, text, re.M):
            bad.append(m.group(0).strip())
    ok = not missing and not bad
    expected = chk.get('erwartet_text') or '; '.join(
        [('vorhanden: %s' % r) for r in must] + ([('eines von: %s' % ', '.join(anyof))] if anyof else []) +
        [('nicht vorhanden: %s' % r) for r in forbidden])
    if bad:
        found_txt = 'unzulässig: ' + '; '.join(mask_secrets(b) for b in bad)
    elif missing:
        found_txt = 'fehlt' + (' (vorhanden: %s)' % '; '.join(mask_secrets(f) for f in found) if found else '')
    else:
        found_txt = '; '.join(mask_secrets(f) for f in found)
    return Outcome(ok, expected, found_txt)


def _check_section(chk, dev, st, cache):
    parsed = _ios(st, cache)
    prx = re.compile(chk['abschnitt'])
    secs = [s for s in parsed['sections'] if prx.search(s['parent'])]
    expected = chk.get('erwartet_text') or '%s mit: %s' % (chk['abschnitt'], ', '.join(as_list(chk.get('muss'))))
    if not secs:
        return Outcome(False, expected, 'Abschnitt "%s" nicht vorhanden' % chk['abschnitt'])
    best_missing = None
    for sec in secs:
        body = '\n'.join(sec['children'])
        missing = [rx for rx in as_list(chk.get('muss')) if not re.search(rx, body, re.M)]
        if not missing:
            return Outcome(True, expected, '%s: %s' % (sec['parent'], mask_secrets('; '.join(sec['children'][:6]))))
        if best_missing is None or len(missing) < len(best_missing[1]):
            best_missing = (sec, missing)
    sec, missing = best_missing
    return Outcome(False, expected, '%s: es fehlt %s' % (sec['parent'], ', '.join(missing)))


def _check_interface(chk, dev, st, cache):
    parsed = _ios(st, cache)
    name = norm_iface(chk['interface'])
    want = parse_cidr(chk.get('ip')) if chk.get('ip') else None
    want_enabled = chk.get('aktiv', True)
    exp = '%s %s %s' % (short_iface(name), ('%s %s' % (want.ip, want.netmask)) if want else '',
                        'aktiv (no shutdown)' if want_enabled else '')
    exp = ' '.join(exp.split())
    itf = parsed['interfaces'].get(name)
    if itf is None:
        return Outcome(False, exp, 'Interface %s existiert nicht' % short_iface(name))
    got = to_network(itf['ip'], itf['mask']) if itf['ip'] else None
    found = '%s %s%s' % (short_iface(name), ('%s %s' % (itf['ip'], itf['mask'])) if itf['ip'] else 'keine IP-Adresse',
                         ', shutdown' if itf['shutdown'] else '')
    diag = []
    ok = True
    if want is not None:
        if got is None:
            ok = False
            diag.append('Interface hat keine IP-Adresse')
        elif got != want:
            ok = False
            if got.network == want.network:
                diag.append('richtiges Netz, aber falsche Hostadresse (erwartet .%s)' % str(want.ip).split('.')[-1])
            elif got.ip == want.ip:
                diag.append('Adresse richtig, Subnetzmaske falsch (/%d statt /%d)' % (got.network.prefixlen,
                                                                                       want.network.prefixlen))
            elif got.network.prefixlen != want.network.prefixlen:
                diag.append('falsches Netz und falsche Maske (/%d statt /%d)' % (got.network.prefixlen,
                                                                                 want.network.prefixlen))
            else:
                diag.append('Adresse liegt im falschen Netz (%s statt %s)' % (got.network, want.network))
    if want_enabled and itf['shutdown']:
        ok = False
        diag.append('Interface ist deaktiviert (shutdown) - "no shutdown" fehlt')
    oper = parse_ip_brief(st.get('ip_brief', '')).get(name)
    if ok and oper and oper['protocol'] != 'up':
        diag.append('Hinweis: Konfiguration stimmt, Leitungsprotokoll ist aber "%s" '
                    '(Gegenstelle deaktiviert oder Kabel fehlt?)' % oper['protocol'])
    return Outcome(ok, exp, found, '; '.join(diag))


def _check_route(chk, dev, st, cache):
    parsed = _ios(st, cache)
    net = ipaddress.IPv4Network(str(chk['ziel']), strict=False)
    nh = chk.get('next_hop')
    want_if = norm_iface(chk['interface']) if chk.get('interface') else None
    exp = 'ip route %s %s%s%s' % (net.network_address, net.netmask, (' ' + short_iface(want_if)) if want_if else '',
                                  (' ' + nh) if nh else '')
    cands = [r for r in parsed['routes'] if r['network'] and ipaddress.IPv4Network(r['network']) == net]
    if not cands:
        overlap = [r for r in parsed['routes'] if r['network'] and ipaddress.IPv4Network(r['network']).prefixlen > 0
                   and ipaddress.IPv4Network(r['network']).overlaps(net)]
        same_nh = [r for r in parsed['routes'] if nh and r['next_hop'] == nh and r['network']
                   and ipaddress.IPv4Network(r['network']).prefixlen > 0]
        if overlap or same_nh:
            return Outcome(False, exp, '; '.join(r['line'] for r in (overlap or same_nh)),
                           'Route mit falscher Maske/Netzadresse eingetragen (Netzadresse = erste Adresse '
                           'des Subnetzes, Maske passend zum Präfix)')
        return Outcome(False, exp, 'keine Route nach %s' % net)
    if want_if:
        for r in cands:
            if r['interface'] == want_if and (not nh or r['next_hop'] == nh):
                return Outcome(True, exp, r['line'])
        r = cands[0]
        return Outcome(False, exp, '; '.join(c['line'] for c in cands),
                       'Exit-Interface fehlt oder falsch (verlangt: %s)' % short_iface(want_if))
    for r in cands:
        if nh and r['next_hop'] == nh:
            return Outcome(True, exp, r['line'])
        if not nh and (r['next_hop'] or r['interface']):
            if chk.get('nur_next_hop') and not r['next_hop']:
                continue
            return Outcome(True, exp, r['line'])
    r = cands[0]
    if chk.get('nur_next_hop') and not r['next_hop']:
        return Outcome(False, exp, r['line'], 'Route nur mit Exit-Interface statt Next-Hop-IP-Adresse')
    return Outcome(False, exp, '; '.join(c['line'] for c in cands),
                   'Ziel stimmt, aber falscher Next-Hop (%s statt %s)' % (r['next_hop'] or r['interface'], nh))


def _check_route_absent(chk, dev, st, cache):
    parsed = _ios(st, cache)
    nets = [ipaddress.IPv4Network(str(n), strict=False) for n in as_list(chk.get('netze'))]
    bad = [r for r in parsed['routes'] if r['network'] and any(
        ipaddress.IPv4Network(r['network']).subnet_of(n) for n in nets)]
    exp = 'keine statische Route in: %s' % ', '.join(str(n) for n in nets)
    if bad:
        return Outcome(False, exp, '; '.join(r['line'] for r in bad))
    return Outcome(True, exp, 'keine solche Route')


def _check_default_gateway(chk, dev, st, cache):
    want = str(chk['ip'])
    got = _ios(st, cache)['default_gateway']
    exp = 'ip default-gateway %s' % want
    if got is None:
        return Outcome(False, exp, 'kein Default-Gateway konfiguriert')
    return Outcome(got == want, exp, 'ip default-gateway %s' % got,
                   '' if got == want else 'falsche Gateway-Adresse')


def _check_vpcs(chk, dev, st, cache):
    got = parse_vpcs(st.get('show_ip', ''))
    want = parse_cidr(chk.get('ip')) if chk.get('ip') else None
    parts_exp, diag = [], []
    ok = True
    if want is not None:
        parts_exp.append('IP %s' % want.with_prefixlen)
        g = ipaddress.IPv4Interface(u'%s/%s' % (got['ip'], got['prefix'])) if got['ip'] else None
        if g is None:
            ok = False
            diag.append('keine IP-Adresse konfiguriert')
        elif g != want:
            ok = False
            if g.network == want.network:
                diag.append('richtiges Netz, falsche Hostadresse')
            elif g.ip == want.ip:
                diag.append('Präfixlänge falsch (/%d statt /%d)' % (g.network.prefixlen, want.network.prefixlen))
            else:
                diag.append('Adresse liegt im Netz %s statt %s' % (g.network, want.network))
    if chk.get('netz'):
        net = ipaddress.IPv4Network(str(chk['netz']), strict=False)
        start = int(chk.get('ab', 1))
        parts_exp.append('IP aus %s (ab .%d)' % (net, start) if start > 1 else 'IP aus %s' % net)
        if not got['ip']:
            ok = False
            diag.append('keine IP-Adresse (DHCP nicht erfolgreich?)')
        else:
            g = ipaddress.IPv4Interface(u'%s/%s' % (got['ip'], got['prefix']))
            offset = int(g.ip) - int(net.network_address)
            if g.ip not in net:
                ok = False
                diag.append('Adresse aus falschem Netz - DHCP-Pool, VLAN-Zuordnung oder Relay prüfen')
            elif g.network.prefixlen != net.prefixlen:
                ok = False
                diag.append('falsche Präfixlänge (/%d statt /%d)' % (g.network.prefixlen, net.prefixlen))
            elif offset < start:
                ok = False
                diag.append('Adresse liegt im ausgeschlossenen Bereich (excluded-address fehlt?)')
    if chk.get('gateway'):
        parts_exp.append('GW %s' % chk['gateway'])
        if got['gateway'] != str(chk['gateway']):
            ok = False
            diag.append('Default-Gateway fehlt' if not got['gateway'] else 'falsches Default-Gateway')
    if chk.get('dns'):
        parts_exp.append('DNS %s' % chk['dns'])
        if got['dns'] != str(chk['dns']):
            ok = False
            diag.append('DNS-Server fehlt' if not got['dns'] else 'falscher DNS-Server')
    found = 'IP %s, GW %s, DNS %s' % (('%s/%s' % (got['ip'], got['prefix'])) if got['ip'] else '-',
                                      got['gateway'] or '-', got['dns'] or '-')
    return Outcome(ok, ', '.join(parts_exp), found, '; '.join(diag))


def _check_ping(chk, dev, st, cache):
    expect = chk.get('erwartet_erreichbar', True)
    results = st.get('pings', {}) or {}
    outs, ok = [], True
    for target in as_list(chk.get('ziel')):
        r = results.get(str(target))
        if r is None:
            ok = False
            outs.append('%s: nicht getestet' % target)
            continue
        if bool(r.get('ok')) != bool(expect):
            ok = False
        outs.append('%s: %s' % (target, 'erreichbar' if r.get('ok') else 'nicht erreichbar'))
    exp = '%s %s' % (', '.join(str(t) for t in as_list(chk.get('ziel'))),
                     'erreichbar' if expect else 'NICHT erreichbar')
    return Outcome(ok, exp, '; '.join(outs))


def _check_output(chk, dev, st, cache):
    cmd = chk['befehl']
    text = ((st.get('outputs') or {}).get(cmd) or '').replace(chr(13), '')
    if not text.strip():
        return Outcome(False, cmd, 'keine Ausgabe von "%s"' % cmd, 'Befehl wurde nicht ausgeführt oder ist unbekannt')
    sub = dict(chk)
    out = _check_config(dict(sub, erwartet_text=chk.get('erwartet_text') or ''), dev, {'config': text}, {})
    if not out.expected:
        out.expected = '%s zeigt: %s' % (cmd, ', '.join(as_list(chk.get('muss')) + as_list(chk.get('eines_von'))))
    return out


CHECKS = {
    'hostname': (_check_hostname, 'ios'),
    'config': (_check_config, 'ios'),
    'abschnitt': (_check_section, 'ios'),
    'interface': (_check_interface, 'ios'),
    'route': (_check_route, 'ios'),
    'keine_route': (_check_route_absent, 'ios'),
    'default_gateway': (_check_default_gateway, 'ios'),
    'vpcs': (_check_vpcs, 'vpcs'),
    'ping': (_check_ping, None),
    'ausgabe': (_check_output, None),
}


# ---------------------------------------------------------------------------------------------
# Topologie-Kontrolle (aus der H2-Topologiedatei abgeleitet)
# ---------------------------------------------------------------------------------------------
def _port_keys(port):
    keys = set()
    for k in ('name', 'short_name'):
        if port.get(k):
            keys.add(str(port[k]).lower().replace(' ', ''))
            keys.add(norm_iface(port[k]).lower())
    keys.add('@%s/%s' % (port.get('adapter_number'), port.get('port_number')))
    return keys


def _topology_category(state, topo, cfg):
    nodes = (state or {}).get('nodes', []) or []
    links = (state or {}).get('links', []) or []
    by_name = dict((n.get('name'), n) for n in nodes)
    by_id = dict((n.get('node_id'), n) for n in nodes)
    items = []
    p_node = float(cfg.get('punkte_pro_geraet', 0) or 0)
    p_link = float(cfg.get('punkte_pro_link', 0) or 0)
    warum_node = ('Die Topologie muss so aufgebaut sein wie in der Angabe, sonst können Konfiguration '
                  'und Erreichbarkeit nicht wie gefordert funktionieren.')
    for n in topo.get('nodes', []) or []:
        got = by_name.get(n['name'])
        if got is None:
            out = Outcome(False, 'vorhanden', 'fehlt im GNS3-Projekt')
        else:
            started = got.get('status') == 'started'
            out = Outcome(started or n.get('type') in ('ethernet_switch', 'ethernet_hub', 'cloud', 'nat'),
                          'vorhanden und gestartet', 'Status: %s' % got.get('status'))
        items.append(_item({'id': 'geraet', 'titel': 'Gerät vorhanden', 'warum': warum_node}, n['name'],
                           out, p_node))
    actual = []
    for lk in links:
        ends = []
        for e in lk.get('nodes', []) or []:
            node = by_id.get(e.get('node_id'))
            if not node:
                continue
            port = next((p for p in node.get('ports', []) or []
                         if p.get('adapter_number') == e.get('adapter_number')
                         and p.get('port_number') == e.get('port_number')), {})
            port = dict(port, adapter_number=e.get('adapter_number'), port_number=e.get('port_number'))
            ends.append((node.get('name'), _port_keys(port), port.get('short_name') or port.get('name')))
        if len(ends) == 2:
            actual.append(ends)

    def end_match(want, have):
        return want[0] == have[0] and (str(want[1]).lower().replace(' ', '') in have[1]
                                       or norm_iface(want[1]).lower() in have[1])

    for lk in topo.get('links', []) or []:
        a, b = lk['a'], lk['b']
        hit = any((end_match(a, x[0]) and end_match(b, x[1])) or (end_match(a, x[1]) and end_match(b, x[0]))
                  for x in actual)
        label = '%s %s <-> %s %s' % (a[0], a[1], b[0], b[1])
        if hit:
            out = Outcome(True, label, 'verbunden')
        else:
            near = [x for x in actual if a[0] in (x[0][0], x[1][0]) and b[0] in (x[0][0], x[1][0])]
            found = ('verbunden über %s' % ', '.join('%s %s <-> %s %s' % (x[0][0], x[0][2], x[1][0], x[1][2])
                                                     for x in near)) if near else 'keine Verbindung'
            out = Outcome(False, label, found, 'falscher Port' if near else 'Kabel fehlt')
        items.append(_item({'id': 'link', 'titel': 'Verkabelung laut Plan', 'einheit': 'Verbindungen',
                            'warum': 'Falsch gesteckte Kabel führen dazu, dass Interface-Konfiguration und '
                                     'Verkabelung nicht zusammenpassen.'}, a[0], out, p_link))
    return {'id': 'topologie', 'titel': cfg.get('titel', '0. Topologie (Geräte und Verkabelung)'), 'items': items}


# ---------------------------------------------------------------------------------------------
# Bewertung
# ---------------------------------------------------------------------------------------------
def _item(chk, device, out, points):
    return {
        'check': chk.get('id'), 'titel': chk.get('titel', chk.get('id')), 'geraet': device,
        'ok': bool(out.ok), 'punkte': float(points) if out.ok else 0.0, 'max': float(points),
        'erwartet': out.expected, 'gefunden': out.found, 'diagnose': out.diag,
        'warum': (chk.get('warum') or '').strip(), 'hinweis': (chk.get('hinweis') or '').strip(),
        'einheit': chk.get('einheit', 'Geräte'),
    }


def _add_typical_errors(chk, st, out):
    """typische_fehler: [{regex: ..., diagnose: ...}] - erklaert, WAS stattdessen konfiguriert wurde."""
    text = st.get('config') or st.get('show_ip') or ''
    extra = []
    for tf in as_list(chk.get('typische_fehler')):
        if re.search(tf['regex'], text, re.M):
            extra.append(tf['diagnose'])
    if extra:
        out.diag = '; '.join([d for d in [out.diag] if d] + extra)


def _device_problem(dev, st, kind):
    if st is None:
        return 'Gerät %s nicht im GNS3-Projekt gefunden oder nicht gestartet' % dev
    if not st.get('ok'):
        return 'Gerät %s nicht auswertbar: %s' % (dev, st.get('error') or 'unbekannter Fehler')
    if kind and st.get('kind') != kind:
        return 'Gerät %s ist kein %s-Gerät' % (dev, 'Cisco-IOS' if kind == 'ios' else 'VPCS')
    return None


def _apply_preconditions(categories):
    """voraussetzung: <check-id> - Punkte nur, wenn jener Check erfuellt ist: auf DEMSELBEN Geraet, wenn der
    Check dieses Geraet prueft, sonst auf allen Geraeten.
    Verhindert Gratispunkte in einem unkonfigurierten Netz: "Abwesenheits"-Checks (z. B. keine Route) und
    Werkseinstellungen (IOSv 15.9 hat "no ip domain lookup" schon ab Werk - gefunden im E2E-Test am UCS-Client)."""
    per_dev, overall = {}, {}
    for cat in categories:
        for it in cat['items']:
            key = (it['check'], it['geraet'])
            per_dev[key] = per_dev.get(key, True) and it['ok']
            prev = overall.get(it['check'])
            overall[it['check']] = ((prev is None or prev[0]) and it['ok'], it['titel'])
    for cat in categories:
        for it in cat['items']:
            pre = it.get('voraussetzung')
            if not pre or not it['ok']:
                continue
            ok, titel = overall.get(pre, (False, pre))
            key = (pre, it['geraet'])
            if key in per_dev:
                ok = per_dev[key]
            if not ok:
                it['ok'] = False
                it['punkte'] = 0.0
                it['diagnose'] = '; '.join([d for d in [it['diagnose']] if d] + [
                    'zählt erst, wenn "%s"%s erfüllt ist' % (titel, ' auf diesem Gerät' if key in per_dev else '')])


def _grade(percent, scale):
    for step in sorted(scale or DEFAULT_GRADES, key=lambda s: -float(s['ab'])):
        if percent >= float(step['ab']):
            return step['note']
    return ''


def enaf_evaluate(state, rubric, topo=None, host='', params=None):
    state = check_state(state or {})
    groups = rubric.get('gruppen', {}) or {}
    devices = state.get('devices', {}) or {}
    cache = {}
    categories = []
    warnings = list(state.get('warnings', []) or [])

    tcfg = rubric.get('topologie_kontrolle', {}) or {}
    if topo and tcfg.get('aktiv', True):
        categories.append(_topology_category(state, topo, tcfg))

    for cat in rubric.get('kategorien', []) or []:
        items = []
        for chk in cat.get('checks', []) or []:
            typ = chk.get('typ')
            if typ not in CHECKS:
                warnings.append('Unbekannter Check-Typ "%s" in %s' % (typ, chk.get('id')))
                continue
            fn, kind = CHECKS[typ]
            points = float(chk.get('punkte', 1))
            for dev in _expand_devices(chk.get('geraete'), groups):
                st = devices.get(dev)
                problem = _device_problem(dev, st, kind)
                if problem:
                    out = Outcome(False, '', problem, 'Gerät konnte nicht ausgelesen werden')
                else:
                    try:
                        out = fn(chk, dev, st, cache)
                        if not out.ok:
                            _add_typical_errors(chk, st, out)
                    except Exception as exc:  # Fehler im Schema sichtbar machen statt abzubrechen
                        out = Outcome(False, '', 'Auswertungsfehler: %s' % exc, '')
                        warnings.append('Check %s/%s auf %s: %s' % (cat.get('id'), chk.get('id'), dev, exc))
                item = _item(chk, dev, out, points)
                if chk.get('voraussetzung'):
                    item['voraussetzung'] = chk['voraussetzung']
                items.append(item)
        categories.append({'id': cat.get('id'), 'titel': cat.get('titel', cat.get('id')), 'items': items,
                           'bonus': bool(cat.get('bonus'))})

    _apply_preconditions(categories)
    total = maxp = 0.0
    for cat in categories:
        cat['punkte'] = round(sum(i['punkte'] for i in cat['items']), 2)
        cat['max'] = round(sum(i['max'] for i in cat['items']), 2)
        cat['ok'] = sum(1 for i in cat['items'] if i['ok'])
        cat['anzahl'] = len(cat['items'])
        total += cat['punkte']
        if not cat.get('bonus'):
            maxp += cat['max']
    percent = min(100.0, round(100.0 * total / maxp, 1)) if maxp else 0.0
    return {
        'host': host, 'projekt': state.get('project', ''), 'schema': rubric.get('name', ''),
        'parameter': (params or {}).get('values', {}), 'parameter_info': (params or {}).get('info', []),
        'punkte': round(total, 2), 'max': round(maxp, 2), 'prozent': percent,
        'note': _grade(percent, rubric.get('notenschluessel')), 'kategorien': categories,
        'warnungen': warnings, 'zeit': state.get('time', ''),
    }


# ---------------------------------------------------------------------------------------------
# Ausgabe
# ---------------------------------------------------------------------------------------------
def _group_items(items):
    """Gleiche Checks zusammenfassen (Hostname auf 8 Geraeten = 1 Zeile)."""
    order, groups = [], {}
    for it in items:
        key = (it['check'], it['titel'])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(it)
    return [(k, groups[k]) for k in order]


def enaf_eval_text(result, details=True, show_points=True):
    L = []
    head = 'PC %s | Projekt %s' % (result['host'], result['projekt'] or '-')
    if result.get('parameter'):
        head += ' | ' + ', '.join('%s=%s' % kv for kv in sorted(result['parameter'].items()))
    L.append('=' * 78)
    L.append(head)
    if show_points:
        L.append('ERGEBNIS: %s / %s Punkte (%s %%) -> %s' % (fmt_points(result['punkte']), fmt_points(result['max']),
                                                              result['prozent'], result['note']))
    for info in result.get('parameter_info', []):
        L.append('  Parameter: %s' % info)
    for w in result.get('warnungen', []):
        L.append('  WARNUNG: %s' % w)
    L.append('-' * 78)
    for cat in result['kategorien']:
        if cat['max'] > 0 and show_points:
            L.append('%s  [%s/%s P%s]' % (cat['titel'], fmt_points(cat['punkte']), fmt_points(cat['max']),
                                           ', Bonus' if cat.get('bonus') else ''))
        else:
            L.append('%s  [%d/%d OK]' % (cat['titel'], cat['ok'], cat['anzahl']))
        for (_cid, title), its in _group_items(cat['items']):
            bad = [i for i in its if not i['ok']]
            mark = 'OK  ' if not bad else ('TEIL' if len(bad) < len(its) else 'FEHL')
            line = '  [%s] %s' % (mark, title)
            if len(its) > 1:
                line += ' (%d/%d %s)' % (len(its) - len(bad), len(its), its[0].get('einheit', 'Geräte'))
            L.append(line)
            if details:
                for i in bad:
                    L.append('      x %s: erwartet %s' % (i['geraet'], i['erwartet'] or '-'))
                    L.append('        gefunden: %s' % (i['gefunden'] or '-'))
                    if i['diagnose']:
                        L.append('        Diagnose: %s' % i['diagnose'])
                if bad and bad[0]['warum']:
                    L.append('        Warum: %s' % ' '.join(bad[0]['warum'].split()))
                if bad and bad[0]['hinweis']:
                    L.append('        Tipp: %s' % ' '.join(bad[0]['hinweis'].split()))
    return L


def enaf_eval_overview(results, show_points=True):
    L = ['%-16s %-28s %10s %7s  %s' % (('PC', 'Projekt', 'Punkte', '%', 'Note') if show_points else
                                       ('PC', 'Projekt', 'Checks', '', 'Stand'))]
    for r in sorted(results or [], key=lambda x: x.get('host', '')):
        if r.get('fehler'):
            L.append('%-16s %-28s %10s %7s  %s' % (r.get('host', ''), '-', '-', '-', 'FEHLER: ' + r['fehler']))
            continue
        if show_points:
            L.append('%-16s %-28s %10s %7s  %s' % (
                r['host'], (r['projekt'] or '-')[:28], '%s/%s' % (fmt_points(r['punkte']), fmt_points(r['max'])),
                r['prozent'], r['note']))
        else:
            n_ok = sum(c['ok'] for c in r['kategorien'])
            n_all = sum(c['anzahl'] for c in r['kategorien'])
            L.append('%-16s %-28s %10s %7s  %s' % (r['host'], (r['projekt'] or '-')[:28], '%d/%d' % (n_ok, n_all),
                                                    '', 'Checks erfüllt'))
    return L


_CSS = """
:root{--bg:#fff;--fg:#1d2330;--muted:#5b6475;--line:#e3e6ec;--ok:#1e7b34;--okbg:#e7f5ea;--bad:#b3261e;
--badbg:#fdecea;--part:#8a5a00;--partbg:#fff4e0;--card:#f7f8fa}
@media (prefers-color-scheme:dark){:root{--bg:#14161b;--fg:#e8eaf0;--muted:#a0a7b4;--line:#2b2f38;
--ok:#6fd38a;--okbg:#17301f;--bad:#ff8a80;--badbg:#3a1a19;--part:#ffc766;--partbg:#3a2e14;--card:#1b1e25}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,Segoe UI,Arial,sans-serif;margin:0;padding:24px}
main{max-width:980px;margin:auto}h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:32px 0 8px}
.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin:12px 0}
.score{font-size:28px;font-weight:700}.bar{height:10px;background:var(--line);border-radius:5px;overflow:hidden;margin:6px 0}
.bar>span{display:block;height:100%;background:var(--ok)}table{border-collapse:collapse;width:100%}
td,th{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
.ok{color:var(--ok)}.bad{color:var(--bad)}.part{color:var(--part)}
.fb{background:var(--badbg);border-radius:8px;padding:8px 12px;margin:6px 0}
.fb b{display:inline-block;min-width:90px}code{font-family:Consolas,monospace;font-size:13px}
details summary{cursor:pointer}
"""


def _esc(v):
    return html.escape(str(v if v is not None else ''))


def enaf_eval_html(results, title='ENAF Auswertung', show_points=True):
    results = results if isinstance(results, list) else [results]
    out = ['<!doctype html><html lang="de"><head><meta charset="utf-8">'
           '<meta name="viewport" content="width=device-width,initial-scale=1">'
           '<title>%s</title><style>%s</style></head><body><main>' % (_esc(title), _CSS)]
    out.append('<h1>%s</h1>' % _esc(title))
    if len(results) > 1:
        out.append('<div class="card"><table><tr><th>PC</th><th>Projekt</th>%s</tr>' % (
            '<th>Punkte</th><th>%</th><th>Note</th>' if show_points else '<th>erfüllt</th>'))
        for r in sorted(results, key=lambda x: x.get('host', '')):
            if r.get('fehler'):
                out.append('<tr><td>%s</td><td colspan="4" class="bad">%s</td></tr>' % (_esc(r.get('host')),
                                                                                        _esc(r['fehler'])))
                continue
            if show_points:
                out.append('<tr><td><a href="#%s">%s</a></td><td>%s</td><td>%s / %s</td><td>%s</td><td>%s</td></tr>' % (
                    _esc(r['host']), _esc(r['host']), _esc(r['projekt']), fmt_points(r['punkte']),
                    fmt_points(r['max']), r['prozent'], _esc(r['note'])))
            else:
                n_ok = sum(c['ok'] for c in r['kategorien'])
                n_all = sum(c['anzahl'] for c in r['kategorien'])
                out.append('<tr><td><a href="#%s">%s</a></td><td>%s</td><td>%d / %d</td></tr>' % (
                    _esc(r['host']), _esc(r['host']), _esc(r['projekt']), n_ok, n_all))
        out.append('</table></div>')
    for r in results:
        if r.get('fehler'):
            continue
        out.append('<h2 id="%s">PC %s – %s</h2>' % (_esc(r['host']), _esc(r['host']), _esc(r['projekt'])))
        out.append('<div class="card">')
        if show_points:
            out.append('<div class="score">%s / %s Punkte · %s %% · %s</div>' % (
                fmt_points(r['punkte']), fmt_points(r['max']), r['prozent'], _esc(r['note'])))
            out.append('<div class="bar"><span style="width:%s%%"></span></div>' % min(100, r['prozent']))
        for info in r.get('parameter_info', []):
            out.append('<div class="muted">Parameter: %s</div>' % _esc(info))
        out.append('<div class="muted">Ausgewertet: %s</div></div>' % _esc(r.get('zeit')))
        for cat in r['kategorien']:
            head = ('%s / %s P' % (fmt_points(cat['punkte']), fmt_points(cat['max']))) if (
                cat['max'] > 0 and show_points) else ('%d / %d erfüllt' % (cat['ok'], cat['anzahl']))
            out.append('<h3>%s <span class="muted">(%s)</span></h3><table>' % (_esc(cat['titel']), head))
            for (_cid, title), its in _group_items(cat['items']):
                bad = [i for i in its if not i['ok']]
                cls, sym = ('ok', '✔') if not bad else (('part', '◐') if len(bad) < len(its) else ('bad', '✘'))
                pts = sum(i['punkte'] for i in its)
                mx = sum(i['max'] for i in its)
                out.append('<tr><td class="%s">%s</td><td><b>%s</b>%s' % (
                    cls, sym, _esc(title), (' <span class="muted">(%d/%d %s)</span>' % (
                        len(its) - len(bad), len(its), its[0].get('einheit', 'Geräte'))) if len(its) > 1 else ''))
                for i in bad:
                    out.append('<div class="fb"><div><b>Gerät</b>%s</div><div><b>Erwartet</b><code>%s</code></div>'
                               '<div><b>Gefunden</b><code>%s</code></div>%s</div>' % (
                                   _esc(i['geraet']), _esc(i['erwartet']), _esc(i['gefunden']),
                                   ('<div><b>Diagnose</b>%s</div>' % _esc(i['diagnose'])) if i['diagnose'] else ''))
                if bad and bad[0]['warum']:
                    out.append('<div><b>Warum ist das ein Fehler?</b> %s</div>' % _esc(bad[0]['warum']))
                if bad and bad[0]['hinweis']:
                    out.append('<div class="muted">Tipp: %s</div>' % _esc(bad[0]['hinweis']))
                out.append('</td><td>%s</td></tr>' % (('%s/%s' % (fmt_points(pts), fmt_points(mx)))
                                                      if (mx > 0 and show_points) else ''))
            out.append('</table>')
        if r.get('warnungen'):
            out.append('<details><summary>Warnungen</summary><ul>%s</ul></details>' % ''.join(
                '<li>%s</li>' % _esc(w) for w in r['warnungen']))
    out.append('<p class="muted">Erstellt von ENAF (Ziel H6/O4). Passwörter werden nicht angezeigt.</p>')
    out.append('</main></body></html>')
    return '\n'.join(out)


class FilterModule(object):
    def filters(self):
        return {
            'enaf_eval_detect_params': enaf_eval_detect_params,
            'enaf_eval_render': enaf_eval_render,
            'enaf_eval_devices': enaf_eval_devices,
            'enaf_eval_ping_jobs': enaf_eval_ping_jobs,
            'enaf_eval_commands': enaf_eval_commands,
            'enaf_eval_merge_pings': enaf_eval_merge_pings,
            'enaf_eval_gather': enaf_eval_gather,
            'enaf_evaluate': enaf_evaluate,
            'enaf_eval_text': enaf_eval_text,
            'enaf_eval_html': enaf_eval_html,
            'enaf_eval_overview': enaf_eval_overview,
            'enaf_mask_secrets': mask_secrets,
        }
