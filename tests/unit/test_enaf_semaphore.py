# -*- coding: utf-8 -*-
"""Unit-Tests fuer roles/enaf_semaphore/filter_plugins/enaf_semaphore.py (Semaphore-Projekt als Code)."""
import copy
import glob
import os
import sys
import unittest

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'roles', 'enaf_semaphore', 'filter_plugins'))
import enaf_semaphore as S  # noqa: E402

with open(os.path.join(ROOT, 'semaphore', 'enaf_projekt.yml'), encoding='utf-8') as fh:
    CONFIG = yaml.safe_load(fh)


def enums():
    out = {}
    for key, folder in (('topologien', 'topologies'), ('auswertungen', 'evaluation')):
        root = os.path.join(ROOT, folder).replace('\\', '/')
        paths = [p.replace('\\', '/') for p in glob.glob(os.path.join(ROOT, folder, '**', '*.yml'), recursive=True)]
        out[key] = S.enaf_sem_enum(paths, root)
    out['lerntopologien'] = list(out['topologien'])
    return out


def current(views=tuple(CONFIG['ansichten']), templates=()):
    return {
        'views': [{'id': i + 10, 'title': t, 'position': i + 1} for i, t in enumerate(views)],
        'templates': list(templates),
        'inventories': [{'id': 2, 'name': 'windows'}, {'id': 1, 'name': 'server'}],
        'environments': [{'id': 2, 'name': 'windows'}, {'id': 5, 'name': 'ENAF Semaphore API'},
                         {'id': 3, 'name': 'ENAF Secrets'}, {'id': 1, 'name': 'standard'}],
        'repositories': [{'id': 1, 'name': 'ENAF Ansible Playbook'}, {'id': 7, 'name': 'ENAF Test-Branch'}],
    }


OPT = {'project_id': 1, 'assign_existing': False, 'name_prefix': '', 'view_prefix': '', 'repository': ''}


def stored(actions):
    """So, wie Semaphore die angelegten Templates zurueckliefert (required=false kommt als None/fehlt)."""
    out = []
    for i, a in enumerate(actions):
        body = copy.deepcopy(a['body'])
        body['id'] = 100 + i
        for s in body['survey_vars']:
            if not s['required']:
                s.pop('required')
            if not s['default_value']:
                s.pop('default_value')
        out.append(body)
    return out


class TestEnums(unittest.TestCase):
    def test_enum_values(self):
        e = enums()
        values = [v['value'] for v in e['auswertungen']]
        self.assertIn('klasse1/plf_vorbereitung_novatech', values)
        self.assertTrue(all(v['name'].startswith('Klasse ') for v in e['auswertungen']))
        self.assertIn('klasse1/plf_vorbereitung_novatech', [v['value'] for v in e['topologien']])


