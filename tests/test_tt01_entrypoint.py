"""Exercise the checkout CLI from a different working directory."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class TT01Entrypoint(unittest.TestCase):
    def run_cli(self, directory, *arguments):
        root = Path(__file__).resolve().parents[1]
        return subprocess.run(
            [sys.executable, '-m', 'spiral_ln.tt01_benchmark', *arguments],
            cwd=directory, env=dict(os.environ, PYTHONPATH=str(root / 'src')),
            capture_output=True, text=True, timeout=30,
        )

    def test_help_outside_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(tmp, '--help')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--out', result.stdout)

    def test_existing_receipts_survive_rejected_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            sentinel = Path(tmp) / 'qualification.json'
            sentinel.write_text('previous receipt')
            result = self.run_cli(tmp, '--out', tmp)
            self.assertEqual(sentinel.read_text(), 'previous receipt')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('empty output directory', result.stderr)


if __name__ == '__main__':
    unittest.main()
