"""Regression tests for TT-02's complete-corpus admission boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from research.tt02.audit import audit
from research.tt02.design import catalog, episodes
from research.tt02.lineage import allocation_index, verify_archive
from research.tt02.qualify import archive, run_episode


class AdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = allocation_index(audit())
        cls.ep = next(episodes(catalog()[0]))
        cls.lineage = {"schema": "tt02.lineage.v1", "episode": cls.ep.id, "split": "train",
                       "class": cls.index["classes"][cls.ep.template.id], "source_sha256": "fixture",
                       "allocation_sha256": cls.index["allocation_sha256"], "steps": run_episode(cls.ep, "full")}

    def reject(self, rows, reason):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "test.gz"
            with archive(path) as write:
                for row in rows:
                    write(row)
            with self.assertRaisesRegex(ValueError, reason):
                verify_archive(path, self.index, "fixture")

    def test_split_provenance(self):
        for key in ("source_sha256", "allocation_sha256", "class"):
            with self.subTest(field=key):
                self.reject([{**self.lineage, key: "changed"}], "provenance")
        held_out = next(episodes(next(t for t in catalog() if t.split == "confirmation")))
        self.reject([{**self.lineage, "episode": held_out.id}], "foreign")
        self.reject([{**self.lineage, "split": "development"}], "foreign")

    def test_completeness(self):
        self.reject([], "missing")
        self.reject([self.lineage] * 2, "repeated")
