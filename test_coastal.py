import csv
import json
from pathlib import Path
import unittest

from coastal import reference_points
from port_catches import CONFIRMED, related


class NationalReview(unittest.TestCase):
    def test_landmarks_are_not_fishing_spots(self):
        with open('archive-review.csv',encoding='utf-8-sig') as f:
            rows={r['出典ID']:r for r in csv.DictReader(f)}
        self.assertEqual(len(rows),2631)
        points=list(reference_points())
        self.assertEqual(len(points),2350)
        self.assertEqual(sum(bool(p.get('unconfirmedWater')) for p in points),237)
        self.assertEqual(len(points),len({p['id'] for p in points}))
        for p in points:
            r=rows[p['id'].removeprefix('coast-')]
            self.assertEqual(r['照合結果'],'地形のみ')
            self.assertEqual((p['kind'],p['coordinateStatus'],p['status']),('coastal','pending','unknown'))
            self.assertEqual((p['lat'],p['lon']),(float(r['緯度']),float(r['経度'])))

    def test_port_coverage(self):
        with open('location-audit.csv',encoding='utf-8-sig') as f:
            ports={r[0] for r in csv.reader(f) if r[5]=='港湾代表点'}
        with open('port-catches.csv',encoding='utf-8-sig') as f:
            audit=list(csv.DictReader(f))
        self.assertEqual(len(audit),1263)
        self.assertEqual({r['港湾ID'] for r in audit},ports)
        reviewed={p['id']:p for p in json.loads(Path('verified-spots.json').read_text())}
        self.assertFalse(ports & set(reviewed))
        for r in audit:
            self.assertGreater(int(r['照合対象URL数']),0)
            if r['港湾ID'] in CONFIRMED:
                p=reviewed[r['別登録の施設ID']]
                self.assertEqual(p['id'],CONFIRMED[r['港湾ID']])
                self.assertEqual(r['管理者釣果URL'],p['catchEvidence']['url'])
                self.assertIn(r['管理者釣果URL'],p['sources'])
                self.assertIn(p['authorityUrl'],p['sources'])
                self.assertNotIn(r['港湾ID'],p['replaces'])
            else:
                self.assertFalse(r['別登録の施設ID'])

    def test_similar_port_names(self):
        self.assertFalse(related('阪南','大阪南港'))
        self.assertTrue(related('鹿島','鹿島港魚釣り園周辺'))