class TestPlan(unittest.TestCase):
    def test_new_project(self):
        cur = current(views=())
        views = S.enaf_sem_view_actions(CONFIG, cur, OPT)
        self.assertEqual([a['body']['title'] for a in views], CONFIG['ansichten'])
        plan = S.enaf_sem_plan(CONFIG, cur, enums(), dict(OPT, views_pending=True))
        self.assertEqual(plan['errors'], [])
        self.assertEqual(len(plan['actions']), len(CONFIG['templates']))
        self.assertTrue(all(a['method'] == 'POST' for a in plan['actions']))

    def test_idempotent(self):
        first = S.enaf_sem_plan(CONFIG, current(), enums(), OPT)
        second = S.enaf_sem_plan(CONFIG, current(templates=stored(first['actions'])), enums(), OPT)
        self.assertEqual(second['actions'], [], second['summary'])
        self.assertTrue(all(s.startswith('OK') for s in second['summary']))

    def test_detects_changes(self):
        first = S.enaf_sem_plan(CONFIG, current(), enums(), OPT)
        tpls = stored(first['actions'])
        tpls[0]['playbook'] = 'playbooks/alt.yml'
        tpls[1]['survey_vars'][0]['values'] = tpls[1]['survey_vars'][0]['values'][:1]
        plan = S.enaf_sem_plan(CONFIG, current(templates=tpls), enums(), OPT)
        self.assertEqual(len(plan['actions']), 2)
        self.assertTrue(all(a['method'] == 'PUT' for a in plan['actions']))
        self.assertIn('playbook', plan['actions'][0]['text'])
        self.assertIn('survey_vars', plan['actions'][1]['text'])
        self.assertEqual(plan['actions'][0]['body']['id'], tpls[0]['id'])

    def test_unknown_names_are_errors(self):
        cfg = copy.deepcopy(CONFIG)
        cfg['templates'][0]['inventory'] = 'gibt-es-nicht'
        plan = S.enaf_sem_plan(cfg, current(), enums(), OPT)
        self.assertTrue(any('gibt-es-nicht' in e for e in plan['errors']))

    def test_project_config_has_no_broken_survey_fields(self):
        plan = S.enaf_sem_plan(CONFIG, current(), enums(), dict(OPT, views_pending=True))
        self.assertFalse([e for e in plan['errors'] if 'unbekannte Angaben' in e])

    def test_comma_in_unquoted_title_is_reported(self):
        cfg = copy.deepcopy(CONFIG)
        cfg['templates'][0]['survey'] = yaml.safe_load('[{name: p, titel: Projekt (offen, gestartet), pflicht: true}]')
        plan = S.enaf_sem_plan(cfg, current(), enums(), dict(OPT, views_pending=True))
        self.assertTrue(any('unbekannte Angaben' in e and 'gestartet)' in e for e in plan['errors']))

    def test_test_prefix_uses_test_repository(self):
        cur = current(views=['TEST ' + v for v in CONFIG['ansichten']])
        opt = dict(OPT, name_prefix='TEST · ', view_prefix='TEST ', repository='ENAF Test-Branch')
        plan = S.enaf_sem_plan(CONFIG, cur, enums(), opt)
        self.assertEqual(plan['errors'], [])
        self.assertTrue(all(a['body']['name'].startswith('TEST · ') for a in plan['actions']))
        self.assertTrue(all(a['body']['repository_id'] == 7 for a in plan['actions']))

    def test_single_test_view(self):
        opt = dict(OPT, name_prefix='TEST · ', single_view='TEST', repository='ENAF Test-Branch')
        cur = current(views=['TEST'])
        self.assertEqual(S.enaf_sem_view_actions(CONFIG, cur, opt), [])
        self.assertEqual([a['body']['title'] for a in S.enaf_sem_view_actions(CONFIG, current(views=()), opt)], ['TEST'])
        plan = S.enaf_sem_plan(CONFIG, cur, enums(), opt)
        self.assertEqual(plan['errors'], [])
        self.assertTrue(all(a['body']['view_id'] == 10 for a in plan['actions']))

    def test_assign_existing_only_view(self):
        cfg = dict(CONFIG, templates=[], bestehende_templates={'Fremd': 'Aufgaben'})
        team = {'id': 8, 'name': 'Fremd', 'playbook': 'playbooks/fremd.yml', 'view_id': None,
                'survey_vars': [{'name': 'gns3_project_name'}], 'inventory_id': 2}
        cur = current(templates=[team])
        plan = S.enaf_sem_plan(cfg, cur, enums(), dict(OPT, assign_existing=True))
        act = [a for a in plan['actions'] if a['method'] == 'PUT']
        self.assertEqual(len(act), 1)
        body = act[0]['body']
        self.assertEqual(body['view_id'], 10 + CONFIG['ansichten'].index('Aufgaben'))
        self.assertEqual(body['playbook'], team['playbook'])        # sonst nichts veraendert
        self.assertEqual(body['survey_vars'], team['survey_vars'])
        off = S.enaf_sem_plan(cfg, cur, enums(), OPT)
        self.assertFalse(any(a['method'] == 'PUT' for a in off['actions']))


class TestVariablenGruppen(unittest.TestCase):
    def test_missing_groups_created_existing_untouched(self):
        cur = current()
        self.assertEqual(S.enaf_sem_env_actions(CONFIG, cur, OPT), [])        # alle da -> nichts
        cur['environments'] = [e for e in cur['environments'] if e['name'] != 'standard']
        act = S.enaf_sem_env_actions(CONFIG, cur, OPT)
        self.assertEqual([a['body']['name'] for a in act], ['standard'])
        self.assertTrue(all(a['method'] == 'POST' for a in act))
        self.assertNotIn('secrets', act[0]['body'])

    def test_preview_without_group_is_no_error(self):
        cur = current()
        cur['environments'] = [e for e in cur['environments'] if e['name'] != 'standard']
        self.assertEqual(S.enaf_sem_plan(CONFIG, cur, enums(), dict(OPT, views_pending=True))['errors'], [])
        self.assertTrue(S.enaf_sem_plan(CONFIG, cur, enums(), OPT)['errors'])   # beim Anwenden muss sie da sein

    def test_no_secrets_in_config(self):
        for g in CONFIG['variablen_gruppen']:
            for k in (g.get('variablen') or {}):
                self.assertNotRegex(k.lower(), 'pass|secret|token|key')


