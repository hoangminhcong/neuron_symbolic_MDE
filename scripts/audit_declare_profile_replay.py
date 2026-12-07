"""Replay, Exclusion, and Sensitivity Audit for the Upgraded DECLARE-Faithful Behavioral Profile.
Verifies:
1. `data/processed/process_schema.json` contains `behavioral_profile.declare_profile`.
2. Zero-leakage exclusion audit on BPIC 2017 (excluding 150 HELDOUT_TEST or all 300 benchmark cases)
   across ALL DECLARE-faithful trigger sets (Precedence, Response, Chain, Not Precedence, Not Response,
   Responded Existence, Co-Existence, Not Co-Existence, Unary/Boundary).
3. Threshold sensitivity across tau in {0.005, 0.01, 0.02} and n_min in {50, 100, 500}.
4. Exact replay of all 30 rules (R01-R30) on 120B, 27B, 20B (using existing SHA-256 disk caches first
   to detect whether ANY rule changes behavior or encounters a cache miss under the upgraded triggers!).
"""

import json
import sys
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from src.evaluation.benchmark_builder import build_normative_rule_benchmark
from src.evaluation.experiment_runner import run_ablation_experiment
from src.evaluation.real_llm_client import RealLLMClient
from src.mde.constraint_ast import DeclareConstraintAST
from src.mde.deontic_mde_compiler import check_behavioral_profile_grounding
from src.preprocessing.extract_process_schema import compute_declare_behavioral_profile


def extract_trigger_sets(dp: dict, tau: float = 0.01, n_min: int = 100, n_case_occ: int = 50, n_prohib: int = 1000) -> dict:
    ps = dp["pair_stats"]
    us = dp["unary_stats"]
    N = dp["total_cases"]
    hi = 1.0 - tau
    return {
        "prec_conflict": sorted(k for k, v in ps.items() if v["occ_b"] >= n_min and v["cases_b"] >= n_case_occ and v["sup_prec"] <= tau),
        "resp_conflict": sorted(k for k, v in ps.items() if v["occ_a"] >= n_min and v["cases_a"] >= n_case_occ and v["sup_resp"] <= tau),
        "ch_prec_conflict": sorted(k for k, v in ps.items() if v["occ_b"] >= n_min and v["cases_b"] >= n_case_occ and v["sup_ch_prec"] <= tau),
        "ch_resp_conflict": sorted(k for k, v in ps.items() if v["occ_a"] >= n_min and v["cases_a"] >= n_case_occ and v["sup_ch_resp"] <= tau),
        "not_prec_conflict": sorted(k for k, v in ps.items() if v["occ_b"] >= n_prohib and v["cases_b"] >= n_case_occ and v["sup_prec"] >= hi),
        "not_resp_conflict": sorted(k for k, v in ps.items() if v["occ_a"] >= n_prohib and v["cases_a"] >= n_case_occ and v["sup_resp"] >= hi),
        "resp_ex_conflict": sorted(k for k, v in ps.items() if v["cases_a"] >= n_min and v["p_b_given_a"] <= tau),
        "co_ex_conflict": sorted(k for k, v in ps.items() if v["cases_a"] >= n_min and v["cases_b"] >= n_min and min(v["p_b_given_a"], v["p_a_given_b"]) <= tau),
        "not_co_ex_conflict": sorted(k for k, v in ps.items() if v["co_cases"] >= n_prohib and min(v["p_b_given_a"], v["p_a_given_b"]) >= hi),
        "init_conflict": sorted(a for a, v in us.items() if N >= n_min and v["init_rate"] <= tau),
        "end_conflict": sorted(a for a, v in us.items() if N >= n_min and v["end_rate"] <= tau),
        "amo_conflict": sorted(a for a, v in us.items() if v["cases"] >= n_min and v["at_most_one_rate"] <= tau),
    }


