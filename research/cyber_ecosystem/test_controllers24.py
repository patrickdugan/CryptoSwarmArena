"""Checks for incomplete journals, native routing and pass-readout support."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

import eval as pilot
from campaign24 import DESIGN, MODEL_ARMS
from finalize24 import qualification
from graphs24 import digest
import selfmodels24


class ControllerChecks(unittest.TestCase):
    def test_final_gate_requires_complete_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            private = directory / "private.json"
            keys = {s: "fixture-"+s for s in ("train","dev","confirm")}
            private.write_text(json.dumps(keys))
            config = dict(split_commitments={s:digest(k) for s,k in keys.items()}, arms=MODEL_ARMS,
                          design=DESIGN, files={}, families=list(pilot.FAMILIES))
            matrix = directory / "matrix.sqlite"
            with closing(sqlite3.connect(matrix)) as db, db:
                db.execute("CREATE TABLE protocol (id INTEGER, body TEXT)")
                db.execute("INSERT INTO protocol VALUES (1,?)", (json.dumps(config),))
                db.execute("CREATE TABLE scores (body TEXT)")
            with self.assertRaisesRegex(ValueError, "incomplete model journal"):
                qualification(matrix, private)

    @unittest.skipUnless(os.getenv("CYBER24_SELF_MODELS"), "optional local native SelfModels checkout")
    def test_pinned_self_head_with_isolated_fixture(self):
        native = selfmodels24.setup_backend(Path(os.environ["CYBER24_SELF_MODELS"]))
        def record(family, i, route):
            labels = pilot.FAMILIES[family]["targets"]
            pred = [((i+j)%5)/5 for j in range(len(labels))]
            m = dict(brier=.1+selfmodels24.ROUTES.index(route)*.1, log_loss=.2, exact_accuracy=1,
                     coverage=1, valid=1, cost=int(route!="fixed_depth")*2, graph_edge_errors=0,
                     graph_edges=1, collateral=0, missed_cost=0, prompt_tokens=10, completion_tokens=2,
                     seconds=1., receipts=3, peak_rss_bytes=100)
            return json.dumps(dict(pred=pred,metrics=m,root=digest(["test",family,i])))
        with closing(sqlite3.connect(":memory:")) as train:
            train.execute("CREATE TABLE bank (f TEXT,i INTEGER,route TEXT,body TEXT)")
            train.executemany("INSERT INTO bank VALUES(?,?,?,?)", (
                (f,i,r,record(f,i,r)) for f in selfmodels24.FAMILIES
                for i in range(selfmodels24.TRAIN_N) for r in selfmodels24.ROUTES))
            head = selfmodels24.fit(train, native)
        with tempfile.TemporaryDirectory() as tmp:
            matrix = Path(tmp) / "fixture.sqlite"
            with closing(sqlite3.connect(matrix)) as db, db:
                db.execute("CREATE TABLE scores (split TEXT,rep INTEGER,family TEXT,idx INTEGER,arm TEXT,body TEXT)")
                db.executemany("INSERT INTO scores VALUES(?,?,?,?,?,?)", (
                    ("dev",0,"21",0,r,record("21",200,r)) for r in selfmodels24.ROUTES))
            result = selfmodels24.evaluate(matrix,native,head)[0]["sums"]
            self.assertEqual(result["n"], 1)
            self.assertIn(result["prompt_tokens"], (10,20))
            self.assertEqual(result["peak_rss_bytes"], 100)
