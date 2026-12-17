import unittest
from reviewed import integrate, exclude_closed


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id="a", name="試験用", lat=35, lon=139,
                        kind="pier", structureId="west", prefecture="試験県",
                        municipality="試験市", coordinateBasis="test", note="test",
                        sources=["https://example.org/test"], status="unknown",
                        checkedAt="2025-01-01", coordinateStatus="verified")

    def test_closure(self):
        evidence = [dict(ids=["a"], authorityUrl="https://example.org/",
                         closedAt="2024-01-01", checkedAt="2025-01-01")]
        pending = dict(self.row, coordinateStatus="pending")
        other = dict(pending, id="b")
        self.assertEqual(exclude_closed([pending, other], evidence), [other])
        with self.assertRaises(ValueError):
            exclude_closed([dict(self.row, id="b", replaces=["a"])], evidence)

    def test_alias_and_sources(self):
        raw = dict(self.row, name="別名", sources=["https://example.org/other"])
        merged, = integrate([], [raw], [self.row])
        self.assertEqual(merged["aliases"], ["別名"])
        self.assertEqual(len(merged["sources"]), 2)

    def test_distinct_piers(self):
        east = dict(self.row, id="b", structureId="east")
        self.assertEqual(len(integrate([], [], [self.row, east])), 2)

    def test_invalid_reviews(self):
        for change in [dict(kind="portcandidate"),dict(coordinateStatus="pending"),
                       dict(status="prohibited"),dict(sources=[])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                integrate([], [], [dict(self.row, **change)])

    def test_duplicate_structure(self):
        with self.assertRaises(ValueError):
            integrate([], [], [self.row, dict(self.row, id="b")])
