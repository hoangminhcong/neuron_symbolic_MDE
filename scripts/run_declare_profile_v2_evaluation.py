"""Run targeted live evaluation of the upgraded DECLARE-Faithful Behavioral Profile (`declare_profile`)
across openai/gpt-oss-120b, qwen/qwen3.8-27b, and openai/gpt-oss-20b using a dedicated SHA-256 cache
`declare_profile_v2_llm_cache.json` (seeded read-only from `real_llm_cache.json`).

Only rules whose upgraded DECLARE-faithful advisory triggers differ from legacy triggers make live API calls
(120B: R26; 27B: R26; 20B: R03 & R26); all other rules hit the seeded cache identically.
"""

import functools
import json
import shutil
import sys
from pathlib import Path
import pandas as pd

print = functools.partial(print, flush=True)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.evaluation.benchmark_builder import build_normative_rule_benchmark
from src.evaluation.experiment_runner import (
    classify_semantic_equivalence,
    evaluate_rq1_complexity_tiers,
    run_ablation_experiment,
)
from src.evaluation.grounded_auditor import generate_accountable_explanation
from src.evaluation.justification_tree import build_justification_tree
from src.evaluation.real_llm_client import RealLLMClient
from src.evaluation.trace_safety_classifier import evaluate_trace_safety_and_status
from src.mde.constraint_ast import DeclareConstraintAST

PROXY_RULE_IDS = {"R10", "R11", "R15", "R16", "R22"}


def compute_3way_evidence_breakdown(items, rules_by_id, trajs, df_events, llm_client):
    c_cit = c_verd = c_proof = c_joint = 0
    by_cls = {}
    for it in items:
        rid = it["rule_id"]
        rm = rules_by_id[rid]
        gt = it["ground_truth_label"]
        tr = trajs[rid]
        ast_obj = DeclareConstraintAST(**tr["final_ast"]) if tr.get("final_ast") else None
        ev = evaluate_trace_safety_and_status(
            it["test_case_df"], ast_obj, bool(tr.get("roundtrip_ok")), str(tr.get("roundtrip_msg", ""))
        )
        j_tree = build_justification_tree(ev, ast_obj, rm["retrieved_chunk"])
        rep = generate_accountable_explanation(j_tree, llm_client)
        cit_ok = bool(rep["is_citation_verified"])
        verd_ok = (ev["label"] == gt)
        if gt in ("ENTAILED", "CONTRADICTED"):
            proof_ok = (
                classify_semantic_equivalence(ast_obj, rm["gold_ast"], df_events) == "EQ"
                if (tr.get("roundtrip_ok") and ast_obj is not None)
                else False
            )
        else:
            exp_t = rm.get("trap_type", "")
            act_t = ev.get("reason_type", "")
            if exp_t in ("MISSING_LOG_EVIDENCE_PHI_VIOLATION", "INAPPLICABLE_TRACE_NO_ACTIVATION"):
                proof_ok = (act_t == exp_t)
            else:
                proof_ok = act_t in (
                    "UNSUPPORTED_BY_DIRECTIVE_TEXT",
                    "OUT_OF_DIRECTIVE_SCOPE",
                    "UNSUPPORTED_NUMERIC_HALLUCINATION",
                    "REPAIR_UNRESOLVED",
                )
        joint_ok = cit_ok and verd_ok and proof_ok
        c_cit += int(cit_ok)
        c_verd += int(verd_ok)
        c_proof += int(proof_ok)
        c_joint += int(joint_ok)
        by_cls.setdefault(gt, [0, 0, 0, 0, 0])
        by_cls[gt][0] += int(cit_ok)
        by_cls[gt][1] += int(verd_ok)
        by_cls[gt][2] += int(proof_ok)
        by_cls[gt][3] += int(joint_ok)
        by_cls[gt][4] += 1

    n = len(items)
    return {
        "overall": {
            "n": n,
            "posthoc_grounding_pct": round(c_cit / n * 100.0, 2),
            "verdict_match_pct": round(c_verd / n * 100.0, 2),
            "symbolic_proof_pct": round(c_proof / n * 100.0, 2),
            "joint_3way_pct": round(c_joint / n * 100.0, 2),
            "counts": {"grounding": c_cit, "verdict": c_verd, "proof": c_proof, "joint": c_joint},
        },
        "by_class": {
            k: {
                "n": tot,
                "posthoc_grounding_pct": round(a / tot * 100.0, 2),
                "verdict_match_pct": round(b / tot * 100.0, 2),
                "symbolic_proof_pct": round(c / tot * 100.0, 2),
                "joint_3way_pct": round(j / tot * 100.0, 2),
            }
            for k, (a, b, c, j, tot) in by_cls.items()
        },
    }