def main():
    schema = json.loads((PROJECT_ROOT / "data/processed/process_schema.json").read_text(encoding="utf-8"))
    dp_full = schema["behavioral_profile"]["declare_profile"]
    print(f"Loaded declare_profile: N={dp_full['total_cases']}, unary={len(dp_full['unary_stats'])}, pairs={len(dp_full['pair_stats'])}")

    # 1. Exclusion Audit on completed traces (excluding 150 HELDOUT_TEST cases & all 300 benchmark cases)
    df_events = pd.read_parquet(PROJECT_ROOT / "data/interim/bpic2017_events.parquet")
    terminal_acts = {"A_Pending", "A_Cancelled", "A_Denied"}
    completed_ids = set(df_events.loc[df_events["concept:name"].isin(terminal_acts), "case:concept:name"].unique())
    df_events = df_events[df_events["case:concept:name"].isin(completed_ids)].copy()
    chunks = {c["article_id"]: c for c in json.loads((PROJECT_ROOT / "data/processed/directive_chunks.json").read_text(encoding="utf-8"))}
    nr = build_normative_rule_benchmark(chunks, split="all")
    rules_by_id = {r["rule_id"]: r for r in nr}
    items = json.loads((PROJECT_ROOT / "data/processed/benchmark_items.json").read_text(encoding="utf-8"))

    def _cid(it):
        return str(it["events"][0]["case:concept:name"])

    ho_cids = {_cid(it) for it in items if rules_by_id[it["rule_id"]]["dataset_split"] == "heldout_test"}
    all_cids = {_cid(it) for it in items}

    ts_full = extract_trigger_sets(dp_full)
    excl_report = {}
    for label, excl_set in [("exclude_heldout_150", ho_cids), ("exclude_all_300", all_cids)]:
        df_sub = df_events[~df_events["case:concept:name"].isin(excl_set)]
        dp_sub = compute_declare_behavioral_profile(df_sub)
        ts_sub = extract_trigger_sets(dp_sub)
        diffs = {}
        for k in ts_full:
            s1, s2 = set(ts_full[k]), set(ts_sub[k])
            if s1 != s2:
                diffs[k] = {"added": sorted(s2 - s1), "removed": sorted(s1 - s2)}
        excl_report[label] = {
            "remaining_cases": dp_sub["total_cases"],
            "total_trigger_diffs": sum(len(v["added"]) + len(v["removed"]) for v in diffs.values()),
            "diffs_by_template": diffs,
        }
        print(f"Exclusion [{label}]: remaining={dp_sub['total_cases']}, diffs={excl_report[label]['total_trigger_diffs']}")

    # 2. Threshold Sensitivity Grid
    sens_grid = {}
    for tau in (0.005, 0.01, 0.02):
        sens_grid[str(tau)] = {}
        for n_min in (50, 100, 500):
            ts = extract_trigger_sets(dp_full, tau=tau, n_min=n_min)
            sens_grid[str(tau)][str(n_min)] = {k: len(v) for k, v in ts.items()}
    print("\nSensitivity counts (tau=0.01, n_min=100):", sens_grid["0.01"]["100"])
    print("Sensitivity counts (tau=0.005, n_min=100):", sens_grid["0.005"]["100"])
    print("Sensitivity counts (tau=0.02, n_min=100):", sens_grid["0.02"]["100"])

    # 3. Replay ALL 30 rules across 120B, 27B, 20B (strictly cache-only first to detect ANY change!)
    converted_items = []
    for it in items:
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

    replay_summary = {}
    for mname, cache_fn, orig_traj_fn in [
        ("openai/gpt-oss-120b", "real_llm_cache.json", "results/real_llm_trajectories.json"),
        ("qwen/qwen3.8-27b", "real_llm_cache.json", "results/qwen3_8_27b_trajectories.json"),
        ("openai/gpt-oss-20b", "real_llm_cache.json", "results/gpt_oss_20b_trajectories.json"),
    ]:
        llm = RealLLMClient(model_name=mname, cache_file=str(PROJECT_ROOT / cache_fn))
        misses = []
        def _make_cache_only(client_obj, miss_list):
            def _fn(msgs, temperature=0.0, json_schema=None, response_mode="json"):
                ck = client_obj._make_key(msgs, temperature, response_mode=response_mode, json_schema=json_schema)
                if ck not in client_obj.cache:
                    miss_list.append(msgs[-1]["content"][:120])
                    return "{}" if response_mode == "json" else ""
                return client_obj.cache[ck]
            return _fn
        llm._call_groq_with_cache = _make_cache_only(llm, misses)

        # Also check every originally accepted final AST against upgraded check_behavioral_profile_grounding
        orig_trajs = json.loads((PROJECT_ROOT / orig_traj_fn).read_text(encoding="utf-8"))
        newly_flagged_final = []
        for rid, tr in sorted(orig_trajs.items()):
            if tr.get("roundtrip_ok") and tr.get("final_ast"):
                ast_obj = DeclareConstraintAST(**tr["final_ast"])
                ok_bp, bp_msg = check_behavioral_profile_grounding(ast_obj, schema)
                if not ok_bp:
                    newly_flagged_final.append({"rule_id": rid, "ast": tr["final_ast"], "warning": bp_msg})

        r_all = run_ablation_experiment(
            converted_items, df_events, schema, llm_client=llm,
            enable_l1_l2=True, enable_self_correction=True, enable_l3_roundtrip=True,
            max_retry=5, evaluate_explanations=False, behavioral_mode="advisory",
        )
        r_ho = run_ablation_experiment(
            ho_items, df_events, schema, llm_client=llm,
            enable_l1_l2=True, enable_self_correction=True, enable_l3_roundtrip=True,
            max_retry=5, evaluate_explanations=False, behavioral_mode="advisory",
        )
        replay_summary[mname] = {
            "cache_misses": len(misses),
            "cache_miss_samples": misses[:5],
            "newly_flagged_final_asts": newly_flagged_final,
            "all_300": {k: r_all[k] for k in ("Executable_Rate (%)", "Raw_Log_Executable_Rate (%)", "Strict_Accuracy (%)", "Macro_F1", "Normative_Eq_Rate (%)", "Trap_Detection_Rate (%)", "Trace_Safety_Trap_Accuracy (%)")},
            "heldout_150": {k: r_ho[k] for k in ("Executable_Rate (%)", "Raw_Log_Executable_Rate (%)", "Strict_Accuracy (%)", "Macro_F1", "Normative_Eq_Rate (%)", "Trap_Detection_Rate (%)", "Trace_Safety_Trap_Accuracy (%)")},
        }
        print(f"\nReplay [{mname}]: cache_misses={len(misses)}, newly_flagged_final={len(newly_flagged_final)}")
        print(f"  ALL 300: {replay_summary[mname]['all_300']}")
        print(f"  HO  150: {replay_summary[mname]['heldout_150']}")
        if newly_flagged_final:
            for nf in newly_flagged_final:
                print(f"  [NEWLY FLAGGED FINAL] {nf['rule_id']}: {nf['warning']}")
        if misses:
            for ms in misses[:3]:
                print(f"  [CACHE MISS] {ms}")

    out_path = PROJECT_ROOT / "results/declare_faithful_profile_audit.json"
    out_path.write_text(
        json.dumps(
            {
                "declare_profile_summary": {
                    "total_cases": dp_full["total_cases"],
                    "min_support_occ": dp_full["min_support_occ"],
                    "min_support_prohibition": dp_full["min_support_prohibition"],
                    "unary_activities": len(dp_full["unary_stats"]),
                    "ordered_pairs": len(dp_full["pair_stats"]),
                },
                "exclusion_audit": excl_report,
                "sensitivity_grid": sens_grid,
                "replay_advisory_3_models": replay_summary,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nSaved audit report to {out_path}")


if __name__ == "__main__":
    main()
