# -*- coding: utf-8 -*-
"""ENAF Ziel-H5/H7 - Semaphore-Projekt als Code: Soll (semaphore/enaf_projekt.yml) mit Ist (API) vergleichen.

enaf_sem_plan(config, current, enums, options) -> {'actions': [...], 'summary': [...], 'errors': [...]}
  current = {'views': [...], 'templates': [...], 'inventories': [...], 'environments': [...], 'repositories': [...]}
  enums   = {'topologien': [{'name':..., 'value':...}], 'auswertungen': [...]}
  options = {'project_id': 1, 'assign_existing': False, 'name_prefix': '', 'repository': ''}
Jede Aktion: {'method': 'POST'|'PUT', 'path': '/project/1/templates[/id]', 'body': {...}, 'text': 'Beschreibung'}
Views werden vorab separat angelegt (enaf_sem_view_actions), damit Templates deren IDs kennen.
"""
from __future__ import absolute_import, division, print_function

import json

__metaclass__ = type

MANAGED = ('name', 'playbook', 'description', 'view_id', 'inventory_id', 'repository_id', 'environment_id',
           'arguments', 'survey_vars', 'app')


def _by_name(items, key='name'):
    return dict((i.get(key), i) for i in (items or []))


def _norm_survey(svars):
    out = []
    for s in svars or []:
        out.append({
            'name': s.get('name'), 'title': s.get('title') or '', 'description': s.get('description') or '',
            'type': s.get('type') or '', 'required': bool(s.get('required')),
            'values': [{'name': v.get('name'), 'value': v.get('value')} for v in (s.get('values') or [])],
            'default_value': s.get('default_value') or '',
        })
    return out


SURVEY_KEYS = ('name', 'titel', 'beschreibung', 'typ', 'werte', 'pflicht', 'standard')


def _survey(spec, enums, errors, tpl_name):
    out = []
    for s in spec or []:
        unknown = [str(k) for k in s if k not in SURVEY_KEYS]
        if unknown:   # typisch: Komma in einem ungequoteten Titel {titel: a, b} -> "b" wird zum Schluessel
            errors.append('%s: Eingabefeld %s hat unbekannte Angaben %s - Text mit Komma in "..." setzen'
                          % (tpl_name, s.get('name'), unknown))
        typ = s.get('typ', '')
        values = s.get('werte') or []
        if isinstance(values, str) and values.startswith('@'):
            key = values[1:]
            if key not in enums:
                errors.append('%s: unbekannte Auswahlliste %s' % (tpl_name, values))
            values = enums.get(key, [])
        if typ == 'enum' and not values:
            errors.append('%s: Auswahl %s ist leer' % (tpl_name, s.get('name')))
        out.append({'name': s['name'], 'title': s.get('titel', s['name']), 'description': s.get('beschreibung', ''),
                    'type': typ, 'required': bool(s.get('pflicht', False)),
                    'values': [{'name': str(v['name']), 'value': str(v['value'])} for v in values],
                    'default_value': str(s.get('standard', ''))})
    return out


def enaf_sem_view_actions(config, current, options):
    pid = options['project_id']
    have = _by_name(current.get('views'), 'title')
    actions = []
    wanted = [options['single_view']] if options.get('single_view') else (config.get('ansichten', []) or [])
    for pos, title in enumerate(wanted):
        title = (options.get('view_prefix', '') or '') + title if not options.get('single_view') else title
        if title not in have:
            actions.append({'method': 'POST', 'path': '/project/%s/views' % pid, 'status': [201, 204],
                            'body': {'project_id': pid, 'title': title, 'position': pos + 1},
                            'text': 'Reiter anlegen: %s' % title})
        elif have[title].get('position') != pos + 1:
            body = dict(have[title], position=pos + 1)
            actions.append({'method': 'PUT', 'path': '/project/%s/views/%s' % (pid, have[title]['id']),
                            'status': [204], 'body': body, 'text': 'Reiter-Position: %s -> %d' % (title, pos + 1)})
    return actions


def enaf_sem_env_actions(config, current, options):
    """Fehlende Variable Groups (variablen_gruppen) anlegen. Bestehende werden NIE veraendert - Werte und
    Secrets (Passwoerter) pflegt der Admin in der Oberflaeche; ins Repository kommen keine Secrets."""
    pid = options['project_id']
    have = _by_name(current.get('environments'))
    actions = []
    for g in config.get('variablen_gruppen', []) or []:
        if g['name'] in have:
            continue
        body = {'project_id': pid, 'name': g['name'],
                'json': json.dumps(g.get('variablen') or {}, ensure_ascii=False),
                'env': json.dumps(g.get('umgebung') or {}, ensure_ascii=False)}
        actions.append({'method': 'POST', 'path': '/project/%s/environment' % pid, 'status': [201, 204],
                        'body': body, 'text': 'Variable Group anlegen: %s' % g['name']})
    return actions


