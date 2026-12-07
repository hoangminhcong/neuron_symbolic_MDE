"""Unit tests verifying the upgraded DECLARE-Faithful Behavioral Profile,
minimum-support gating, zero-sentinel Numeric Entity Guard, and REPAIR_UNRESOLVED reason code."""

import unittest
from datetime import datetime, timedelta, timezone
import pandas as pd

from src.mde.constraint_ast import DeclareConstraintAST
from src.mde.deontic_mde_compiler import check_behavioral_profile_grounding
from src.preprocessing.extract_process_schema import compute_declare_behavioral_profile
from src.symbolic.verbalizer_roundtrip import verify_generic_numeric_entities
from src.evaluation.trace_safety_classifier import ReasonType, evaluate_trace_safety_and_status


def _make_log(trace_patterns):
    """Build a synthetic event log DataFrame from list of (count, [act1, act2, ...])."""
    rows = []
    cid = 0
    base = datetime(2020, 1, 1, tzinfo=timezone.utc)
    for count, seq in trace_patterns:
        for _ in range(count):
            cid += 1
            for step, act in enumerate(seq):
                rows.append({
                    "case:concept:name": f"C{cid}",
                    "concept:name": act,
                    "time:timestamp": base + timedelta(hours=step),
                })
    return pd.DataFrame(rows)


def _schema_from_log(df, min_support_occ=100, min_support_prohibition=1000):
    dp = compute_declare_behavioral_profile(
        df,
        min_support_occ=min_support_occ,
        min_support_prohibition=min_support_prohibition,
    )
    return {
        "valid_activities": sorted(df["concept:name"].unique().tolist()),
        "behavioral_profile": {"declare_profile": dp},
    }


