#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ENAF - Aufgaben (Topologie + Bewertungsschema) anlegen, pruefen und testen.

Fuer Lehrende und Topologie-Autoren. Braucht nur Python 3 + PyYAML (jsonschema optional).

  python3 tools/enaf_aufgabe.py neu klasse2/vlan_grundlagen            Vorlage fuer ein Bewertungsschema anlegen
  python3 tools/enaf_aufgabe.py topologie Projekt.gns3project --ziel klasse2/vlan_grundlagen
                                                                         Topologie aus GNS3 uebernehmen (H2-Format)
  python3 tools/enaf_aufgabe.py aus-loesung loesung.json --ziel klasse2/vlan_grundlagen [--param x=5 --muster 10.1.x.]
                                                                         Bewertungsschema aus einer Musterloesung erzeugen
  python3 tools/enaf_aufgabe.py pruefen [datei.yml ...]                 alle (oder einzelne) Schemata pruefen
  python3 tools/enaf_aufgabe.py bewerten evaluation/klasse1/x.yml zustand.json [--param x=5] [--html bericht.html]

Am einfachsten geht es ohne Kommandozeile: Semaphore-Template "Neue Aufgabe aus Musterloesung" (docs/ENAF_Handbuch.md).
"""
import argparse
import copy
import glob
import importlib.util
import io
import json
import os
import re
import sys

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PLUGINS = os.path.join(ROOT, 'roles', 'enaf_eval', 'filter_plugins')
SCHEMA = os.path.join(ROOT, 'schemas', 'enaf-bewertung.schema.json')


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E = _load('enaf_eval', os.path.join(PLUGINS, 'enaf_eval.py'))
A = _load('enaf_aufgabe', os.path.join(PLUGINS, 'enaf_aufgabe.py'))


def read_yaml(path):
    with io.open(path, encoding='utf-8') as fh:
        return yaml.safe_load(fh)


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with io.open(path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def parse_params(items):
    out = {}
    for it in items or []:
        k, _s, v = it.partition('=')
        out[k.strip()] = int(v) if v.strip().isdigit() else v.strip()
    return out


# ---------------------------------------------------------------------------------------------
# Mini-Validator fuer JSON-Schema (Teilmenge, damit keine Zusatzpakete noetig sind)
# ---------------------------------------------------------------------------------------------
def _validate(data, schema, root, path, errors):
    if '$ref' in schema:
        ref = schema['$ref'].split('/')[1:]
        target = root
        for part in ref:
            target = target[part]
        return _validate(data, target, root, path, errors)
    t = schema.get('type')
    types = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'number': (int, float), 'integer': int}
    if t and not (isinstance(data, types[t]) and not (t in ('number', 'integer') and isinstance(data, bool))):
        errors.append('%s: erwartet %s, gefunden %r' % (path or '/', t, data))
        return
    if 'enum' in schema and data not in schema['enum']:
        errors.append('%s: %r ist nicht erlaubt (%s)' % (path, data, ', '.join(map(str, schema['enum']))))
    if 'const' in schema and data != schema['const']:
        errors.append('%s: muss %r sein' % (path, schema['const']))
    if isinstance(data, str):
        if len(data) < schema.get('minLength', 0):
            errors.append('%s: darf nicht leer sein' % path)
        if 'pattern' in schema and not re.search(schema['pattern'], data):
            errors.append('%s: %r passt nicht zum Muster %s' % (path, data, schema['pattern']))
    if isinstance(data, (int, float)) and not isinstance(data, bool):
        if 'minimum' in schema and data < schema['minimum']:
            errors.append('%s: %s < %s' % (path, data, schema['minimum']))
        if 'maximum' in schema and data > schema['maximum']:
            errors.append('%s: %s > %s' % (path, data, schema['maximum']))
    if isinstance(data, list):
        if len(data) < schema.get('minItems', 0):
            errors.append('%s: mindestens %d Eintraege' % (path, schema['minItems']))
        if 'maxItems' in schema and len(data) > schema['maxItems']:
            errors.append('%s: hoechstens %d Eintraege' % (path, schema['maxItems']))
        if 'items' in schema:
            for i, v in enumerate(data):
                _validate(v, schema['items'], root, '%s[%d]' % (path, i), errors)
    if isinstance(data, dict):
        for k in schema.get('required', []):
            if k not in data:
                errors.append('%s: Feld "%s" fehlt' % (path or '/', k))
        props = schema.get('properties', {})
        addl = schema.get('additionalProperties', True)
        for k, v in data.items():
            if k in props:
                _validate(v, props[k], root, '%s/%s' % (path, k), errors)
            elif addl is False:
                errors.append('%s: unbekanntes Feld "%s" (Tippfehler?)' % (path or '/', k))
            elif isinstance(addl, dict):
                _validate(v, addl, root, '%s/%s' % (path, k), errors)
    for key in ('oneOf', 'anyOf'):
        if key in schema:
            ok = sum(1 for s in schema[key] if not _sub(data, s, root))
            if (key == 'oneOf' and ok != 1) or (key == 'anyOf' and ok == 0):
                errors.append('%s: Wert passt zu keiner erlaubten Form' % path if key == 'anyOf' or ok == 0
                              else '%s: Wert ist mehrdeutig' % path)
    for s in schema.get('allOf', []):
        if 'if' in s:
            if not _sub(data, s['if'], root):
                _validate(data, s.get('then', {}), root, path, errors)
        else:
            _validate(data, s, root, path, errors)


def _sub(data, schema, root):
    errs = []
    _validate(data, schema, root, '', errs)
    return errs


def schema_errors(data):
    with io.open(SCHEMA, encoding='utf-8') as fh:
        schema = json.load(fh)
    try:
        import jsonschema  # optional, genauer
        v = jsonschema.Draft202012Validator(schema)
        return ['%s: %s' % ('/'.join(str(p) for p in e.absolute_path) or '/', e.message)
                for e in sorted(v.iter_errors(data), key=lambda e: list(e.absolute_path))]
    except ImportError:
        errs = []
        _validate(data, schema, schema, '', errs)
        return errs


# ---------------------------------------------------------------------------------------------
# pruefen
# ---------------------------------------------------------------------------------------------
def default_params(rubric):
    out = {}
    for name, spec in (rubric.get('parameter') or {}).items():
        spec = spec or {}
        out[name] = spec.get('standard', (spec.get('bereich') or [1])[0] or 1)
    return out


def check_file(path, quiet=False):
    errors, warnings = [], []
    rubric = read_yaml(path)
    if not isinstance(rubric, dict):
        return ['Datei ist kein YAML-Objekt'], []
    errors += ['Schema: ' + e for e in schema_errors(rubric)]
    if errors:
        return errors, warnings
    relname = os.path.relpath(path, os.path.join(ROOT, 'evaluation')).replace(os.sep, '/')[:-4]
    if rubric.get('topologie') and rubric['topologie'] != relname and not relname.startswith('..'):
        warnings.append('topologie: "%s" passt nicht zum Dateinamen "%s"' % (rubric['topologie'], relname))
    topo_path = os.path.join(ROOT, 'topologies', (rubric.get('topologie') or relname) + '.yml')
    topo = read_yaml(topo_path) if os.path.exists(topo_path) else None
    if topo is None:
        warnings.append('keine H2-Topologie %s -> Topologie-Kontrolle entfaellt' % rel(topo_path))
    try:
        rendered = E.enaf_eval_render(rubric, default_params(rubric))
        E.enaf_eval_commands(copy.deepcopy(rendered))
    except Exception as exc:
        return errors + ['Schema laesst sich nicht fuellen: %s' % exc], warnings
    names = set(n['name'] for n in (topo or {}).get('nodes', []))
    groups = rendered.get('gruppen', {}) or {}
    ids = set()
    for cat, chk in E._iter_checks(rendered):
        key = (cat.get('id'), chk.get('id'))
        if key in ids:
            errors.append('Check-ID doppelt: %s/%s' % key)
        ids.add(key)
        for field in ('muss', 'eines_von', 'darf_nicht', 'abschnitt'):
            for rx in E.as_list(chk.get(field)):
                try:
                    re.compile(rx)
                except re.error as exc:
                    errors.append('%s: Regex %r ungueltig (%s)' % (chk['id'], rx, exc))
        for dev in E._expand_devices(chk.get('geraete'), groups):
            if names and dev not in names:
                errors.append('%s: Geraet "%s" gibt es in der Topologie nicht' % (chk['id'], dev))
    res = E.enaf_evaluate({'devices': {}}, rendered, None, 'leer', {'values': default_params(rubric)})
    if res['max'] <= 0:
        errors.append('Maximalpunkte sind 0')
    loesung = path[:-4] + '.loesung.json'
    if os.path.exists(loesung) and not errors:
        with io.open(loesung, encoding='utf-8') as fh:
            state = json.load(fh)
        params = E.enaf_eval_detect_params(state, rubric, {})
        if params['errors']:
            errors.append('Musterloesung: ' + '; '.join(params['errors']))
        else:
            r2 = E.enaf_evaluate(state, E.enaf_eval_render(rubric, params['values']), topo, 'loesung', params)
            bad = [(c['titel'], i['titel'], i['geraet'], i['gefunden']) for c in r2['kategorien'] if not c.get('bonus')
                   for i in c['items'] if not i['ok'] and i['max'] > 0]
            if bad:
                errors.append('Musterloesung erreicht nur %s/%s Punkte:' % (r2['punkte'], r2['max']))
                errors += ['   %s | %s | %s: %s' % b for b in bad[:15]]
            elif not quiet:
                warnings.append('Musterloesung: %s/%s Punkte (100 %%) - Schema passt zur Loesung' % (r2['punkte'], r2['max']))
    if not quiet:
        cats = ', '.join('%s %s P' % (c['titel'], E.fmt_points(c['max'])) for c in res['kategorien'] if c['id'] != 'topologie')
        warnings.insert(0, '%d Checks, %s Punkte (%s)' % (sum(c['anzahl'] for c in res['kategorien']
                                                           if c['id'] != 'topologie'), E.fmt_points(res['max']), cats))
    return errors, warnings


def cmd_pruefen(args):
    files = args.dateien or sorted(glob.glob(os.path.join(ROOT, 'evaluation', '**', '*.yml'), recursive=True))
    total = 0
    for f in files:
        errors, warnings = check_file(f, quiet=args.kurz)
        status = 'FEHLER' if errors else 'OK'
        print('%-6s %s' % (status, rel(f)))
        for w in warnings:
            print('       - ' + w)
        for e in errors:
            print('       x ' + e)
        total += len(errors)
    print('\n%d Datei(en), %d Fehler' % (len(files), total))
    return 1 if total else 0


# ---------------------------------------------------------------------------------------------
# neu / topologie / aus-loesung / bewerten
# ---------------------------------------------------------------------------------------------
VORLAGE = """# yaml-language-server: $schema=../../schemas/enaf-bewertung.schema.json
# ENAF Bewertungsschema fuer {ziel}  (Format: evaluation/README.md)
# Am schnellsten: Topologie in GNS3 loesen und Semaphore-Template "Neue Aufgabe aus Musterloesung" starten -
# dann entsteht diese Datei automatisch. Diese Vorlage ist fuer Handarbeit.
name: {projekt}                  # Name des GNS3-Projekts am Schueler-PC
topologie: {ziel}
version: 1
beschreibung: Kurzbeschreibung fuer die Auswahlliste

