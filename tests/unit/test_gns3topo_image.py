"""H2: Bilder (z. B. Hintergrund) in Topologien - Bauplan bettet sie so ein, wie GNS3 sie erwartet."""
import base64
import hashlib
import os
import sys
import unittest
import xml.etree.ElementTree as ET

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'roles', 'gns3topo', 'filter_plugins'))
import gns3topo as G  # noqa: E402

SVG = '{http://www.w3.org/2000/svg}'
XLINK = '{http://www.w3.org/1999/xlink}href'


class TestImageDrawing(unittest.TestCase):
    def test_startrek_background_is_embedded_like_gns3_expects(self):
        d = os.path.join(ROOT, 'topologies', 'klasse3')
        with open(os.path.join(d, 'foederationsnetz_startrek.yml'), encoding='utf-8') as fh:
            topo = yaml.safe_load(fh)
        types = {n['type']: n['type'] for n in topo['nodes']}
        plan = G.gns3topo_plan(topo, types, image_dir=d)
        self.assertEqual(plan['errors'], [])
        imgs = [x for x in plan['drawings'] if 'data:image' in x['svg']]
        self.assertEqual(len(imgs), 1)
        root = ET.fromstring(imgs[0]['svg'])                 # wie gns3server Drawing.svg: genau ein <image>
        elems = root.findall(SVG + 'image')
        self.assertEqual(len(elems), 1)
        href = elems[0].get(XLINK)
        self.assertTrue(href.startswith('data:image/jpeg;base64,'))
        data = base64.b64decode(href.split(',', 1)[1])
        # GNS3 benennt die Datei nach dem MD5 -> gleicher Name wie im Original-Projekt
        self.assertEqual(hashlib.md5(data).hexdigest() + '.jpg', os.path.basename(
            [x for x in topo['drawings'] if 'image' in x][0]['image']))

    def test_bad_image_paths_are_errors(self):
        for rel in ('../geheim.jpg', '/etc/x.jpg', 'images/x.bmp', 'images/fehlt.jpg'):
            topo = {'name': 'T', 'nodes': [], 'links': [], 'drawings': [{'x': 0, 'y': 0, 'image': rel}]}
            plan = G.gns3topo_plan(topo, {}, image_dir=ROOT)
            self.assertTrue(plan['errors'], rel)

    def test_without_design_no_image(self):
        topo = {'name': 'T', 'nodes': [], 'links': [], 'drawings': [{'x': 0, 'y': 0, 'image': 'images/fehlt.jpg'}]}
        self.assertEqual(G.gns3topo_plan(topo, {}, design=False, image_dir=ROOT)['drawings'], [])


if __name__ == '__main__':
    unittest.main()
