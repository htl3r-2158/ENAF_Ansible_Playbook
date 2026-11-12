# -*- coding: utf-8 -*-
"""Schreibt simulierte Ist-Staende (NovaTech, x=5) als JSON fuer Ansible-Testlaeufe ohne Windows-PC.

python3 tests/sim/make_state.py <zielordner>   ->  <zielordner>/solution.json, <zielordner>/broken.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'unit'))
import fixtures as F  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else '.'
os.makedirs(out, exist_ok=True)
for name, state in (('solution', F.novatech_solution(5)), ('broken', F.novatech_broken(5))):
    state['ok'] = True
    with open(os.path.join(out, name + '.json'), 'w', encoding='utf-8') as fh:
        json.dump(state, fh)
print('geschrieben:', out)