# zugang:                        # nur wenn die Angabe Konsolen-/enable-Passwoerter vorgibt
#   passwoerter: [cisco, class]

gruppen:
  router: [{router}]
  switch: [{switch}]
  pc: [{pc}]

topologie_kontrolle: {{aktiv: true, punkte_pro_geraet: 0, punkte_pro_link: 0}}

kategorien:
  - id: grund
    titel: 1. Grundkonfiguration
    checks:
      - id: hostname
        titel: Hostname laut Plan
        typ: hostname
        geraete: ['@router', '@switch']
        punkte: 0.5
        warum: Der Hostname identifiziert das Geraet im Prompt, in Logs und bei CDP.

  - id: adressen
    titel: 2. Adressen
    checks:
      - id: beispiel_interface          # Beispiel - anpassen oder loeschen
        titel: R1 Gi0/0
        typ: interface
        geraete: R1
        interface: Gi0/0
        ip: 192.168.1.1/24
        punkte: 1
        warum: Laut Plan hat R1 Gi0/0 die erste Adresse im LAN; sie ist das Gateway der PCs.

  - id: tests
    titel: 3. Erreichbarkeit
    checks:
      - id: beispiel_ping
        titel: PC1 -> Gateway
        typ: ping
        geraete: PC1
        ziel: 192.168.1.1
        punkte: 1
        warum: Ohne funktionierende Verbindung zum Gateway erreicht der PC kein anderes Netz.
