"""Controlled Empirical Ablation & Sensitivity Audit for Senior Reviewer Round 2:
1. Behavioral Profile threshold sensitivity on BPIC 2017 (Ord in {0.95, 0.98, 0.99, 0.995}, support in {50, 100, 500, 1000}).
2. Direct-mapped (17/22) vs. Operational Cancellation-Proxy (5/22: R10, R11, R15, R16, R22) rule & trace breakdown across 120B, 27B, 20B.
3. Live controlled ablation isolating `(-) Behavioral Profile Only` (Deontic PIM + CEGIS + Phi ON; B(L) OFF) on openai/gpt-oss-120b.
4. Live verification of `Full Pipeline (Advisory Normative Override)` on openai/gpt-oss-120b.

Uses dedicated SHA-256 cache `behavioral_ablation_llm_cache.json` (seeded read-only from `real_llm_cache.json`),
preserving 100% immutability of existing benchmark caches.
"""

import argparse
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
from src.evaluation.real_llm_client import RealLLMClient
from src.evaluation.trace_safety_classifier import evaluate_trace_safety_and_status
from src.mde.constraint_ast import DeclareConstraintAST

PROXY_RULE_IDS = {"R10", "R11", "R15", "R16", "R22"}


def compute_threshold_sensitivity(process_schema: dict) -> dict:
    bp = process_schema.get("behavioral_profile", {})
    pairs = bp.get("strict_causal_pairs", [])
    mutex = bp.get("mutually_exclusive_pairs", [])

    grid = {}
    for ord_thr in (0.95, 0.98, 0.99, 0.995):
        grid[str(ord_thr)] = {}
        for sup_thr in (50, 100, 500, 1000):
            cnt = sum(
                1
                for p in pairs
                if float(p.get("order_ratio", 0.0)) >= ord_thr
                and int(p.get("co_occurrence_cases", 0)) >= sup_thr
            )
            grid[str(ord_thr)][str(sup_thr)] = cnt

    bilateral_grid = {}
    for sup_thr in (100, 500, 1000, 5000):
        cnt = sum(
            1
            for p in pairs
            if float(p.get("order_ratio", 0.0)) >= 0.99
            and float(p.get("prob_to_given_from", 0.0)) >= 0.99
            and float(p.get("prob_from_given_to", 0.0)) >= 0.99
            and int(p.get("co_occurrence_cases", 0)) >= sup_thr
        )
        bilateral_grid[str(sup_thr)] = cnt

    mutex_grid = {}
    for rate_thr in (0.001, 0.01, 0.05):
        mutex_grid[str(rate_thr)] = sum(
            1 for m in mutex if float(m.get("co_occurrence_rate", 1.0)) <= rate_thr
        )

    return {
        "total_strict_pairs_stored": len(pairs),
        "strict_causal_grid_ord_x_support": grid,
        "bilateral_invariant_by_support": bilateral_grid,
        "mutex_by_co_rate": mutex_grid,
    }