class TestAlleTemplates(unittest.TestCase):
    """enaf_projekt.yml enthaelt alle Templates des Teams (Henry H1/H2, Mattias H3/H4, Laurin H5-H7)."""

    TEAM = ('H1 Check', 'H1 v4', 'H1 v6', 'Windows Test', 'H2_Check_Topology', 'H2_Build_Topology',
            'H2_Delete_Topologie', 'H2 Check Novatec', 'H2 NovaTech aufbauen', 'Backup', 'Config-Recovery',
            'GNS3 Discover', 'Update')

    def test_team_templates_present(self):
        names = [t['name'] for t in CONFIG['templates']]
        self.assertEqual(len(names), len(set(names)), 'doppelte Template-Namen')
        for n in self.TEAM:
            self.assertIn(n, names)
        for t in CONFIG['templates']:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, t['playbook'])), t['playbook'])

    def test_several_variable_groups(self):
        plan = S.enaf_sem_plan(CONFIG, current(), enums(), OPT)
        h1 = [a['body'] for a in plan['actions'] if a['body']['name'] == 'H1 v4'][0]
        self.assertEqual(h1['environment_id'], 2)
        self.assertEqual(h1['environment_ids'], [2, 3])
        tpls = stored(plan['actions'])
        tpls[[t['name'] for t in tpls].index('H1 v4')]['environment_ids'] = [2]
        again = S.enaf_sem_plan(CONFIG, current(templates=tpls), enums(), OPT)
        self.assertEqual([a['text'] for a in again['actions']], ['Template aktualisieren: H1 v4 (environment_ids)'])


class TestServerAufgaben(unittest.TestCase):
    """Aufgaben vom Server (Neue Aufgabe aus Musterloesung, ohne GitHub) in den Auswahllisten."""

    def test_merge_server_wins_and_is_marked(self):
        repo = [{'name': 'Klasse 1 – A', 'value': 'klasse1/a'}, {'name': 'Klasse 1 – B', 'value': 'klasse1/b'}]
        server = [{'name': 'Klasse 1 – B neu (Server)', 'value': 'klasse1/b'}, {'name': 'Klasse 2 – C (Server)', 'value': 'klasse2/c'}]
        merged = S.enaf_sem_enum_merge(repo, server)
        self.assertEqual([v['value'] for v in merged], ['klasse1/a', 'klasse1/b', 'klasse2/c'])
        self.assertEqual(merged[1]['name'], 'Klasse 1 – B neu (Server)')

    def test_enum_marks_server(self):
        import tempfile
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, 'klasse1'))
        path = os.path.join(d, 'klasse1', 'vlan.yml')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('name: VLAN\nbeschreibung: VLAN Grundlagen\n')
        out = S.enaf_sem_enum([path.replace(os.sep, '/')], d.replace(os.sep, '/'), server=True)
        self.assertEqual(out, [{'name': 'Klasse 1 – VLAN Grundlagen (Server)', 'value': 'klasse1/vlan'}])

    def test_only_lists_changes_nothing_else(self):
        live = {'id': 12, 'name': 'H6 Auswertung', 'playbook': 'playbooks/h6_auswertung.yml', 'view_id': 99,
                'description': 'von Hand geaendert', 'arguments': '[]', 'inventory_id': 2,
                'survey_vars': [{'name': 'topologie', 'type': 'enum', 'values': [{'name': 'alt', 'value': 'klasse1/alt'}]},
                                {'name': 'enaf_pcs', 'type': '', 'values': None}]}
        team = {'id': 25, 'name': 'H2_Build_Topology', 'survey_vars': [{'name': 'topologie', 'values': []}]}
        e = enums()
        e['auswertungen'] = e['auswertungen'] + [{'name': 'Klasse 2 – Neu (Server)', 'value': 'klasse2/neu'}]
        plan = S.enaf_sem_plan(CONFIG, current(templates=[live, team]), e, dict(OPT, nur_auswahllisten=True))
        self.assertEqual(plan['errors'], [])
        self.assertEqual(len(plan['actions']), 1)                    # nur H6, nichts angelegt, Henrys Template nicht
        body = plan['actions'][0]['body']
        self.assertEqual(body['id'], 12)
        for k in ('playbook', 'view_id', 'description', 'arguments', 'inventory_id'):
            self.assertEqual(body[k], live[k])
        self.assertIn('klasse2/neu', [v['value'] for v in body['survey_vars'][0]['values']])
        self.assertEqual(body['survey_vars'][1], live['survey_vars'][1])
        again = S.enaf_sem_plan(CONFIG, current(templates=[dict(live, survey_vars=body['survey_vars']), team]), e,
                                dict(OPT, nur_auswahllisten=True))
        self.assertEqual(again['actions'], [])


if __name__ == '__main__':
    unittest.main()