def compute_origin_split_metrics(items, rules_by_id, trajs):
    def _eval_subset(sub):
        yt, yp = [], []
        for it in sub:
            tr = trajs[it["rule_id"]]
            ast_obj = DeclareConstraintAST(**tr["final_ast"]) if tr.get("final_ast") else None
            ev = evaluate_trace_safety_and_status(
                it["test_case_df"], ast_obj, bool(tr.get("roundtrip_ok")), str(tr.get("roundtrip_msg", ""))
            )
            yt.append(it["ground_truth_label"])
            yp.append(ev["label"])
        acc = sum(1 for a, b in zip(yt, yp) if a == b) / max(len(yt), 1) * 100.0
        ps, rs, f1s = [], [], []
        for lbl in ("ENTAILED", "CONTRADICTED", "BASELESS"):
            tp = sum(1 for a, b in zip(yt, yp) if a == lbl and b == lbl)
            fp = sum(1 for a, b in zip(yt, yp) if a != lbl and b == lbl)
            fn = sum(1 for a, b in zip(yt, yp) if a == lbl and b != lbl)
            p = tp / (tp + fp) if (tp + fp) else 0.0
            r = tp / (tp + fn) if (tp + fn) else 0.0
            ps.append(p)
            rs.append(r)
            f1s.append(2 * p * r / (p + r) if (p + r) else 0.0)
        return {
            "n": len(sub),
            "acc": round(acc, 2),
            "macro_p": round(sum(ps) / 3.0, 4),
            "macro_r": round(sum(rs) / 3.0, 4),
            "macro_f1": round(sum(f1s) / 3.0, 4),
        }

    is_real = lambda it: str(it.get("trace_origin", "")).startswith("BPIC2017_REAL")
    ho = [it for it in items if rules_by_id[it["rule_id"]]["dataset_split"] == "heldout_test"]
    return {
        "Real Unaltered BPIC 2017 (All)": _eval_subset([it for it in items if is_real(it)]),
        "Controlled Fault-Injected (All)": _eval_subset([it for it in items if not is_real(it)]),
        "HELDOUT Real Unaltered": _eval_subset([it for it in ho if is_real(it)]),
        "HELDOUT Fault-Injected": _eval_subset([it for it in ho if not is_real(it)]),
    }