class TestDeclareFaithfulBehavioralProfile(unittest.TestCase):
    def test_1a_not_precedence_direct_conflict_vs_reverse_order_warning(self):
        # 1050 traces A -> B (>= n_prohib_occ=1000): Not Precedence(A, B) is directly violated (Sup_Prec(A, B) = 1.0)
        df = _make_log([(1050, ["A", "B"])])
        schema = _schema_from_log(df)

        ast_conflict = DeclareConstraintAST(
            article_id="Art. 1", template_name="Not Precedence", activation_activity="A", target_activity="B"
        )
        ok, msg = check_behavioral_profile_grounding(ast_conflict, schema)
        self.assertFalse(ok)
        self.assertIn("Behavioral Not-Precedence Conflict", msg)

        # Below prohibition support (150 < 1000): direct conflict must NOT fire
        df_low = _make_log([(150, ["A", "B"])])
        ok_low, _ = check_behavioral_profile_grounding(ast_conflict, _schema_from_log(df_low))
        self.assertTrue(ok_low)

        # Not Precedence(B, A): B never precedes A while A precedes B >= 95% -> Reverse-Order Dominance Warning (NOT vacuity!)
        ast_rev = DeclareConstraintAST(
            article_id="Art. 1", template_name="Not Precedence", activation_activity="B", target_activity="A"
        )
        ok_v, msg_v = check_behavioral_profile_grounding(ast_rev, schema)
        self.assertFalse(ok_v)
        self.assertIn("Behavioral Reverse-Order Dominance Warning", msg_v)
        self.assertNotIn("vacuous", msg_v.lower())

        # Mutually exclusive pair (like R06 O_Refused / A_Pending) -> PASSES Not Precedence cleanly
        df_me = _make_log([(1050, ["A"]), (1050, ["B"])])
        schema_me = _schema_from_log(df_me)
        ok_me, _ = check_behavioral_profile_grounding(ast_conflict, schema_me)
        self.assertTrue(ok_me)

    def test_1b_response_handles_repeated_b_a_b_traces(self):
        # B -> A -> B: first(B) < first(A), yet every A IS followed by B (Sup_Resp(A, B) = 1.0)
        df = _make_log([(150, ["B", "A", "B"])])
        schema = _schema_from_log(df)

        ast_resp = DeclareConstraintAST(
            article_id="Art. 2", template_name="Response", activation_activity="A", target_activity="B"
        )
        ok, msg = check_behavioral_profile_grounding(ast_resp, schema)
        self.assertTrue(ok, f"B->A->B satisfies Response(A,B), should not warn: {msg}")

    def test_1c_precedence_catches_b_only_traces_without_a(self):
        # 150 traces with ONLY B, plus 1 trace A -> B -> Sup_Prec(A, B) = 1/151 = 0.0066 <= 0.01
        df = _make_log([(150, ["B"]), (1, ["A", "B"])])
        schema = _schema_from_log(df)

        ast_prec = DeclareConstraintAST(
            article_id="Art. 3", template_name="Precedence", activation_activity="A", target_activity="B"
        )
        ok, msg = check_behavioral_profile_grounding(ast_prec, schema)
        self.assertFalse(ok)
        self.assertIn("Behavioral Precedence Conflict", msg)

    def test_1d_not_response_direct_conflict_and_timed_exemption(self):
        df = _make_log([(1050, ["A", "X", "B"])])
        schema = _schema_from_log(df)

        ast_nr = DeclareConstraintAST(
            article_id="Art. 4", template_name="Not Response", activation_activity="A", target_activity="B"
        )
        ok, msg = check_behavioral_profile_grounding(ast_nr, schema)
        self.assertFalse(ok)
        self.assertIn("Behavioral Not-Response Conflict", msg)

        # Timed Not Response(A, B, <= 1d) should NOT be statically flagged by untimed Sup_Resp
        ast_nr_timed = DeclareConstraintAST(
            article_id="Art. 4",
            template_name="Not Response",
            activation_activity="A",
            target_activity="B",
            time_min=0,
            time_max=1,
            time_unit="d",
        )
        ok_t, _ = check_behavioral_profile_grounding(ast_nr_timed, schema)
        self.assertTrue(ok_t)

    def test_1e_chain_rate_catches_rare_noisy_dfg_edge(self):
        # 1 direct A->B and 150 A->X->B: DFG(A,B) = 1 > 0, yet Sup_ChResp = 1/151 = 0.0066 <= 0.01
        df = _make_log([(1, ["A", "B"]), (150, ["A", "X", "B"])])
        schema = _schema_from_log(df)

        ast_cr = DeclareConstraintAST(
            article_id="Art. 5", template_name="Chain Response", activation_activity="A", target_activity="B"
        )
        ok_r, msg_r = check_behavioral_profile_grounding(ast_cr, schema)
        self.assertFalse(ok_r)
        self.assertIn("Behavioral Chain Response Conflict", msg_r)

        ast_cp = DeclareConstraintAST(
            article_id="Art. 5", template_name="Chain Precedence", activation_activity="A", target_activity="B"
        )
        ok_p, msg_p = check_behavioral_profile_grounding(ast_cp, schema)
        self.assertFalse(ok_p)
        self.assertIn("Behavioral Chain Precedence Conflict", msg_p)

    def test_1f_unordered_coexistence_and_not_coexistence(self):
        # Overlap trap: rare A (100 cases, all have B) vs universal B (15000 cases) -> P_co(A|B)=0.0067 <= 0.01
        df_asym = _make_log([(100, ["A", "B"]), (14900, ["B"])])
        schema_asym = _schema_from_log(df_asym)
        ast_co = DeclareConstraintAST(
            article_id="Art. 6", template_name="Co-Existence", activation_activity="A", target_activity="B"
        )
        ok_co, msg_co = check_behavioral_profile_grounding(ast_co, schema_asym)
        self.assertFalse(ok_co)
        self.assertIn("Behavioral Co-Existence Conflict", msg_co)

        # Unordered Not Co-Existence: 600 A->B and 600 B->A (order_ratio=0.50, yet P_co(B|A)=P_co(A|B)=1.0)
        df_unord = _make_log([(600, ["A", "B"]), (600, ["B", "A"])])
        schema_unord = _schema_from_log(df_unord)
        ast_nco = DeclareConstraintAST(
            article_id="Art. 6", template_name="Not Co-Existence", activation_activity="A", target_activity="B"
        )
        ok_nco, msg_nco = check_behavioral_profile_grounding(ast_nco, schema_unord)
        self.assertFalse(ok_nco)
        self.assertIn("Behavioral Lifecycle Contradiction", msg_nco)

    def test_1g_unary_boundary_and_min_support_gating(self):
        # 150 traces: A -> B -> B -> C (Init=A, End=C, B occurs twice every trace)
        df = _make_log([(150, ["A", "B", "B", "C"])])
        schema = _schema_from_log(df)

        ok_init_ok, _ = check_behavioral_profile_grounding(
            DeclareConstraintAST(article_id="Art. 7", template_name="Init", activation_activity="A"), schema
        )
        self.assertTrue(ok_init_ok)

        ok_init_bad, msg_i = check_behavioral_profile_grounding(
            DeclareConstraintAST(article_id="Art. 7", template_name="Init", activation_activity="C"), schema
        )
        self.assertFalse(ok_init_bad)
        self.assertIn("Behavioral Boundary Conflict", msg_i)

        ok_end_bad, msg_e = check_behavioral_profile_grounding(
            DeclareConstraintAST(article_id="Art. 7", template_name="End", activation_activity="A"), schema
        )
        self.assertFalse(ok_end_bad)
        self.assertIn("Behavioral Boundary Conflict", msg_e)

        ok_amo_bad, msg_a = check_behavioral_profile_grounding(
            DeclareConstraintAST(article_id="Art. 7", template_name="AtMostOne", activation_activity="B"), schema
        )
        self.assertFalse(ok_amo_bad)
        self.assertIn("Behavioral Cardinality Conflict", msg_a)

        # Low support (only 10 cases < min_support_occ=100): must NOT trigger false conflicts!
        df_small = _make_log([(10, ["B"])])
        schema_small = _schema_from_log(df_small)
        ok_small, _ = check_behavioral_profile_grounding(
            DeclareConstraintAST(article_id="Art. 7", template_name="Init", activation_activity="B"), schema_small
        )
        self.assertTrue(ok_small)

    def test_p0_4_zero_sentinel_exempt_in_numeric_guard(self):
        chunk = {
            "article_id": "Article 8(1)",
            "text": "Member States shall ensure that, before the conclusion of the credit agreement, the creditor assesses the consumer's creditworthiness on the basis of sufficient information.",
        }
        # Technical presence sentinel CreditScore > 0 must PASS Numeric Entity Guard
        ok_zero, _, _ = verify_generic_numeric_entities(
            {"activation_attr": "CreditScore", "activation_op": ">", "activation_val": 0}, chunk
        )
        self.assertTrue(ok_zero)

        # Hallucinated non-zero statutory threshold CreditScore > 650 must FAIL
        ok_hall, verdict_hall, _ = verify_generic_numeric_entities(
            {"activation_attr": "CreditScore", "activation_op": ">", "activation_val": 650}, chunk
        )
        self.assertFalse(ok_hall)
        self.assertEqual(verdict_hall, "THRESHOLD_MISMATCH")

    def test_p0_5_failed_max_retry_typed_as_repair_unresolved(self):
        case_df = _make_log([(1, ["A", "B"])])
        ast_obj = DeclareConstraintAST(
            article_id="Art. 8(1)", template_name="Precedence", activation_activity="A", target_activity="B"
        )
        res = evaluate_trace_safety_and_status(
            case_df,
            ast_obj,
            roundtrip_passed=False,
            roundtrip_msg="[FAILED_MAX_RETRY -> REPAIR_UNRESOLVED]: Exceeded max retries without verified convergence.",
        )
        self.assertEqual(res["label"], "BASELESS")
        self.assertEqual(res["reason_type"], ReasonType.REPAIR_UNRESOLVED.value)
        self.assertNotEqual(res["reason_type"], ReasonType.UNSUPPORTED_BY_DIRECTIVE_TEXT.value)

    def test_2_2_guarded_response_exempt_vs_guarded_precedence_monotonic(self):
        # 150 traces with B before A only (Sup_Resp(A,B)=0, Sup_Prec(A,B)=0)
        df = _make_log([(150, ["B", "A"])])
        schema = _schema_from_log(df)

        # Guarded Response(A[g], B): denominator narrows A -> A_g non-monotonically, so activity-level screen MUST abstain
        ast_resp_g = DeclareConstraintAST(
            article_id="Art. 8",
            template_name="Response",
            activation_activity="A",
            target_activity="B",
            activation_attr="case:ApplicationType",
            activation_op="==",
            activation_val="Limit raise",
        )
        ok_rg, _ = check_behavioral_profile_grounding(ast_resp_g, schema)
        self.assertTrue(ok_rg)

        # Guarded Precedence(A[g], B): monotonic Sup_Prec(A_g, B) <= Sup_Prec(A, B) <= 0.01, so screen IS sound!
        ast_prec_g = DeclareConstraintAST(
            article_id="Art. 8",
            template_name="Precedence",
            activation_activity="A",
            target_activity="B",
            activation_attr="CreditScore",
            activation_op=">",
            activation_val=0,
        )
        ok_pg, msg_pg = check_behavioral_profile_grounding(ast_prec_g, schema)
        self.assertFalse(ok_pg)
        self.assertIn("Behavioral Causal Inversion Violation", msg_pg)

    def test_2_5_occurrence_requires_min_case_support(self):
        # 5 traces repeating B 30 times each -> occ_b = 150 >= 100, BUT cases_b = 5 < 50 -> must NOT trigger!
        df = _make_log([(5, ["B"] * 30), (5, ["A"])])
        schema = _schema_from_log(df)
        ast_prec = DeclareConstraintAST(
            article_id="Art. 9", template_name="Precedence", activation_activity="A", target_activity="B"
        )
        ok, _ = check_behavioral_profile_grounding(ast_prec, schema)
        self.assertTrue(ok)

    def test_2_5_succession_checks_both_precedence_and_response(self):
        # 150 traces with A followed by B, plus 150 traces with only A -> Sup_Prec(A,B)=1.0, Sup_Resp(A,B)=0.5 (pass)
        # 150 traces with only A + 1 trace A->B -> Sup_Resp(A,B)=0.0066 <= 0.01 -> Succession must catch Response failure!
        df = _make_log([(150, ["A"]), (1, ["A", "B"])])
        schema = _schema_from_log(df)
        ast_succ = DeclareConstraintAST(
            article_id="Art. 10", template_name="Succession", activation_activity="A", target_activity="B"
        )
        ok, msg = check_behavioral_profile_grounding(ast_succ, schema)
        self.assertFalse(ok)
        self.assertIn("Behavioral Succession Conflict (Response)", msg)

    def test_3_numeric_guard_unit_compatibility_for_activation_val(self):
        # Clause mentions '14 calendar days' (temporal), NOT 'EUR 14' -> OfferedAmount >= 14 must be rejected!
        chunk_days = {
            "article_id": "Article 14(1)",
            "text": "The consumer shall have a period of 14 calendar days in which to withdraw from the credit agreement.",
        }
        ok_bad_unit, verdict_bad, msg_bad = verify_generic_numeric_entities(
            {"activation_attr": "OfferedAmount", "activation_op": ">=", "activation_val": 14}, chunk_days
        )
        self.assertFalse(ok_bad_unit)
        self.assertEqual(verdict_bad, "THRESHOLD_MISMATCH")
        self.assertIn("monetary", msg_bad.lower())

        # Clause mentions 'EUR 200' -> OfferedAmount >= 200 passes, while NumberOfTerms >= 200 is rejected!
        chunk_eur = {
            "article_id": "Article 2(2)",
            "text": "This Directive shall not apply to credit agreements involving a total amount of credit less than EUR 200.",
        }
        ok_eur_ok, _, _ = verify_generic_numeric_entities(
            {"activation_attr": "OfferedAmount", "activation_op": ">=", "activation_val": 200}, chunk_eur
        )
        self.assertTrue(ok_eur_ok)

        ok_terms_bad, verdict_terms, _ = verify_generic_numeric_entities(
            {"activation_attr": "NumberOfTerms", "activation_op": ">=", "activation_val": 200}, chunk_eur
        )
        self.assertFalse(ok_terms_bad)
        self.assertEqual(verdict_terms, "THRESHOLD_MISMATCH")

    def test_p0_4_at_most_one_guarded_exempt_vs_monotonic_unary_screens(self):
        # 150 traces: A -> B -> B -> C (B occurs twice in 100% of traces; C never starts; A never ends)
        df = _make_log([(150, ["A", "B", "B", "C"])])
        schema = _schema_from_log(df)

        # Guarded AtMostOne(B[g]): non-monotonic (2 raw B's may have only 1 satisfying g) -> MUST abstain!
        ast_amo_g = DeclareConstraintAST(
            article_id="Art. 11",
            template_name="AtMostOne",
            activation_activity="B",
            activation_attr="CreditScore",
            activation_op=">",
            activation_val=0,
        )
        ok_amo_g, _ = check_behavioral_profile_grounding(ast_amo_g, schema)
        self.assertTrue(ok_amo_g)

        # Guarded Init(C[g]): monotonic (init_rate(C_g) <= init_rate(C) = 0 <= 0.01) -> still screens soundly!
        ast_init_g = DeclareConstraintAST(
            article_id="Art. 11",
            template_name="Init",
            activation_activity="C",
            activation_attr="CreditScore",
            activation_op=">",
            activation_val=0,
        )
        ok_init_g, msg_ig = check_behavioral_profile_grounding(ast_init_g, schema)
        self.assertFalse(ok_init_g)
        self.assertIn("Behavioral Boundary Conflict", msg_ig)

    def test_p0_3_phi_decision_table_aligned_with_activation_role(self):
        base = datetime(2020, 1, 1, tzinfo=timezone.utc)
        ast_prec = DeclareConstraintAST(
            article_id="Article 8(1)",
            template_name="Precedence",
            activation_activity="O_Create Offer",
            target_activity="A_Pending",
            activation_attr="CreditScore",
            activation_op=">",
            activation_val=0,
        )
        # 1. Precedence(a[g], b) with NO activation b (even though a exists) -> LTLf vacuous ENTAILED (not BASELESS!)
        df_no_b = pd.DataFrame([
            {"case:concept:name": "C1", "concept:name": "O_Create Offer", "time:timestamp": base, "CreditScore": 720.0}
        ])
        res_no_b = evaluate_trace_safety_and_status(df_no_b, ast_prec, True, "ok")
        self.assertEqual(res_no_b["label"], "ENTAILED")

        # 2. Precedence(a[g], b) with b present, a present with CreditScore=0 (fails guard, non-null) -> CONTRADICTED
        df_fail_g = pd.DataFrame([
            {"case:concept:name": "C2", "concept:name": "O_Create Offer", "time:timestamp": base, "CreditScore": 0.0},
            {"case:concept:name": "C2", "concept:name": "A_Pending", "time:timestamp": base + timedelta(hours=1), "CreditScore": 0.0},
        ])
        res_fail_g = evaluate_trace_safety_and_status(df_fail_g, ast_prec, True, "ok")
        self.assertEqual(res_fail_g["label"], "CONTRADICTED")

        # 3. Precedence(a[g], b) with b present, a present with CreditScore=NaN (missing data) -> BASELESS[INSUFFICIENT_EVIDENCE]
        df_null_g = pd.DataFrame([
            {"case:concept:name": "C3", "concept:name": "O_Create Offer", "time:timestamp": base, "CreditScore": float("nan")},
            {"case:concept:name": "C3", "concept:name": "A_Pending", "time:timestamp": base + timedelta(hours=1), "CreditScore": float("nan")},
        ])
        res_null_g = evaluate_trace_safety_and_status(df_null_g, ast_prec, True, "ok")
        self.assertEqual(res_null_g["label"], "BASELESS")
        self.assertEqual(res_null_g["reason_type"], ReasonType.MISSING_LOG_EVIDENCE_PHI_VIOLATION.value)

        # 4. Forward-activation Response(a[g], b) with a absent -> epistemic abstention BASELESS[INAPPLICABLE_TRACE_NO_ACTIVATION]
        ast_resp = DeclareConstraintAST(
            article_id="Article 5(6)",
            template_name="Response",
            activation_activity="O_Sent (mail and online)",
            target_activity="W_Call after offers",
            activation_attr="OfferedAmount",
            activation_op=">",
            activation_val=0.0,
        )
        df_no_a = pd.DataFrame([
            {"case:concept:name": "C4", "concept:name": "A_Create Application", "time:timestamp": base, "OfferedAmount": 5000.0}
        ])
        res_no_a = evaluate_trace_safety_and_status(df_no_a, ast_resp, True, "ok")
        self.assertEqual(res_no_a["label"], "BASELESS")
        self.assertEqual(res_no_a["reason_type"], ReasonType.INAPPLICABLE_TRACE_NO_ACTIVATION.value)


if __name__ == "__main__":
    unittest.main()
