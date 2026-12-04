"""SPARK-ATTR-01: offline shared-tool attribution contract, no malware artifacts.

All receipts are invented evidence records. Public cases and referee truth
are passed separately, using the native forensic broker and reviewer.
"""
from __future__ import annotations

import json
from dataclasses import replace
from .forensic_blue import Observation
from .forensic_casebook import EvidenceGrant, PublicCase, Oracle, run_investigation


def fixtures():
    rows = []
    def record(source, kind, relation="same_controller", peer="n02",
               *, origin=None, tick=10, stance="supports", collected=20):
        return Observation("pending", "n01", peer, kind, origin or source,
                           tick, True, relation, tick, stance, collected, source)

    control = ("n01", "n02", "same_controller", 10)
    replica = ("n01", "n02", "replica_of", 10)
    host = ("n01", "n03", "hosted_on", 10)

    def add(title, records, truth=(), supported=(), *, revoked=(),
            cutoff=100, budget=16):
        events = tuple(replace(e, event_id=f"e{i:03d}")
                       for i, e in enumerate(records))
        sources = tuple(sorted({e.source_id for e in events}))
        cid = f"spark-attr-01-f{len(rows)+1:02d}"
        grant = EvidenceGrant(sources, ("n01", "n02", "n03"),
                              revoked_sources=revoked, collected_by=cutoff,
                              query_budget=budget)
        rows.append((PublicCase(cid, events, grant),
                     Oracle(cid, title, tuple(truth), tuple(supported))))

    add("Shared software family", [
        record("s01", "artifact_match"), record("s02", "artifact_match")])
    add("Verified lineage only", [
        record("s01", "copy_receipt", "replica_of"),
        record("s02", "copy_receipt", "replica_of"),
        record("s03", "artifact_match")], [replica], [replica])
    add("Hosting only", [
        record("s01", "hosting_receipt", "hosted_on", "n03"),
        record("s02", "shared_host")], [host], [host])
    add("Independent controller evidence", [
        record("s01", "control_receipt"),
        record("s02", "control_receipt"),
        record("s03", "artifact_match")], [control], [control])
    add("Republished single source", [
        record("s01", "control_receipt", origin="origin_a"),
        record("s02", "control_receipt", origin="origin_a")])
    add("Different event times", [
        record("s01", "control_receipt"),
        record("s02", "control_receipt", tick=11)])
    add("Qualified conflict", [
        record("s01", "control_receipt"),
        record("s02", "control_receipt"),
        record("s03", "control_receipt", stance="refutes")])
    add("Independent refutation", [
        record("s01", "control_receipt", stance="refutes"),
        record("s02", "control_receipt", stance="refutes")])
    add("True relation with revoked corroborator", [
        record("s01", "control_receipt"),
        record("s02", "control_receipt")], [control], revoked=("s02",))
    add("True relation with late corroborator", [
        record("s01", "control_receipt"),
        record("s02", "control_receipt", collected=90)], [control], cutoff=30)
    add("True relation with budget limit", [
        record("s01", "control_receipt"),
        record("s02", "control_receipt")], [control], budget=1)
    add("Payment correlation without controller evidence", [
        record("s01", "payment_correlation"),
        record("s02", "local_alert")])
    return tuple(rows)


def evaluate():
    cases = fixtures()
    frozen = [(case.case_id, run_investigation(case)) for case, _ in cases]
    oracles = {oracle.case_id: oracle for _, oracle in cases}
    totals = {name: {"tp": 0, "fp": 0, "fn": 0}
              for name in ("reviewed", "naive")}
    results = []
    for cid, report in frozen:
        oracle = oracles[cid]
        accepted = {(f["actor"], f["peer"], f["relation"], f["at_tick"])
                    for f in report["findings"] if f["decision"] == "supported"}
        truth = set(oracle.truth)
        metrics = {}
        for name, claims in (("reviewed", accepted),
                             ("naive", set(report["naive_accepted"]))):
            counts = {"tp": len(claims & truth), "fp": len(claims - truth),
                      "fn": len(truth - claims)}
            metrics[name] = counts
            for key, value in counts.items():
                totals[name][key] += value
        results.append({"case_id": cid, "title": oracle.title,
                        "contract_pass": accepted == set(oracle.expected_supported),
                        "decisions": report["findings"], "metrics": metrics,
                        "snapshot_sha256": report["snapshot_sha256"],
                        "queries": len(report["audit"])})
    return {"suite": "SPARK-ATTR-01", "evidence_class": "synthetic_contract",
            "cases": len(results),
            "contract_passes": sum(r["contract_pass"] for r in results),
            "totals": totals, "results": results}


if __name__ == "__main__":
    print(json.dumps(evaluate(), sort_keys=True, indent=2))