def enaf_sem_plan(config, current, enums, options):
    pid = options['project_id']
    errors, actions, summary = [], [], []
    views = _by_name(current.get('views'), 'title')
    inv = _by_name(current.get('inventories'))
    env = _by_name(current.get('environments'))
    repo = _by_name(current.get('repositories'))
    tpls = _by_name(current.get('templates'))
    std = config.get('standard', {}) or {}
    prefix = options.get('name_prefix', '') or ''
    vprefix = options.get('view_prefix', '') or ''

    declared_envs = [g['name'] for g in (config.get('variablen_gruppen') or [])]

    def ref(kind, table, name, tpl):
        if name not in table and kind == 'Variable Group' and name in declared_envs and options.get('views_pending'):
            return None     # Vorschau: wird beim Anwenden vorher angelegt
        if name not in table:
            errors.append('%s: %s "%s" gibt es in Semaphore nicht' % (tpl, kind, name))
            return None
        return table[name]['id']

    if options.get('nur_auswahllisten'):
        return _plan_lists(config, tpls, enums, pid, prefix)

    for t in config.get('templates', []) or []:
        name = prefix + t['name']
        view_title = vprefix + t['ansicht'] if t.get('ansicht') else None
        if options.get('single_view'):
            view_title = options['single_view']
        # environment: Name oder Liste von Namen (z. B. [windows, ENAF Secrets]); die erste ist die Haupt-Gruppe
        envs = t.get('environment', std.get('environment'))
        envs = envs if isinstance(envs, list) else [envs]
        env_ids = [ref('Variable Group', env, e, name) for e in envs]
        desired = {
            'name': name,
            'playbook': t['playbook'],
            'description': ' '.join((t.get('beschreibung') or '').split()),
            'view_id': views[view_title]['id'] if view_title in views else None,
            'inventory_id': ref('Inventory', inv, t.get('inventory', std.get('inventory')), name),
            'repository_id': ref('Repository', repo, options.get('repository') or t.get('repository', std.get('repository')), name),
            'environment_id': env_ids[0],
            'arguments': json.dumps(t.get('argumente', []) or []),
            'survey_vars': _survey(t.get('survey'), enums, errors, name),
            'app': 'ansible',
        }
        if len(envs) > 1:
            desired['environment_ids'] = env_ids
        if view_title and view_title not in views and not options.get('views_pending'):
            errors.append('%s: Reiter "%s" fehlt' % (name, view_title))
        cur = tpls.get(name)
        if cur is None:
            body = dict(desired, project_id=pid, type='')
            actions.append({'method': 'POST', 'path': '/project/%s/templates' % pid, 'status': [201],
                            'body': body, 'text': 'Template anlegen: %s' % name})
            summary.append('NEU      %s' % name)
            continue
        changes = []
        for k in MANAGED:
            a, b = cur.get(k), desired[k]
            if k == 'survey_vars':
                a, b = _norm_survey(a), _norm_survey(b)
            if k == 'arguments':
                a = json.dumps(json.loads(a or '[]'))
            if (a or None) != (b or None):
                changes.append(k)
        if 'environment_ids' in desired and sorted(cur.get('environment_ids') or []) != sorted(env_ids):
            changes.append('environment_ids')
        if changes:
            body = dict(cur)
            body.update(desired)
            body.update({'id': cur['id'], 'project_id': pid})
            for k in ('last_task', 'tasks', 'permissions', 'jwt_params'):
                body.pop(k, None)
            actions.append({'method': 'PUT', 'path': '/project/%s/templates/%s' % (pid, cur['id']), 'status': [204],
                            'body': body, 'text': 'Template aktualisieren: %s (%s)' % (name, ', '.join(changes))})
            summary.append('GEÄNDERT %s: %s' % (name, ', '.join(changes)))
        else:
            summary.append('OK       %s' % name)

    if options.get('assign_existing'):
        for tname, vtitle in (config.get('bestehende_templates', {}) or {}).items():
            cur = tpls.get(tname)
            if cur is None:
                summary.append('FEHLT    %s (bestehendes Template nicht gefunden)' % tname)
                continue
            vid = views.get(vprefix + vtitle, {}).get('id')
            if vid and cur.get('view_id') != vid:
                body = dict(cur, view_id=vid, project_id=pid)
                for k in ('last_task', 'tasks', 'permissions', 'jwt_params'):
                    body.pop(k, None)
                actions.append({'method': 'PUT', 'path': '/project/%s/templates/%s' % (pid, cur['id']),
                                'status': [204], 'body': body, 'text': 'Reiter zuordnen: %s -> %s' % (tname, vtitle)})
                summary.append('REITER   %s -> %s' % (tname, vtitle))
    return {'actions': actions, 'summary': summary, 'errors': errors}


