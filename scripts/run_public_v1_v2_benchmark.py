"""
External Validation Benchmark: van der Aa et al. (CAiSE 2019) V1 (80 sentences) & V2 (45 sentences)
as officially evaluated in Text2Declare (Park, Kofferath & Cho — Decision Support Systems, 2026).

Methodological fairness & strict zero leakage:
- Uses the EXACT SAME 11-template open-vocabulary Deontic PIM Compiler and Direct AST baseline
  as `run_public_text2declare_benchmark.py` (NO artificial restriction to 4 templates, matching
  Park et al. DSS 2026 whose model was trained on all 11 templates).
- Selects 11 clean few-shot examples (1 per template) solely from `van_der_aa_2019/training_data.csv`
  and programmatically asserts 0 overlap with `test_set_V1.csv` U `test_set_V2.csv`.
- Evaluates verbatim with official `constraint_evaluator.py` (alpha=2 & alpha=4).
- Uses a separate disk cache (`text2declare_v1_v2_llm_cache.json`).
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from scripts.run_public_text2declare_benchmark import (
    AST_TO_T2D_TEMPLATE,
    T2D_TO_AST_TEMPLATE,
    InstrumentedLLMWrapper,
    ast_to_t2d_string,
    evaluate_predictions,
    load_official_evaluator,
    load_t2d_csv,
    parse_t2d_constraint,
    run_oracle_ceiling_check,
    run_single_t2d_deontic,
    run_single_t2d_direct_ast,
    select_clean_few_shots,
)
from src.mde.constraint_ast import DeclareConstraintAST, validate_declare_ast
from src.evaluation.real_llm_client import RealLLMClient

VAA_DIR = PROJECT_ROOT / "datasets" / "public_benchmarks" / "text2declare" / "van_der_aa_2019"

# Published Template Accuracy (%) of van der Aa et al. (CAiSE 2019) rule-based NLP baseline
# as reported in Park, Kofferath & Cho (Decision Support Systems, 2026 — External Validation V1 & V2)
PUBLISHED_VAN_DER_AA_2019 = {
    "V1": {"template_accuracy_pct": 53.8, "note": "Published in Park et al. (DSS 2026) — Rule-based NLP (van der Aa et al., CAiSE 2019)"},
    "V2": {"template_accuracy_pct": 82.2, "note": "Published in Park et al. (DSS 2026) — Rule-based NLP (van der Aa et al., CAiSE 2019)"},
}


def load_results_csv_flexible(path: Path) -> Dict[str, str]:
    """Read official results_V1.csv (comma-delimited) or results_V2.csv (semicolon-delimited)."""
    pred_map: Dict[str, str] = {}
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        if len(header) == 1 and ";" in header[0]:
            for row in reader:
                if not row:
                    continue
                joined = ",".join(row).strip().strip('"').strip()
                if ";" in joined:
                    s, c = joined.split(";", 1)
                    pred_map[s.strip().strip('"').strip()] = c.strip().strip('"').strip()
        else:
            for row in reader:
                if len(row) >= 2:
                    s = row[0].strip().strip('"').strip()
                    c = row[1].strip().strip('"').strip()
                    pred_map[s] = c
    return pred_map


def run_single_t2d_direct_ast_with_permission_hint(
    sentence: str,
    few_shots: List[Tuple[str, str]],
    llm: InstrumentedLLMWrapper,
) -> str:
    """Controlled ablation on V2: Direct AST One-Shot with explicit deontic permission hint (no Deontic PIM compiler)."""
    examples_block = "\n".join(
        f'- Sentence: "{s}"\n  JSON: {json.dumps({"article_id": "T2D", "template_name": T2D_TO_AST_TEMPLATE[parse_t2d_constraint(c)[0]], "activation_activity": parse_t2d_constraint(c)[1], "target_activity": parse_t2d_constraint(c)[2]})}'
        for s, c in few_shots
    )
    allowed_tpls = list(AST_TO_T2D_TEMPLATE.keys())
    messages = [
        {
            "role": "system",
            "content": (
                "You are a declarative process modeling translator. Extract exactly ONE DECLARE constraint "
                "from the given English sentence as a JSON object with keys: "
                "article_id (set to 'T2D'), template_name, activation_activity, target_activity (null for unary templates).\n"
                f"Allowed template_name values (11 templates): {allowed_tpls}\n"
                "Rules:\n"
                "- Format activity names as concise CamelCase VerbNoun phrases (e.g., ReviewOrder, ProcessPayment).\n"
                "- Unary templates (target_activity=null): Existence (at least once), AtMostOne (at most once / 0 or 1), Init (first activity), End (last activity).\n"
                "- Binary templates (require target_activity): Response (A followed by B), Precedence (A before B), Chain Response (B immediately after A), Chain Precedence (A immediately before B), Responded Existence (if A then B anywhere), Co-Existence (A and B both or neither), Not Co-Existence (A and B mutually exclusive).\n"
                "- Deontic Permission Rule: Discretionary/conditional rights ('may', 'can', 'can only after A', 'is admitted after A') map to Precedence(A, B) — NOT Response(A, B) or Responded Existence(A, B), because A enables B without forcing B to occur.\n"
                f"Examples:\n{examples_block}\n"
                "Return strictly valid JSON only."
            ),
        },
        {
            "role": "user",
            "content": f'Sentence: "{sentence}"\nReturn the DECLARE constraint JSON.',
        },
    ]
    raw = llm.chat_json(messages, temperature=0.0)
    ok, res = validate_declare_ast(raw)
    if not ok or not isinstance(res, DeclareConstraintAST):
        return ""
    return ast_to_t2d_string(res.model_dump())


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Text2Declare External Validation V1 & V2 (van der Aa 2019).")
    parser.add_argument("--oracle-check", action="store_true", help="Only verify official baselines and oracle ceiling (0 API calls).")
    parser.add_argument("--model", type=str, default="openai/gpt-oss-120b", help="LLM model name.")
    parser.add_argument("--cache-only", action="store_true", help="Replay strictly from disk cache.")
    parser.add_argument("--skip-counterfactual", action="store_true", help="Skip Counterfactual Probing arm.")
    args = parser.parse_args()

    ev_ns = load_official_evaluator()
    v1_rows = load_t2d_csv(VAA_DIR / "test_set_V1.csv")
    v2_rows = load_t2d_csv(VAA_DIR / "test_set_V2.csv")
    train_rows = load_t2d_csv(VAA_DIR / "training_data.csv")

    combined_test = v1_rows + v2_rows
    few_shots = select_clean_few_shots(train_rows, combined_test)

    print("=" * 92)
    print(f"EXTERNAL VALIDATION V1 ({len(v1_rows)}) & V2 ({len(v2_rows)}) | Model: {args.model} | 11-Template Open-Vocab")
    print("=" * 92)

    splits: Dict[str, Tuple[List[Tuple[str, str]], Path]] = {
        "V1": (v1_rows, VAA_DIR / "results_V1.csv"),
        "V2": (v2_rows, VAA_DIR / "results_V2.csv"),
    }

    summary: Dict[str, Any] = {
        "benchmark": "External Validation V1 (80) & V2 (45) — van der Aa et al. (CAiSE 2019) & Park et al. (DSS 2026)",
        "model": args.model,
        "splits": {},
    }

    for split_name, (rows, res_path) in splits.items():
        official_pred = load_results_csv_flexible(res_path)
        off_m = evaluate_predictions(rows, official_pred, ev_ns)
        ora_m = run_oracle_ceiling_check(rows, ev_ns)
        vaa_pct = PUBLISHED_VAN_DER_AA_2019[split_name]["template_accuracy_pct"]
        print(
            f"[{split_name}] van der Aa et al. (CAiSE 2019, Published)         | TplAcc={vaa_pct:6.2f}%"
        )
        print(
            f"[{split_name}] Park et al. Fine-tuned Gemma-7b (DSS 2026)        | TplAcc={off_m['template_accuracy_pct']:6.2f}% | "
            f"F1(a=2)={off_m['f1_a2']:.4f} | F1(a=4)={off_m['f1_a4']:.4f} | Rev={off_m['reversed_direction_pct']:.2f}%"
        )
        print(
            f"[{split_name}] Oracle Ceiling (Open-Vocab Deontic PIM)           | Compiled={ora_m['compiled_ok']}/{ora_m['samples']} | "
            f"TplAcc={ora_m['template_accuracy_pct']:6.2f}% | F1(a=2)={ora_m['f1_a2']:.4f}"
        )
        summary["splits"][split_name] = {
            "num_sentences": len(rows),
            "van_der_aa_2019_published": PUBLISHED_VAN_DER_AA_2019[split_name],
            "park_dss_2026_finetuned_gemma7b": off_m,
            "oracle_ceiling": ora_m,
            "evaluated_systems": {},
        }

    if args.oracle_check:
        return

    base_llm = RealLLMClient(model_name=args.model, cache_file="text2declare_v1_v2_llm_cache.json")
    if args.cache_only:
        def _cache_only_call(msg_list, temperature=0.0, json_schema=None, response_mode="json"):
            ck = base_llm._make_key(msg_list, temperature, response_mode=response_mode, json_schema=json_schema)
            return base_llm.cache.get(ck, "{}")
        base_llm._call_groq_with_cache = _cache_only_call  # type: ignore[method-assign]

    llm = InstrumentedLLMWrapper(base_llm)

    configs: List[Tuple[str, str]] = [
        (f"Direct AST One-Shot ({args.model})", "direct"),
        (f"Deontic PIM Compiler ({args.model}, Zero-FT)", "deontic"),
    ]
    if not args.skip_counterfactual:
        configs.append((f"Deontic PIM + Counterfactual Probing ({args.model}, Zero-FT)", "deontic_cf"))

    for split_name, (rows, _) in splits.items():
        print(f"\n==================== RUNNING SPLIT {split_name} ({len(rows)} sentences) ====================")
        split_configs = list(configs)
        if split_name == "V2":
            split_configs.insert(1, (f"Direct AST + Permission Hint ({args.model}, Control)", "direct_perm_hint"))
        for label, mode in split_configs:
            print(f"\n--- [{split_name}] {label} ---")
            llm.reset_counters()
            pred_map: Dict[str, str] = {}
            t0 = time.perf_counter()
            for idx, (sent, _) in enumerate(rows, 1):
                if mode == "direct":
                    pred = run_single_t2d_direct_ast(sent, few_shots, llm)
                elif mode == "direct_perm_hint":
                    pred = run_single_t2d_direct_ast_with_permission_hint(sent, few_shots, llm)
                elif mode == "deontic":
                    pred = run_single_t2d_deontic(sent, few_shots, llm, enable_counterfactual=False)
                else:
                    pred = run_single_t2d_deontic(sent, few_shots, llm, enable_counterfactual=True, max_retry=3)
                pred_map[sent] = pred
                if idx % 20 == 0 or idx == len(rows):
                    print(f"  [{split_name}] {idx}/{len(rows)} | Calls={llm.calls} | Elapsed={time.perf_counter()-t0:.1f}s", flush=True)

            m = evaluate_predictions(rows, pred_map, ev_ns)
            n = len(rows)
            m["avg_llm_calls"] = round(llm.calls / n, 2)
            m["avg_est_tokens"] = round((llm.prompt_chars + llm.completion_chars) / (4.0 * n), 1)
            m["avg_latency_sec"] = round(llm.elapsed_sec / n, 3)
            summary["splits"][split_name]["evaluated_systems"][label] = m
            print(
                f"  => [{split_name}] TplAcc={m['template_accuracy_pct']}% | F1(a=2)={m['f1_a2']} | "
                f"F1(a=4)={m['f1_a4']} | Rev={m['reversed_direction_pct']}% | "
                f"AvgCalls={m['avg_llm_calls']} | EstTok={m['avg_est_tokens']}"
            )

    out_json = PROJECT_ROOT / "results" / "public_v1_v2_benchmark.json"
    out_md = PROJECT_ROOT / "results" / "public_v1_v2_benchmark.md"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Kết quả Kiểm chứng Ngoại vi `V1` (80 câu) & `V2` (45 câu): Đối sánh 3 Thế hệ Nghiên cứu",
        "",
        "- **Tập dữ liệu chính thức**: `gyunamister/text2declare/data/external_validation/baseline_declare_extraction_van_der_Aa_2019/` (`test_set_V1.csv`: 80 câu đa miền; `test_set_V2.csv`: 45 câu gốc của *van der Aa et al., CAiSE 2019*).",
        "- **Công bằng phương pháp**: Sử dụng nguyên bộ lược đồ mở 11 mẫu DECLARE (không thu hẹp về 4 mẫu) và 11 ví dụ few-shot sạch rút từ `training_data.csv` (0 trùng lặp `V1 ∪ V2`), tương đương với Fine-tuned Gemma-7b của *Park et al. (DSS 2026)*.",
        "- **Hàm chấm chính thức**: `constraint_evaluator.py` nguyên bản (`α = 2` & `α = 4`).",
        "",
        "## Bảng Đối sánh Trực tiếp 3 Thế hệ Nghiên cứu trên `V1` (80 câu) & `V2` (45 câu)",
        "",
        "| Tập | Phương pháp / Công trình | Cần Fine-tune GPU? | Đúng Mẫu (%) ↑ | **F1 (α=2)** ↑ | F1 (α=4) ↑ | Đảo chiều (%) ↓ | Avg Calls | Avg Est. Tokens |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for split_name in ("V1", "V2"):
        sp = summary["splits"][split_name]
        vaa_pct = sp["van_der_aa_2019_published"]["template_accuracy_pct"]
        pm = sp["park_dss_2026_finetuned_gemma7b"]
        lines.append(
            f"| **{split_name}** | van der Aa et al. *(CAiSE 2019 — Rule-based NLP)* | Không | {vaa_pct}% | — | — | — | — | — |"
        )
        lines.append(
            f"| **{split_name}** | Park et al. *(DSS 2026 — Fine-tuned Gemma-7b, 849 mẫu)* | Có (GPU ≥16GB) | {pm['template_accuracy_pct']}% | **{pm['f1_a2']:.4f}** | {pm['f1_a4']:.4f} | {pm['reversed_direction_pct']}% | — | — |"
        )
        for lbl, m in sp["evaluated_systems"].items():
            lines.append(
                f"| **{split_name}** | **{lbl}** | **Không (0h GPU)** | **{m['template_accuracy_pct']}%** | **{m['f1_a2']:.4f}** | {m['f1_a4']:.4f} | **{m['reversed_direction_pct']}%** | {m['avg_llm_calls']} | {m['avg_est_tokens']} |"
            )

    lines.append("")
    lines.append("## Độ đúng mẫu theo từng Template (Per-Template Accuracy %)")
    lines.append("")
    for split_name in ("V1", "V2"):
        sp = summary["splits"][split_name]
        tpls = sorted(sp["oracle_ceiling"]["per_template_accuracy_pct"].keys())
        lines.append(f"### Tập {split_name} ({sp['num_sentences']} câu)")
        lines.append("| Hệ thống | " + " | ".join(tpls) + " |")
        lines.append("| :--- | " + " | ".join([":---:"] * len(tpls)) + " |")
        pm = sp["park_dss_2026_finetuned_gemma7b"]
        lines.append("| Park et al. Fine-tuned Gemma-7b (DSS 2026) | " + " | ".join(f"{pm['per_template_accuracy_pct'].get(t, 0.0)}%" for t in tpls) + " |")
        for lbl, m in sp["evaluated_systems"].items():
            lines.append(f"| {lbl} | " + " | ".join(f"{m['per_template_accuracy_pct'].get(t, 0.0)}%" for t in tpls) + " |")
        lines.append("")

    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved V1/V2 results to {out_json} and {out_md}")


if __name__ == "__main__":
    main()
