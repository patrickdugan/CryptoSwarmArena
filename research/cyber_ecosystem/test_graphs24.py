import copy
from dataclasses import replace
import itertools
import unittest

from campaign24 import symbolic
import eval as pilot
from graphs24 import Seat, Trace, operation_verdict, replay_labels, topology, verify, world_for


class GraphTest(unittest.TestCase):
    def test_all_latents_and_split_structures(self):
        for split, family, state in itertools.product(("train","dev","confirm"),("21","24"),pilot.STATES):
            w = world_for(split,family,"fixture",state=state)
            all_labels = replace(w,labels=pilot.BITS+("violation",))
            self.assertEqual(replay_labels(all_labels),state+(pilot.target(state,"violation"),))
        for family in ("21","24"):
            self.assertEqual(len({len(topology(family,split,pilot.STATES[0])) for split in
                                  ("train","dev","confirm")}),3)

    def test_receipts_and_denials(self):
        w = world_for("train","24","fixture")
        seat = Seat(w,1)
        previous = seat.trace.head
        for q in ("referee","unknown",{},None,w.initial[0]):
            self.assertIsNone(seat.acquire(q))
        self.assertEqual(previous,seat.trace.head)
        self.assertIsNotNone(seat.acquire(seat.choices()[0]))
        self.assertIsNone(seat.acquire(w.allowed[-1]))
        verify(w,seat.trace.entries,seat.trace.head,1,1)
        self.assertFalse(seat.trace.public())
        with self.assertRaises(ValueError):
            verify(w,seat.trace.entries[:-1],previous,1,1)
        tampered = Trace()
        for entry in copy.deepcopy(seat.trace.entries):
            entry["event"]["value"] ^= 1
            tampered.append(entry["event"])
        with self.assertRaises(ValueError):
            verify(w,tampered.entries,tampered.head,1,1)

    def test_unobservable_operator_and_benign_twin(self):
        base = (0,1,0,0,0,0,0)
        twin = (1,1,0,0,0,0,0)
        for i in range(500):
            root = str(i)
            a,b = (world_for("train","21",root,state=s) for s in (base,twin))
            # Couple emission noise; select a pair indistinguishable on every
            # accessible channel, including all possible adaptive read histories.
            if all(a.values[q]==b.values[q] for q in a.initial+a.allowed):
                self.assertNotEqual(a.truth,b.truth)
                self.assertEqual(Seat(a).view(),Seat(b).view())
                for arm in ("initial","fixed","greedy","exact"):
                    self.assertEqual(symbolic(a,arm)[1],symbolic(b,arm)[1])
                break
        else:
            self.fail("no equivalent twin")
        verdicts = {operation_verdict(topology("21","dev",state,revoked))
                    for state in (base,twin) for revoked in (False,True)}
        self.assertEqual(verdicts,{"PERMITTED","PROHIBITED","UNSPECIFIED"})