"""


def cmd_neu(args):
    ziel = args.ziel.strip('/')
    out = os.path.join(ROOT, 'evaluation', ziel + '.yml')
    if os.path.exists(out):
        sys.exit('Gibt es schon: %s' % rel(out))
    topo_path = os.path.join(ROOT, 'topologies', ziel + '.yml')
    topo = read_yaml(topo_path) if os.path.exists(topo_path) else {}
    nodes = topo.get('nodes', [])
    kinds = {'router': [n['name'] for n in nodes if n.get('type') in ('iosv', 'csr1000v', 'c7200')],
             'switch': [n['name'] for n in nodes if n.get('type') == 'iosvl2'],
             'pc': [n['name'] for n in nodes if n.get('type') == 'vpcs']}
    text = VORLAGE.format(ziel=ziel, projekt=topo.get('name', ziel.split('/')[-1]),
                          router=', '.join(kinds['router']) or 'R1', switch=', '.join(kinds['switch']) or 'SW1',
                          pc=', '.join(kinds['pc']) or 'PC1')
    write_text(out, text)
    print('Angelegt: %s%s' % (rel(out), '' if topo else '  (keine Topologie gefunden - Geraetenamen anpassen)'))


def cmd_topologie(args):
    conv = A._converter()
    proj, images = conv.load_project(args.projekt)
    ziel = args.ziel.strip('/')
    klasse = int(re.sub(r'\D', '', ziel.split('/')[0]) or 0) or None
    topo, warnings, _raw = conv.convert(proj, images, klasse, args.beschreibung, os.path.basename(args.projekt))
    text = conv.to_yaml(topo)
    out = os.path.join(ROOT, 'topologies', ziel + '.yml')
    write_text(out, text)
    print('Topologie: %s (%d Geraete, %d Verbindungen)' % (rel(out), len(topo['nodes']), len(topo['links'])))
    for w in warnings:
        print('WARNUNG: ' + w)


def cmd_aus_loesung(args):
    with io.open(args.loesung, encoding='utf-8-sig') as fh:
        state = json.load(fh)
    ziel = args.ziel.strip('/')
    topo_path = os.path.join(ROOT, 'topologies', ziel + '.yml')
    topo = read_yaml(topo_path) if os.path.exists(topo_path) else None
    if topo is None and state.get('project_file'):
        t = A.enaf_aufgabe_topologie(state['project_file'], ziel.split('/')[0], args.beschreibung, None)
        write_text(topo_path, t['yaml'])
        topo = t['topo']
        print('Topologie aus der Projektdatei: %s' % rel(topo_path))
    params = parse_params(args.param)
    opt = {'name': state.get('project') or ziel.split('/')[-1], 'topologie': ziel, 'beschreibung': args.beschreibung,
           'passwoerter': args.passwort or []}
    if params:
        name, wert = list(params.items())[0]
        opt['parameter'] = {'name': name, 'wert': wert, 'muster': [m for m in (args.muster or '').split(',') if m]}
    rubric = A.enaf_aufgabe_bewertung(state, topo, opt)
    out = os.path.join(ROOT, 'evaluation', ziel + '.yml')
    if os.path.exists(out) and not args.ueberschreiben:
        sys.exit('Gibt es schon: %s (--ueberschreiben verwenden)' % rel(out))
    write_text(out, A.enaf_aufgabe_yaml(rubric))
    masked = copy.deepcopy(state)
    masked.pop('project_file', None)
    for dev in masked.get('devices', {}).values():
        if dev.get('config'):
            dev['config'] = E.mask_secrets(dev['config'])
        dev.pop('transcript', None)
    write_text(out[:-4] + '.loesung.json', json.dumps(masked, indent=1, ensure_ascii=False))
    for w in rubric.get('_warnungen', []):
        print('WARNUNG: ' + w)
    print('Bewertungsschema: %s' % rel(out))
    print('Musterloesung:    %s (Passwoerter maskiert)' % rel(out[:-4] + '.loesung.json'))
    errors, warnings = check_file(out)
    for w in warnings:
        print('  - ' + w)
    for e in errors:
        print('  x ' + e)
    return 1 if errors else 0


def cmd_bewerten(args):
    rubric = read_yaml(args.bewertung)
    with io.open(args.zustand, encoding='utf-8-sig') as fh:
        state = json.load(fh)
    params = E.enaf_eval_detect_params(state, rubric, parse_params(args.param))
    if params['errors']:
        sys.exit('; '.join(params['errors']))
    topo_path = os.path.join(ROOT, 'topologies', (rubric.get('topologie') or '') + '.yml')
    topo = read_yaml(topo_path) if rubric.get('topologie') and os.path.exists(topo_path) else None
    res = E.enaf_evaluate(state, E.enaf_eval_render(rubric, params['values']), topo, args.pc, params)
    print('\n'.join(E.enaf_eval_text(res)))
    if args.html:
        write_text(args.html, E.enaf_eval_html(res, 'ENAF Auswertung - ' + rubric.get('name', '')))
        print('HTML: ' + args.html)


def main():
    ap = argparse.ArgumentParser(description='ENAF-Aufgaben anlegen und pruefen', formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('neu', help='Vorlage fuer ein Bewertungsschema anlegen')
    p.add_argument('ziel', help='z. B. klasse2/vlan_grundlagen')
    p.set_defaults(fn=cmd_neu)
    p = sub.add_parser('topologie', help='GNS3-Projekt (.gns3/.gns3project) -> topologies/<ziel>.yml')
    p.add_argument('projekt')
    p.add_argument('--ziel', required=True)
    p.add_argument('--beschreibung')
    p.set_defaults(fn=cmd_topologie)
    p = sub.add_parser('aus-loesung', help='Bewertungsschema aus einer Musterloesung (JSON) erzeugen')
    p.add_argument('loesung', help='Ist-Stand der geloesten Topologie (z. B. loesung.json aus dem Semaphore-Template)')
    p.add_argument('--ziel', required=True)
    p.add_argument('--beschreibung')
    p.add_argument('--param', action='append', help='Parameter in der Musterloesung, z. B. x=5')
    p.add_argument('--muster', help='Adressteile mit Parameter, z. B. 172.31.x.,10.11.x.')
    p.add_argument('--passwort', action='append', help='Uebungspasswort laut Angabe (mehrfach moeglich)')
    p.add_argument('--ueberschreiben', action='store_true')
    p.set_defaults(fn=cmd_aus_loesung)
    p = sub.add_parser('pruefen', help='Bewertungsschemata pruefen (Standard: alle)')
    p.add_argument('dateien', nargs='*')
    p.add_argument('--kurz', action='store_true')
    p.set_defaults(fn=cmd_pruefen)
    p = sub.add_parser('bewerten', help='Ist-Stand (JSON) mit einem Schema bewerten')
    p.add_argument('bewertung')
    p.add_argument('zustand')
    p.add_argument('--param', action='append')
    p.add_argument('--pc', default='pc')
    p.add_argument('--html')
    p.set_defaults(fn=cmd_bewerten)
    args = ap.parse_args()
    sys.exit(args.fn(args) or 0)


if __name__ == '__main__':
    main()
