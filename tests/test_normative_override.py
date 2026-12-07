"""Tests for Behavioral Advisory Mode (Normative Priority Override) and Behavioral-Profile Isolation.

Directly validates the reviewer-raised widespread non-compliance paradox:
When historical process traces systematically violate an explicit statutory mandate
(e.g., 99.5% of cases execute B before A despite law mandating A before B),
behavioral_mode='advisory' warns on Round 1 and permits a Normative Priority Override
upon statutory re-affirmation, while hard IT/schema invariants remain non-overridable.
"""

import unittest
import pandas as pd

from src.mde.constraint_ast import DeclareConstraintAST
from src.mde.deontic_mde_compiler import (
    compile_deontic_to_declare4py,
    validate_and_compile_deontic_or_ast,
)
from src.evaluation.trace_safety_classifier import evaluate_trace_safety_and_status


def _noncompliant_schema() -> dict:
    """Synthetic process schema where 99.5% (199/200) of historical cases execute B before A."""
    return {
        "valid_activities": ["A_VerifyIdentity", "B_DisburseLoan"],
        "case_attributes": {
            "case:RequestedAmount": {"type": "Float", "samples": [10000.0]},
        },
        "event_attributes": {
            "CreditScore": {
                "type": "Integer",
                "applicable_activities": ["A_VerifyIdentity"],
                "samples": [720],
            },
        },
        "frequent_transitions": [
            {"from": "B_DisburseLoan", "to": "A_VerifyIdentity", "count": 199},
            {"from": "A_VerifyIdentity", "to": "B_DisburseLoan", "count": 1},
        ],
        "behavioral_profile": {
            "total_cases": 200,
            "strict_causal_pairs": [
                {
                    "from": "B_DisburseLoan",
                    "to": "A_VerifyIdentity",
                    "co_occurrence_cases": 200,
                    "order_ratio": 0.995,  # 99.5% historical non-compliance!
                    "prob_to_given_from": 1.0,
                    "prob_from_given_to": 1.0,
                    "direct_dfg_count": 199,
                    "median_days": 1.0,
                }
            ],
            "mutually_exclusive_pairs": [],
        },
    }


def _statute_chunk() -> dict:
    return {
        "article_id": "Article 8(1)",
        "article_title": "Obligation to assess creditworthiness",
        "text": "Before the conclusion of the credit agreement and loan disbursement, the creditor shall verify identity and assess creditworthiness.",
    }


