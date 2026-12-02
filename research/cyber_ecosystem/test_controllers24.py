"""Checks for incomplete journals, native routing and pass-readout support."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

import eval as pilot
from campaign24 import DESIGN, MODEL_ARMS, score
from finalize24 import qualification, replay_record
from graphs24 import Seat, digest, world_for
import selfmodels24
from release24 import controller_count


class ControllerChecks(unittest.TestCase):
    def test_controller_release_requires_each_frozen_family_and_repetition(self):
        rows=[dict(split=s,rep=r,family=f,sums={"n":n}) for f in DESIGN["primary_families"]
              for s,r,n in (("dev",0,48),("confirm",0,128),("confirm",1,128),("confirm",2,128))]
        controller_count(rows)
        with self.assertRaisesRegex(ValueError,"incomplete"):
            controller_count(rows[:-1]+[rows[0]])

    def test_receipt_head_recovers_private_history_and_exact_metrics(self):
        world=world_for("dev","24","test-only")
        seat=Seat(world,2)
        seat.acquire(seat.choices()[-1])
        seat.acquire(seat.choices()[0])
        pred=[.3]*len(world.labels)
        metrics=score(world,pred,seat,dict(prompt_tokens=31,completion_tokens=9),True)
        record=dict(root=world.root,head=seat.trace.head,pred=pred,metrics=metrics)
        self.assertEqual(replay_record(world,"adaptive",record),len(seat.trace.entries))
        record["head"]="f"*64
        with self.assertRaisesRegex(ValueError,"exactly one"):
            replay_record(world,"adaptive",record)
        record["head"]=seat.trace.head
        metrics["brier"]+=.01
        with self.assertRaisesRegex(ValueError,"brier"):
            replay_record(world,"adaptive",record)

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
