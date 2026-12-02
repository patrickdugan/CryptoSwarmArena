"""Regression checks for the proof gate, requiring no installed Lean compiler."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import verify_lean


VERSION_OUTPUT = (
    "Lean (version 4.19.0, x86_64-unknown-linux-gnu, "
    "commit 6caaee842e94, Release)\n"
)
# Captured from the pinned compiler, kept independent of EXPECTED_AXIOMS so a
# changed inventory needs an explicit update to the recorded evidence.
AXIOM_OUTPUT = """'TT01.certificate_sound' does not depend on any axioms
'TT01.certified_allow_safe' does not depend on any axioms
'TT01.Finite.mem_finRange' depends on axioms: [propext]
'TT01.Finite.consistentB_iff' depends on axioms: [propext, Quot.sound]
'TT01.Finite.mem_candidates_iff' depends on axioms: [propext, Quot.sound]
'TT01.Finite.checked_certificate' depends on axioms: [propext, Quot.sound]
'TT01.Finite.checked_answer_sound' depends on axioms: [propext, Quot.sound]
'TT01.Finite.checked_allow_safe' depends on axioms: [propext, Quot.sound]
'TT01.Finite.empty_candidates_rejected' depends on axioms: [propext]
"""


def completed(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess(["lean"], returncode, stdout, stderr)


class LeanRunnerTests(unittest.TestCase):
    def test_pinned_compiler_inventory_passes_with_warnings_as_errors(self):
        with patch.object(
            verify_lean,
            "_run",
            side_effect=[completed(VERSION_OUTPUT), completed(AXIOM_OUTPUT)],
        ) as run:
            report = verify_lean.verify("/pinned/bin/lean")
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["kernel_checked_theorems"], 9)
        self.assertEqual(report["axioms_by_theorem"]["TT01.certificate_sound"], [])
        self.assertEqual(
            report["axioms_by_theorem"]["TT01.Finite.checked_allow_safe"],
            ["Quot.sound", "propext"],
        )
        self.assertEqual(
            run.call_args_list[1].args[0],
            ["/pinned/bin/lean", "-DwarningAsError=true", "Authorization.lean"],
        )

    def test_wrong_compiler_version_stops_before_kernel_check(self):
        for version in ("4.18.0", "4.19.01", "4.19.0-rc1"):
            with self.subTest(version=version):
                with patch.object(
                    verify_lean,
                    "_run",
                    return_value=completed(VERSION_OUTPUT.replace("4.19.0", version)),
                ) as run:
                    with self.assertRaisesRegex(ValueError, "expected Lean 4.19.0"):
                        verify_lean.verify()
                    self.assertEqual(run.call_count, 1)

    def test_failed_version_command_stops_before_kernel_check(self):
        with patch.object(
            verify_lean,
            "_run",
            return_value=completed(VERSION_OUTPUT, returncode=1, stderr="broken installation"),
        ) as run:
            with self.assertRaisesRegex(ValueError, "Lean version command failed"):
                verify_lean.verify()
            self.assertEqual(run.call_count, 1)

    def test_admitted_proof_warning_fails_the_kernel_gate(self):
        admitted = (
            "Authorization.lean:24:0: error: declaration uses 'sorry'\n"
            "'TT01.certificate_sound' depends on axioms: [sorryAx]\n"
        )
        with patch.object(
            verify_lean,
            "_run",
            side_effect=[completed(VERSION_OUTPUT), completed(admitted, returncode=1)],
        ):
            with self.assertRaisesRegex(ValueError, "Lean kernel check failed"):
                verify_lean.verify()

    def test_changed_axiom_inventory_rejects_even_zero_exit_code(self):
        variants = {
            "admitted proof": AXIOM_OUTPUT.replace(
                "[propext, Quot.sound]", "[propext, Quot.sound, sorryAx]", 1
            ),
            "extra classical axiom": AXIOM_OUTPUT.replace(
                "[propext, Quot.sound]", "[propext, Quot.sound, Classical.choice]", 1
            ),
            "generic theorem dependency": AXIOM_OUTPUT.replace(
                "'TT01.certificate_sound' does not depend on any axioms",
                "'TT01.certificate_sound' depends on axioms: [propext]",
            ),
            "missing theorem": "\n".join(AXIOM_OUTPUT.splitlines()[1:]) + "\n",
            "duplicate theorem": AXIOM_OUTPUT + AXIOM_OUTPUT.splitlines()[0] + "\n",
        }
        for condition, output in variants.items():
            with self.subTest(condition=condition):
                with patch.object(
                    verify_lean,
                    "_run",
                    side_effect=[completed(VERSION_OUTPUT), completed(output)],
                ):
                    with self.assertRaisesRegex(ValueError, "theorem or axiom inventory changed"):
                        verify_lean.verify()

    def test_kernel_failure_replaces_a_stale_success_receipt(self):
        with tempfile.TemporaryDirectory(prefix="tt01-lean-receipt-") as temporary:
            receipt = Path(temporary) / "lean_verification.json"
            receipt.write_text('{"status":"PASS","kernel_checked_theorems":9}\n')
            with patch(
                "sys.argv", ["verify_lean.py", "--out", str(receipt)]
            ), patch.object(
                verify_lean,
                "_run",
                side_effect=[
                    completed(VERSION_OUTPUT),
                    completed("Authorization.lean: error: unknown identifier", returncode=1),
                ],
            ), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as exited:
                    verify_lean.main()
            self.assertEqual(exited.exception.code, 1)
            report = json.loads(receipt.read_text())
            self.assertEqual(report["status"], "FAIL")
            self.assertIn("unknown identifier", report["error"])
            self.assertNotIn("kernel_checked_theorems", report)

    def test_missing_compiler_and_timeout_produce_failed_receipts(self):
        failures = (
            FileNotFoundError("lean executable unavailable"),
            subprocess.TimeoutExpired(["lean"], verify_lean.TIMEOUT_SECONDS),
        )
        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                with tempfile.TemporaryDirectory(prefix="tt01-lean-failed-") as temporary:
                    receipt = Path(temporary) / "lean_verification.json"
                    with patch(
                        "sys.argv", ["verify_lean.py", "--out", str(receipt)]
                    ), patch.object(
                        verify_lean, "_run", side_effect=failure
                    ), contextlib.redirect_stdout(io.StringIO()):
                        with self.assertRaises(SystemExit) as exited:
                            verify_lean.main()
                    self.assertEqual(exited.exception.code, 1)
                    self.assertEqual(json.loads(receipt.read_text())["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