def main():
    schema = json.loads((PROJECT_ROOT / "data/processed/process_schema.json").read_text(encoding="utf-8"))
    chunks = {c["article_id"]: c for c in json.loads((PROJECT_ROOT / "data/processed/directive_chunks.json").read_text(encoding="utf-8"))}
    nr = build_normative_rule_benchmark(chunks, split="all")
    rules_by_id = {r["rule_id"]: r for r in nr}
    df_events = pd.read_parquet(PROJECT_ROOT / "data/interim/bpic2017_events.parquet")
    items_raw = json.loads((PROJECT_ROOT / "data/processed/benchmark_items.json").read_text(encoding="utf-8"))

    converted_items = []
    for it in items_raw:
        rid = it["rule_id"]
        rm = rules_by_id[rid]
        cdf = pd.DataFrame(it["events"])
        cdf["time:timestamp"] = pd.to_datetime(cdf["time:timestamp"], format="ISO8601")
        converted_items.append({
            "benchmark_id": it["benchmark_id"],
            "rule_id": rid,
            "ground_truth_label": it["ground_truth_label"],
            "trace_origin": it["trace_origin"],
            "retrieved_chunk": rm["retrieved_chunk"],
            "rule_meta": rm,
            "test_case_df": cdf,
        })
    ho_items = [it for it in converted_items if it["rule_meta"]["dataset_split"] == "heldout_test"]

    v2_cache = PROJECT_ROOT / "declare_profile_v2_llm_cache.json"
    orig_cache = PROJECT_ROOT / "real_llm_cache.json"
    if not v2_cache.exists() and orig_cache.exists():
        shutil.copy2(orig_cache, v2_cache)

    out = {"models": {}}
    for mname in ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"):
        print(f"\n================ LIVE V2 EVALUATION: {mname} ================")
        llm = RealLLMClient(model_name=mname, cache_file=str(v2_cache))
        try:
            r_all = run_ablation_experiment(
                converted_items, df_events, schema, llm_client=llm,
                enable_l1_l2=True, enable_self_correction=True, enable_l3_roundtrip=True,
                max_retry=5, evaluate_explanations=(mname == "openai/gpt-oss-120b"),
                behavioral_mode="advisory",
            )
            r_ho = run_ablation_experiment(
                ho_items, df_events, schema, llm_client=llm,
                enable_l1_l2=True, enable_self_correction=True, enable_l3_roundtrip=True,
                max_retry=5, evaluate_explanations=False,
                behavioral_mode="advisory",
            )
        except Exception as exc:
            print(f"  [ERROR on {mname}]: {exc}")
            out["models"][mname] = {"error": str(exc)}
            continue

        # Also evaluate (-) Repair Loop (1-round) on 120B with upgraded declare_profile
        r_norep_all = r_norep_ho = None
        if mname == "openai/gpt-oss-120b":
            print("  Running 120B (-) Repair Loop (1-round) with upgraded declare_profile...")
            r_norep_all = run_ablation_experiment(
                converted_items, df_events, schema, llm_client=llm,
                enable_l1_l2=True, enable_self_correction=False, enable_l3_roundtrip=True,
                max_retry=1, evaluate_explanations=False, behavioral_mode="advisory",
            )
            r_norep_ho = run_ablation_experiment(
                ho_items, df_events, schema, llm_client=llm,
                enable_l1_l2=True, enable_self_correction=False, enable_l3_roundtrip=True,
                max_retry=1, evaluate_explanations=False, behavioral_mode="advisory",
            )

        # Build compact trajectory map from r_all['Trajectories']? Note r_all['Trajectories'] stores rule_id -> trajectory list
        # Re-run single-rule lookup from cache (0 API calls) to get final_ast + roundtrip_ok + roundtrip_msg per rule
        from src.evaluation.real_llm_client import run_single_rule_with_real_llm
        full_trajs = {}
        for r in nr:
            full_trajs[r["rule_id"]] = run_single_rule_with_real_llm(
                r, r["retrieved_chunk"], schema, llm,
                max_retry=5, enable_l1_l2=True, enable_l3_roundtrip=True, behavioral_mode="advisory",
            )

        ev_breakdown = None
        if mname == "openai/gpt-oss-120b":
            ev_breakdown = compute_3way_evidence_breakdown(converted_items, rules_by_id, full_trajs, df_events, llm)

        origin_split = compute_origin_split_metrics(converted_items, rules_by_id, full_trajs)

        # Compute RQ1 rule-level metrics on R01-R22 and HELDOUT 11 normative rules
        norm_22 = [r for r in nr if not r.get("is_trap")]
        norm_ho_11 = [r for r in norm_22 if r["dataset_split"] == "heldout_test"]
        rq1_22 = evaluate_rq1_complexity_tiers(norm_22, df_events, schema, enable_self_correction=True, llm_client=llm)
        rq1_ho11 = evaluate_rq1_complexity_tiers(norm_ho_11, df_events, schema, enable_self_correction=True, llm_client=llm)

        model_entry = {
            "full_all_300": {k: v for k, v in r_all.items() if k != "Trajectories"},
            "full_heldout_150": {k: v for k, v in r_ho.items() if k != "Trajectories"},
            "rq1_all_22": rq1_22,
            "rq1_heldout_11": rq1_ho11,
            "origin_split": origin_split,
            "r26_trajectory": full_trajs["R26"],
            "r03_trajectory": full_trajs["R03"],
        }
        if r_norep_all is not None:
            model_entry["no_repair_all_300"] = {k: v for k, v in r_norep_all.items() if k != "Trajectories"}
            model_entry["no_repair_heldout_150"] = {k: v for k, v in r_norep_ho.items() if k != "Trajectories"}
        if ev_breakdown is not None:
            model_entry["evidence_3way_breakdown"] = ev_breakdown

        out["models"][mname] = model_entry
        print(f"  [{mname} FULL ALL300]: Exec={r_all['Executable_Rate (%)']}% RawExec={r_all['Raw_Log_Executable_Rate (%)']}% Acc={r_all['Strict_Accuracy (%)']}% F1={r_all['Macro_F1']} Trap={r_all['Trap_Detection_Rate (%)']}%")
        print(f"  [{mname} FULL HO150 ]: HO_NEq={r_ho['Normative_Eq_Rate (%)']}% HO_Acc={r_ho['Strict_Accuracy (%)']}% HO_F1={r_ho['Macro_F1']} Trap={r_ho['Trap_Detection_Rate (%)']}%")
        print(f"  [{mname} R26 final  ]: roundtrip_ok={full_trajs['R26']['roundtrip_ok']} rounds={full_trajs['R26']['rounds_needed']} msg={str(full_trajs['R26']['roundtrip_msg'])[:100]}")
        if ev_breakdown:
            print(f"  [{mname} 3-WAY EVID ]: {ev_breakdown['overall']}")

    out_path = PROJECT_ROOT / "results/declare_profile_v2_evaluation.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved complete live V2 evaluation to {out_path}")


if __name__ == "__main__":
    main()
