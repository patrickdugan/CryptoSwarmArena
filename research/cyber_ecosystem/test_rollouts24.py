"""Interface regression checks. These fixtures never contribute experiment measurements."""
import json
from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path

from campaign24 import model_episode, score
from graphs24 import world_for
from inkling24 import Inkling
from teacher24 import assess


class RolloutTest(unittest.TestCase):
    def test_matched_acquisition_and_abstention(self):
        class InterfaceFixture:
            def predict(self, view, labels, choices, **kwargs):
                answer = dict.fromkeys(labels, .4)
                answer["abstain"] = not choices
                if choices:
                    self_test.assertTrue(kwargs["force_query"])
                    answer["acquire"] = choices[-1]
                return answer, {"prompt_tokens": 10, "completion_tokens": 3}
        self_test = self
        w = world_for("dev", "21", "interface-test")
        seat, pred, usage, valid = model_episode(w, "adaptive", InterfaceFixture())
        result = score(w, pred, seat, usage, valid)
        self.assertEqual((result["cost"], result["coverage"], result["valid"]), (2, 0, 1))
        self.assertEqual((result["prompt_tokens"], result["completion_tokens"]), (30, 9))

    def test_nonlocal_transport_refused_before_request(self):
        with self.assertRaises(ValueError):
            Inkling(1, host="192.0.2.1")

    def test_teacher_gate_requires_complete_development(self):
        with tempfile.TemporaryDirectory() as tmp:
            dbpath=Path(tmp)/"journal.sqlite"
            with closing(sqlite3.connect(dbpath)) as db, db:
                db.execute("CREATE TABLE protocol (body TEXT)")
                db.execute("INSERT INTO protocol VALUES(?)",(json.dumps(dict(model="fixture",checkpoint_sha256="0"*64)),))
                db.execute("CREATE TABLE scores (idx INTEGER,arm TEXT,body TEXT,split TEXT,rep INTEGER,family TEXT)")
            self.assertIsNone(assess(dbpath)["qualified"])