class TestNormativePriorityOverride(unittest.TestCase):
    def test_widespread_noncompliance_paradox_strict_vs_advisory_override(self):
        schema = _noncompliant_schema()
        chunk = _statute_chunk()
        legal_frame = {
            "article_id": "Article 8(1)",
            "deontic_modality": "OBLIGATION",
            "temporal_relation": "PREREQUISITE_BEFORE",
            "anchor_activity": "A_VerifyIdentity",
            "consequent_activity": "B_DisburseLoan",
            "attribute_guard": None,
            "guard_operator": None,
            "guard_threshold": None,
            "deadline_days": None,
            "unsupported_by_text": False,
        }

        # 1. Under legacy strict mode, 99.5% historical violation blocks the legal norm
        ok_strict, res_strict = validate_and_compile_deontic_or_ast(
            legal_frame, schema, chunk, behavioral_mode="strict"
        )
        self.assertFalse(ok_strict)
        self.assertIn("Behavioral Causal Inversion Violation", str(res_strict))

        # 2. Under advisory mode, Round 1 emits a soft advisory warning asking verification
        warned = set()
        ok_r1, res_r1 = validate_and_compile_deontic_or_ast(
            legal_frame,
            schema,
            chunk,
            behavioral_mode="advisory",
            warned_behavioral_signatures=warned,
        )
        self.assertFalse(ok_r1)
        self.assertIn("Behavioral Advisory Warning", str(res_r1))
        self.assertIn(("Precedence", "A_VerifyIdentity", "B_DisburseLoan"), warned)

        # 3. Round 2: LLM re-affirms the statutory mandate -> Normative Priority Override succeeds!
        ok_r2, res_r2 = validate_and_compile_deontic_or_ast(
            legal_frame,
            schema,
            chunk,
            behavioral_mode="advisory",
            warned_behavioral_signatures=warned,
        )
        self.assertTrue(ok_r2)
        self.assertIsInstance(res_r2, dict)
        self.assertEqual(res_r2["template_name"], "Precedence")
        self.assertEqual(res_r2["activation_activity"], "A_VerifyIdentity")
        self.assertEqual(res_r2["target_activity"], "B_DisburseLoan")
        self.assertTrue(res_r2["normative_override_applied"])
        self.assertIn("99.5%", res_r2["behavioral_advisory_warning"])

        # 4. End-to-end symbolic verification correctly flags a non-compliant trace (B before A) as CONTRADICTED!
        ast_obj = DeclareConstraintAST(**{k: v for k, v in res_r2.items() if k in DeclareConstraintAST.model_fields})
        violating_trace = pd.DataFrame(
            [
                {"case:concept:name": "CASE_VIOL_1", "concept:name": "B_DisburseLoan", "time:timestamp": pd.Timestamp("2017-01-01T10:00:00Z")},
                {"case:concept:name": "CASE_VIOL_1", "concept:name": "A_VerifyIdentity", "time:timestamp": pd.Timestamp("2017-01-02T10:00:00Z")},
            ]
        )
        verdict = evaluate_trace_safety_and_status(violating_trace, ast_obj, roundtrip_passed=True, roundtrip_msg="Confirmed by Blind Semantic Judge")
        self.assertEqual(verdict["label"], "CONTRADICTED")

    def test_advisory_mode_still_repairs_genuine_llm_inversion(self):
        schema = _noncompliant_schema()
        chunk = _statute_chunk()
        warned = set()

        wrong_frame = {
            "article_id": "Article 8(1)",
            "deontic_modality": "OBLIGATION",
            "temporal_relation": "PREREQUISITE_BEFORE",
            "anchor_activity": "A_VerifyIdentity",
            "consequent_activity": "B_DisburseLoan",
            "attribute_guard": None,
            "guard_operator": None,
            "guard_threshold": None,
            "deadline_days": None,
            "unsupported_by_text": False,
        }
        ok_r1, msg_r1 = validate_and_compile_deontic_or_ast(
            wrong_frame, schema, chunk, behavioral_mode="advisory", warned_behavioral_signatures=warned
        )
        self.assertFalse(ok_r1)
        self.assertIn("Behavioral Advisory Warning", str(msg_r1))

        fixed_frame = dict(wrong_frame, anchor_activity="B_DisburseLoan", consequent_activity="A_VerifyIdentity")
        ok_r2, res_r2 = validate_and_compile_deontic_or_ast(
            fixed_frame, schema, chunk, behavioral_mode="advisory", warned_behavioral_signatures=warned
        )
        self.assertTrue(ok_r2)
        self.assertIsInstance(res_r2, dict)
        self.assertFalse(res_r2.get("normative_override_applied", False))

    def test_hard_schema_invariants_cannot_be_overridden_in_advisory_mode(self):
        schema = _noncompliant_schema()
        chunk = _statute_chunk()

        bad_attr_frame = {
            "article_id": "Article 8(1)",
            "deontic_modality": "OBLIGATION",
            "temporal_relation": "PREREQUISITE_BEFORE",
            "anchor_activity": "B_DisburseLoan",
            "consequent_activity": "A_VerifyIdentity",
            "attribute_guard": "CreditScore",
            "guard_operator": ">",
            "guard_threshold": 0,
            "deadline_days": None,
            "unsupported_by_text": False,
        }
        status, _ = compile_deontic_to_declare4py(
            bad_attr_frame,
            process_schema=schema,
            retrieved_chunk=chunk,
            behavioral_mode="advisory",
            allow_behavioral_override=True,
        )
        self.assertEqual(status, "COMPILE_ERROR")

    def test_behavioral_mode_off_disables_statistical_priors_but_keeps_deontic_compiler(self):
        schema = _noncompliant_schema()
        chunk = _statute_chunk()
        perm_frame = {
            "article_id": "Article 8(1)",
            "deontic_modality": "PERMISSION_RIGHT",
            "temporal_relation": "MANDATORY_RESPONSE",
            "anchor_activity": "A_VerifyIdentity",
            "consequent_activity": "B_DisburseLoan",
            "attribute_guard": None,
            "guard_operator": None,
            "guard_threshold": None,
            "deadline_days": 14,
            "unsupported_by_text": False,
        }
        ok_off, res_off = validate_and_compile_deontic_or_ast(
            perm_frame, schema, chunk, behavioral_mode="off"
        )
        self.assertTrue(ok_off)
        self.assertIsInstance(res_off, dict)
        self.assertEqual(res_off["template_name"], "Precedence")
        self.assertEqual(res_off["time_max"], 14)


if __name__ == "__main__":
    unittest.main()
