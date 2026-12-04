import unittest
from spiral_ln.chs_cti_cert import Episode, FAMILIES, run, world


class CertificateGymTest(unittest.TestCase):
    def test_oracle_and_replay(self):
        for seed in range(5):
            row = run(seed, 3000, 8)
            self.assertEqual(row['correct'], row['total'])
            self.assertEqual(set(row['correct']), set(FAMILIES))
            self.assertGreater(row['stream']['duplicates_skipped'], 0)
            self.assertLess(row['stream']['indexed_rows'], row['stream']['full_scan_rows'])

    def test_deterministic(self):
        self.assertEqual(run(17, 300, 2), run(17, 300, 2))

    def test_budget_and_actions(self):
        db, _, _ = world(1, 30)
        ep = Episode(db, 1)
        with self.assertRaises(ValueError):
            ep.query('raw_sql', 0)
        ep.query('cert', 0)
        with self.assertRaises(ValueError):
            ep.query('file', 0)
        db.close()

    def test_serial_issuer_collision(self):
        db, certs, _ = world(2, 30)
        self.assertEqual(certs[0][2], certs[1][2])
        self.assertNotEqual(certs[0][1], certs[1][1])
        db.close()


if __name__ == '__main__':
    unittest.main()