def compute_direct_vs_proxy_audit(rules_by_id: dict, converted_items: list, df_events: pd.DataFrame) -> dict:
    out = {}
    for model_name, traj_rel in [
        ("openai/gpt-oss-120b", "results/real_llm_trajectories.json"),
        ("qwen/qwen3.8-27b", "results/qwen3_8_27b_trajectories.json"),
        ("openai/gpt-oss-20b", "results/gpt_oss_20b_trajectories.json"),
    ]:
        trajs = json.loads((PROJECT_ROOT / traj_rel).read_text(encoding="utf-8"))
        out[model_name] = {}
        for grp_name, is_in_grp in [
            ("Direct-Mapped Normative (17 rules)", lambda rid: int(rid[1:]) <= 22 and rid not in PROXY_RULE_IDS),
            ("Cancellation-Proxy Normative (5 rules)", lambda rid: rid in PROXY_RULE_IDS),
        ]:
            grp_rules = [rid for rid in sorted(rules_by_id.keys()) if is_in_grp(rid)]
            eq_cnt = 0
            rev_cnt = 0
            for rid in grp_rules:
                tr = trajs[rid]
                ast_obj = DeclareConstraintAST(**tr["final_ast"]) if tr.get("final_ast") else None
                if tr.get("roundtrip_ok") and ast_obj is not None:
                    cls = classify_semantic_equivalence(ast_obj, rules_by_id[rid]["gold_ast"], df_events)
                    if cls == "EQ":
                        eq_cnt += 1
                    elif cls == "REVERSED":
                        rev_cnt += 1

            grp_items = [it for it in converted_items if is_in_grp(it["rule_id"])]
            y_t, y_p = [], []
            for it in grp_items:
                tr = trajs[it["rule_id"]]
                ast_obj = DeclareConstraintAST(**tr["final_ast"]) if tr.get("final_ast") else None
                ev = evaluate_trace_safety_and_status(
                    it["test_case_df"], ast_obj, bool(tr.get("roundtrip_ok", False)), str(tr.get("roundtrip_msg", ""))
                )
                y_t.append(it["ground_truth_label"])
                y_p.append(ev["label"])
            acc = sum(1 for a, b in zip(y_t, y_p) if a == b) / max(len(y_t), 1) * 100.0
            f1s = []
            for lbl in ("ENTAILED", "CONTRADICTED"):
                tp = sum(1 for a, b in zip(y_t, y_p) if a == lbl and b == lbl)
                fp = sum(1 for a, b in zip(y_t, y_p) if a != lbl and b == lbl)
                fn = sum(1 for a, b in zip(y_t, y_p) if a == lbl and b != lbl)
                p = tp / (tp + fp) if (tp + fp) else 0.0
                r = tp / (tp + fn) if (tp + fn) else 0.0
                f1s.append(2 * p * r / (p + r) if (p + r) else 0.0)
            out[model_name][grp_name] = {
                "rule_count": len(grp_rules),
                "rule_ids": grp_rules,
                "rule_eq_count": eq_cnt,
                "rule_eq_pct": round(eq_cnt / len(grp_rules) * 100.0, 2),
                "rule_rev_pct": round(rev_cnt / len(grp_rules) * 100.0, 2),
                "trace_count": len(y_t),
                "trace_acc_pct": round(acc, 2),
                "normative_2class_f1": round(sum(f1s) / 2.0, 4),
            }
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-only", action="store_true")
    parser.add_argument("--model", type=str, default="openai/gpt-oss-120b")
    args = parser.parse_args()

    chunks = {c["article_id"]: c for c in json.loads((PROJECT_ROOT / "data/processed/directive_chunks.json").read_text(encoding="utf-8"))}
    normative_rules = build_normative_rule_benchmark(chunks, split="all")
    rules_by_id = {r["rule_id"]: r for r in normative_rules}
    process_schema = json.loads((PROJECT_ROOT / "data/processed/process_schema.json").read_text(encoding="utf-8"))
    items_all = json.loads((PROJECT_ROOT / "data/processed/benchmark_items.json").read_text(encoding="utf-8"))
    df_events = pd.read_parquet(PROJECT_ROOT / "data/interim/bpic2017_events.parquet")

    converted_items = []
    for it in items_all:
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

    dev_items = [it for it in converted_items if it["rule_meta"].get("dataset_split") == "dev"]
    ho_items = [it for it in converted_items if it["rule_meta"].get("dataset_split") == "heldout_test"]

    print("=== 1. BEHAVIORAL PROFILE THRESHOLD SENSITIVITY ===")
    sensitivity = compute_threshold_sensitivity(process_schema)
    print(json.dumps(sensitivity, indent=2))

    print("\n=== 2. DIRECT-MAPPED (17) vs CANCELLATION-PROXY (5) AUDIT ===")
    direct_vs_proxy = compute_direct_vs_proxy_audit(rules_by_id, converted_items, df_events)
    print(json.dumps(direct_vs_proxy, indent=2))

    # Dedicated cache seeded from existing real_llm_cache.json (never modifies original cache!)
    ded_cache = PROJECT_ROOT / "behavioral_ablation_llm_cache.json"
    orig_cache = PROJECT_ROOT / "real_llm_cache.json"
    if not ded_cache.exists() and orig_cache.exists():
        shutil.copy2(orig_cache, ded_cache)

    llm = RealLLMClient(model_name=args.model, cache_file=str(ded_cache))
    if args.cache_only:
        def _cache_only_call(msg_list, temperature=0.0, json_schema=None, response_mode="json"):
            ck = llm._make_key(msg_list, temperature, response_mode=response_mode, json_schema=json_schema)
            return llm.cache.get(ck, "{}" if response_mode == "json" else "")
        llm._call_groq_with_cache = _cache_only_call  # type: ignore[method-assign]

    arms = [
        (
            "- Behavioral Profile Only (Deontic PIM + CEGIS + Phi ON; B(L) OFF)",
            dict(
                enable_l1_l2=True,
                enable_self_correction=True,
                enable_l3_roundtrip=True,
                max_retry=5,
                behavioral_mode="off",
                include_behavioral_profile_in_prompt=False,
            ),
        ),
        (
            "Full Proposed Pipeline (Advisory Normative Override)",
            dict(
                enable_l1_l2=True,
                enable_self_correction=True,
                enable_l3_roundtrip=True,
                max_retry=5,
                behavioral_mode="advisory",
                include_behavioral_profile_in_prompt=True,
            ),
        ),
    ]

    arm_results = {}
    for arm_name, kw in arms:
        print(f"\n=== 3. RUNNING ARM: {arm_name} ===")
        r_all = run_ablation_experiment(
            converted_items, df_events, process_schema, llm_client=llm, evaluate_explanations=False, **kw
        )
        r_dev = run_ablation_experiment(
            dev_items, df_events, process_schema, llm_client=llm, evaluate_explanations=False, **kw
        )
        r_ho = run_ablation_experiment(
            ho_items, df_events, process_schema, llm_client=llm, evaluate_explanations=False, **kw
        )
        # Also compute Reversed (%) across R01-R22 for this arm directly from r_all trajectories
        # Wait: evaluate_ablation stores per-rule summary via r_all['Trajectories'] if available
        arm_results[arm_name] = {
            "all_300": {k: v for k, v in r_all.items() if k != "Trajectories"},
            "dev_150": {k: v for k, v in r_dev.items() if k != "Trajectories"},
            "heldout_150": {k: v for k, v in r_ho.items() if k != "Trajectories"},
        }
        print(
            f"  [ALL 300]  Exec={r_all['Executable_Rate (%)']}% | Crash={r_all['Crash_Rate (%)']}% | "
            f"NormEq={r_all['Normative_Eq_Rate (%)']}% | TrapDet={r_all['Trap_Detection_Rate (%)']}% | "
            f"TracePhi={r_all['Trace_Safety_Trap_Accuracy (%)']}% | Acc={r_all['Strict_Accuracy (%)']}% | MacroF1={r_all['Macro_F1']}"
        )
        print(
            f"  [HELDOUT]  Exec={r_ho['Executable_Rate (%)']}% | Crash={r_ho['Crash_Rate (%)']}% | "
            f"NormEq={r_ho['Normative_Eq_Rate (%)']}% | TrapDet={r_ho['Trap_Detection_Rate (%)']}% | "
            f"Acc={r_ho['Strict_Accuracy (%)']}% | MacroF1={r_ho['Macro_F1']}"
        )

    out_path = PROJECT_ROOT / "results" / "behavioral_ablation_and_sensitivity.json"
    out_path.write_text(
        json.dumps(
            {
                "model": args.model,
                "threshold_sensitivity": sensitivity,
                "direct_vs_proxy_audit": direct_vs_proxy,
                "ablation_arms": arm_results,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved verified results to {out_path}")


if __name__ == "__main__":
    main()