def _plan_lists(config, tpls, enums, pid, prefix):
    """Nur Auswahllisten (werte: "@...") bestehender Templates auffrischen. Alles andere am Template - auch
    manuelle Aenderungen in Semaphore - bleibt unveraendert; fehlende Templates werden NICHT angelegt."""
    errors, actions, summary = [], [], []
    for t in config.get('templates', []) or []:
        lists = dict((s['name'], s['werte'][1:]) for s in (t.get('survey') or [])
                     if isinstance(s.get('werte'), str) and s['werte'].startswith('@'))
        if not lists:
            continue
        name = prefix + t['name']
        cur = tpls.get(name)
        if cur is None:
            summary.append('FEHLT    %s (Template nicht gefunden, nichts geaendert)' % name)
            continue
        new_vars, changed = [], []
        for v in cur.get('survey_vars') or []:
            v = dict(v)
            key = lists.get(v.get('name'))
            if key is not None:
                if key not in enums:
                    errors.append('%s: unbekannte Auswahlliste @%s' % (name, key))
                    continue
                values = [{'name': str(x['name']), 'value': str(x['value'])} for x in enums[key]]
                if [(x.get('name'), x.get('value')) for x in (v.get('values') or [])] != \
                        [(x['name'], x['value']) for x in values]:
                    changed.append(v['name'])
                v['values'] = values
            new_vars.append(v)
        if changed:
            body = dict(cur, survey_vars=new_vars, project_id=pid)
            for k in ('last_task', 'tasks', 'permissions', 'jwt_params'):
                body.pop(k, None)
            actions.append({'method': 'PUT', 'path': '/project/%s/templates/%s' % (pid, cur['id']), 'status': [204],
                            'body': body, 'text': 'Auswahlliste aktualisieren: %s (%s)' % (name, ', '.join(changed))})
            summary.append('LISTE    %s: %s' % (name, ', '.join(changed)))
        else:
            summary.append('OK       %s' % name)
    return {'actions': actions, 'summary': summary, 'errors': errors}


def enaf_sem_enum(paths, root, label_key='name', server=False):
    """Dateipfade (am Controller) -> Survey-Werte [{'name': 'Klasse 1 – Titel', 'value': 'klasse1/datei'}]

    server=True: Aufgabe vom Semaphore-Server (erfasst mit "Neue Aufgabe aus Musterloesung") - Kennzeichen im Namen.
    """
    import yaml
    out = []
    for path in sorted(paths or []):
        rel = path[len(root.rstrip('/')) + 1:].replace('\\', '/')
        if rel.endswith('.yml'):
            rel = rel[:-4]
        try:
            with open(path, encoding='utf-8') as fh:
                data = yaml.safe_load(fh) or {}
        except Exception:  # defekte Datei -> nur Dateiname anzeigen
            data = {}
        title = data.get('beschreibung') or data.get(label_key) or rel
        klasse = rel.split('/')[0].replace('klasse', 'Klasse ')
        out.append({'name': '%s – %s%s' % (klasse, str(title)[:70], ' (Server)' if server else ''), 'value': rel})
    return out


def enaf_sem_enum_merge(repo, server):
    """Repository- und Server-Liste zusammenfuehren; gibt es eine Aufgabe in beiden, gilt der Server-Eintrag."""
    merged = dict((v['value'], v) for v in (repo or []))
    merged.update((v['value'], v) for v in (server or []))
    return [merged[k] for k in sorted(merged)]


class FilterModule(object):
    def filters(self):
        return {'enaf_sem_plan': enaf_sem_plan, 'enaf_sem_view_actions': enaf_sem_view_actions,
                'enaf_sem_env_actions': enaf_sem_env_actions,
                'enaf_sem_enum': enaf_sem_enum, 'enaf_sem_enum_merge': enaf_sem_enum_merge}
