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
    return out


def current(views=tuple(CONFIG['ansichten']), templates=()):
    return {
        'views': [{'id': i + 10, 'title': t, 'position': i + 1} for i, t in enumerate(views)],
        'templates': list(templates),
        'inventories': [{'id': 2, 'name': 'windows'}, {'id': 1, 'name': 'server'}],
        'environments': [{'id': 2, 'name': 'windows'}, {'id': 5, 'name': 'ENAF Semaphore API'}],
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
        # erstes weiteres Template mit einer Auswahlliste (>= 2 Werte) kuerzen
        i, sv = next((i, sv) for i, t in enumerate(tpls) if i > 0 for sv in t['survey_vars'] if len(sv['values']) >= 2)
        sv['values'] = sv['values'][:1]
        plan = S.enaf_sem_plan(CONFIG, current(templates=tpls), enums(), OPT)
        self.assertEqual(len(plan['actions']), 2)
        self.assertTrue(all(a['method'] == 'PUT' for a in plan['actions']))
        self.assertIn('playbook', plan['actions'][0]['text'])
        self.assertIn('survey_vars', plan['actions'][1]['text'])
        self.assertEqual(plan['actions'][0]['body']['id'], tpls[0]['id'])
        self.assertEqual(plan['actions'][1]['body']['id'], tpls[i]['id'])

    def test_h2_templates_and_obsolete_cleanup(self):
        names = [t['name'] for t in CONFIG['templates']]
        for n in ('H2_Check_Topologie', 'H2_Build_Topologie', 'H2_Delete_Topologie'):
            self.assertIn(n, names)
        old = [{'id': 55, 'name': 'H2 NovaTech aufbauen', 'view_id': None}]
        plan = S.enaf_sem_plan(CONFIG, current(templates=old), enums(), dict(OPT, assign_existing=True))
        self.assertIn({'method': 'DELETE', 'path': '/project/1/templates/55', 'status': [204], 'body': {},
                       'text': 'Template loeschen (ersetzt): H2 NovaTech aufbauen'}, plan['actions'])
        plan = S.enaf_sem_plan(CONFIG, current(templates=old), enums(), OPT)
        self.assertFalse([a for a in plan['actions'] if a['method'] == 'DELETE'])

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
        team = {'id': 8, 'name': 'Backup', 'playbook': 'playbooks/gns3_config_backup.yml', 'view_id': None,
                'survey_vars': [{'name': 'gns3_project_name'}], 'inventory_id': 2}
        cur = current(templates=[team])
        plan = S.enaf_sem_plan(CONFIG, cur, enums(), dict(OPT, assign_existing=True))
        act = [a for a in plan['actions'] if a['method'] == 'PUT']
        self.assertEqual(len(act), 1)
        body = act[0]['body']
        self.assertEqual(body['view_id'], 10 + CONFIG['ansichten'].index('Konfigurationen'))
        self.assertEqual(body['playbook'], team['playbook'])        # sonst nichts veraendert
        self.assertEqual(body['survey_vars'], team['survey_vars'])
        off = S.enaf_sem_plan(CONFIG, cur, enums(), OPT)
        self.assertFalse(any(a['method'] == 'PUT' for a in off['actions']))


if __name__ == '__main__':
    unittest.main()
