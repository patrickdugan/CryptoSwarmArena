import tempfile
from pathlib import Path
import unittest

import tt01 as t


class InputValidation(unittest.TestCase):
    def test_reject_invalid_inspection_state(self):
        valid = dict(f=9, v=6, known=1, values=1, world=31, budget=3, mode='greedy')
        invalid = (
            ('f', True), ('f', 18), ('v', -1), ('v', 8),
            ('known', -1), ('known', 64), ('known', True),
            ('values', 2), ('values', 0), ('values', False),
            ('world', 64), ('world', 0), ('world', True),
            ('budget', -1), ('budget', 7), ('budget', True), ('mode', 'greeedy'),
        )
        for field, value in invalid:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                t.inspect(**(valid | {field: value}))

    def test_unobserved_zero_value_is_read_correctly(self):
        result = t.inspect(9, 6, 0, 0, 15, 6, 'greedy')
        self.assertIs(result['answer'], True)
        self.assertIn([4, False], result['queries'])

    def test_invalid_campaign_options_write_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'new'
            for limit in (0, -1, True, 0.5):
                with self.subTest(limit=limit), self.assertRaises(ValueError):
                    t.evaluate(output, limit=limit)
                self.assertFalse(output.exists())
            with self.assertRaises(ValueError):
                t.evaluate(output, export='false')
            self.assertFalse(output.exists())

    def test_no_export_preserves_existing_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            archive = output / 'train_traces.jsonl.gz'
            archive.write_bytes(b'existing')
            with self.assertRaises(FileExistsError):
                t.evaluate(output, export=False)
            self.assertEqual(archive.read_bytes(), b'existing')
            self.assertEqual(list(output.iterdir()), [archive])

    def test_partial_rerun_cannot_leave_a_stale_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            receipt = output / 'verification.json'
            original = '{"status":"PASS","verified_train_receipts":52224}'
            receipt.write_text(original)
            with self.assertRaises(FileExistsError):
                t.evaluate(output, limit=1)
            self.assertEqual(receipt.read_text(), original)
            self.assertEqual(list(output.iterdir()), [receipt])


if __name__ == '__main__':
    unittest.main()
