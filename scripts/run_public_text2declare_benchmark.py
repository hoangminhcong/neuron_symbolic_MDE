"""
External Public Benchmark Evaluation: Text2Declare (Park, Kofferath & Cho — Decision Support Systems, 2026).
Evaluates our open-vocabulary Deontic PIM Compiler & Generic Counterfactual Probing on the official
170-sentence Text2Declare test set (`test_data.csv`, 11 DECLARE templates) using the authors' exact
official `constraint_evaluator.py` scoring logic (alpha=2 & alpha=4).

Strictly zero test leakage:
- All 11 in-context few-shot examples (1 per template) are selected solely from `training_data.csv`
  and programmatically asserted to have 0 overlap with `test_data.csv`.
- Any unparseable/empty output is explicitly recorded as "" so missing answers are penalized as 0.
- Separate disk cache (`text2declare_llm_cache.json`) preserves BPIC 2017 caches untouched.
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from src.mde.constraint_ast import DeclareConstraintAST, extract_json_payload, validate_declare_ast
from src.mde.deontic_mde_compiler import (
    build_constrained_deontic_schema,
    validate_and_compile_deontic_or_ast,
)
from src.symbolic.counterfactual_prober import verify_via_counterfactual_probing
from src.evaluation.real_llm_client import RealLLMClient

DATA_DIR = PROJECT_ROOT / "datasets" / "public_benchmarks" / "text2declare"

AST_TO_T2D_TEMPLATE = {
    "Existence": "AtLeastOne",
    "AtMostOne": "AtMostOne",
    "Init": "Init",
    "End": "End",
    "Response": "Response",
    "Precedence": "Precedence",
    "Chain Response": "ChainResponse",
    "Chain Precedence": "ChainPrecedence",
    "Responded Existence": "RespondedExistence",
    "Co-Existence": "CoExistence",
    "Not Co-Existence": "NotCoExistence",
}

T2D_TO_DEONTIC = {
    "AtLeastOne": ("OBLIGATION", "UNARY_CONDITION"),
    "AtMostOne": ("OBLIGATION", "AT_MOST_ONCE"),
    "Init": ("OBLIGATION", "INIT_FIRST"),
    "End": ("OBLIGATION", "END_LAST"),
    "Response": ("OBLIGATION", "MANDATORY_RESPONSE"),
    "Precedence": ("OBLIGATION", "PREREQUISITE_BEFORE"),
    "ChainResponse": ("OBLIGATION", "IMMEDIATE_RESPONSE"),
    "ChainPrecedence": ("OBLIGATION", "IMMEDIATE_PREREQUISITE"),
    "RespondedExistence": ("OBLIGATION", "RESPONDED_EXISTENCE"),
    "CoExistence": ("OBLIGATION", "CO_EXISTENCE"),
    "NotCoExistence": ("PROHIBITION", "MUTUAL_EXCLUSION"),
}

T2D_TO_AST_TEMPLATE = {v: k for k, v in AST_TO_T2D_TEMPLATE.items()}


def load_official_evaluator():
    """Load `calculate_correctness` and `compute_overall_accuracy` verbatim from official constraint_evaluator.py."""
    ev_path = DATA_DIR / "constraint_evaluator.py"
    src = ev_path.read_text(encoding="utf-8")
    cutoff = src.index("# Paths to CSV files")
    ns: Dict[str, Any] = {}
    exec(compile(src[:cutoff], str(ev_path), "exec"), ns)
    return ns


def load_t2d_csv(path: Path) -> List[Tuple[str, str]]:
    """Read official Text2Declare CSV (strips outer triple-double-quotes cleanly)."""
    rows: List[Tuple[str, str]] = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=",")
        next(reader)  # skip header
        for row in reader:
            if len(row) >= 2:
                sent = row[0].strip().strip('"').strip()
                cons = row[1].strip().strip('"').strip()
                rows.append((sent, cons))
    return rows


def parse_t2d_constraint(constraint_str: str) -> Tuple[str, str, Optional[str]]:
    """Parse `Template(ActA)` or `Template(ActA, ActB)`."""
    s = constraint_str.strip().strip('"').strip()
    m = re.match(r"^([A-Za-z0-9_\- ]+)\(([^)]*)\)$", s)
    if not m:
        return "", "", None
    tpl = m.group(1).strip()
    args = [a.strip() for a in m.group(2).split(",") if a.strip()]
    if len(args) == 1:
        return tpl, args[0], None
    if len(args) >= 2:
        return tpl, args[0], args[1]
    return tpl, "", None


def to_camel_case(name: str) -> str:
    """Ensure clean CamelCase activity identifier matching Text2Declare convention."""
    cleaned = re.sub(r"[^A-Za-z0-9\s]", "", str(name or "").strip())
    if not cleaned:
        return ""
    if " " not in cleaned:
        return cleaned[0].upper() + cleaned[1:]
    return "".join(w[0].upper() + w[1:] for w in cleaned.split() if w)


def ast_to_t2d_string(ast_dict: Dict[str, Any]) -> str:
    """Convert compiled DeclareConstraintAST dict to official Text2Declare string format."""
    tpl = AST_TO_T2D_TEMPLATE.get(str(ast_dict.get("template_name", "")), "")
    if not tpl:
        return ""
    act_a = to_camel_case(str(ast_dict.get("activation_activity") or ""))
    act_b_raw = ast_dict.get("target_activity")
    act_b = to_camel_case(str(act_b_raw)) if act_b_raw else None
    if not act_a:
        return ""
    if tpl in ("AtLeastOne", "AtMostOne", "Init", "End"):
        return f"{tpl}({act_a})"
    if not act_b:
        return ""
    return f"{tpl}({act_a}, {act_b})"


def evaluate_predictions(
    gt_rows: List[Tuple[str, str]],
    pred_map: Dict[str, str],
    ev_ns: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Score predictions with verbatim official `constraint_evaluator.py` for alpha=2 and alpha=4.
    Missing sentences are explicitly filled with "" so they are strictly penalized as 0.
    """
    gt_dict = {s: c for s, c in gt_rows}
    found_dict = {s: pred_map.get(s, "") for s, _ in gt_rows}

    scores_a2 = ev_ns["calculate_correctness"](gt_dict, found_dict, 2)
    p2, r2, f1_2 = ev_ns["compute_overall_accuracy"](scores_a2)
    n_samples = ev_ns["no_of_samples"]
    tpl_errors = ev_ns["template_errors"]
    tpl_acc = (1.0 - (tpl_errors / n_samples)) * 100.0 if n_samples else 0.0

    scores_a4 = ev_ns["calculate_correctness"](gt_dict, found_dict, 4)
    p4, r4, f1_4 = ev_ns["compute_overall_accuracy"](scores_a4)

    # Extra diagnostic: reversed direction rate & per-template accuracy
    reversed_count = 0
    binary_total = 0
    per_tpl_total: Counter = Counter()
    per_tpl_correct: Counter = Counter()
    for s, gt_c in gt_rows:
        gt_tpl, gt_a, gt_b = parse_t2d_constraint(gt_c)
        pr_c = found_dict.get(s, "")
        pr_tpl, pr_a, pr_b = parse_t2d_constraint(pr_c) if pr_c else ("", "", None)
        per_tpl_total[gt_tpl] += 1
        if pr_tpl == gt_tpl:
            per_tpl_correct[gt_tpl] += 1
        if gt_b is not None:
            binary_total += 1
            is_dir_flip = (
                (gt_tpl == "Precedence" and pr_tpl == "Response")
                or (gt_tpl == "Response" and pr_tpl == "Precedence")
                or (gt_tpl == "ChainPrecedence" and pr_tpl == "ChainResponse")
                or (gt_tpl == "ChainResponse" and pr_tpl == "ChainPrecedence")
                or (pr_tpl == gt_tpl and pr_a == gt_b and pr_b == gt_a)
            )
            if is_dir_flip:
                reversed_count += 1

    per_tpl_acc = {
        tpl: round(per_tpl_correct[tpl] / per_tpl_total[tpl] * 100.0, 2)
        for tpl in sorted(per_tpl_total)
    }

    return {
        "samples": n_samples,
        "template_errors": tpl_errors,
        "template_accuracy_pct": round(tpl_acc, 2),
        "precision_a2": round(p2, 4),
        "recall_a2": round(r2, 4),
        "f1_a2": round(f1_2, 4),
        "precision_a4": round(p4, 4),
        "recall_a4": round(r4, 4),
        "f1_a4": round(f1_4, 4),
        "reversed_direction_pct": round(reversed_count / max(binary_total, 1) * 100.0, 2),
        "empty_predictions": sum(1 for v in found_dict.values() if not v),
        "per_template_accuracy_pct": per_tpl_acc,
    }


def select_clean_few_shots(
    train_rows: List[Tuple[str, str]],
    test_rows: List[Tuple[str, str]],
) -> List[Tuple[str, str]]:
    """Select exactly 1 clean example per template from training_data.csv (strictly disjoint from test_data.csv)."""
    test_sents = {s for s, _ in test_rows}
    selected: Dict[str, Tuple[str, str]] = {}
    for s, c in train_rows:
        if s in test_sents:
            continue
        tpl, a, b = parse_t2d_constraint(c)
        if tpl in T2D_TO_DEONTIC and tpl not in selected:
            selected[tpl] = (s, c)
        if len(selected) == len(T2D_TO_DEONTIC):
            break
    assert len(selected) == 11, f"Expected 11 clean templates, got {list(selected.keys())}"
    assert all(s not in test_sents for s, _ in selected.values()), "Leakage detected in few-shot examples!"
    order = [
        "AtLeastOne", "AtMostOne", "Init", "End",
        "Response", "Precedence", "ChainResponse", "ChainPrecedence",
        "RespondedExistence", "CoExistence", "NotCoExistence",
    ]
    return [selected[k] for k in order]


def run_oracle_ceiling_check(test_rows: List[Tuple[str, str]], ev_ns: Dict[str, Any]) -> Dict[str, Any]:
    """Verify 100% architectural ceiling of open-vocab extended Deontic PIM compiler on all 170 sentences."""
    pred_map: Dict[str, str] = {}
    compiled_ok = 0
    for sent, gt_c in test_rows:
        tpl, act_a, act_b = parse_t2d_constraint(gt_c)
        mod, rel = T2D_TO_DEONTIC[tpl]
        frame = {
            "article_id": "T2D",
            "deontic_modality": mod,
            "temporal_relation": rel,
            "anchor_activity": act_a,
            "consequent_activity": act_b,
            "unsupported_by_text": False,
        }
        ok, res = validate_and_compile_deontic_or_ast(
            frame,
            process_schema=None,
            open_vocab=True,
            extended_templates=True,
        )
        if ok and isinstance(res, dict):
            compiled_ok += 1
            pred_map[sent] = ast_to_t2d_string(res)
        else:
            pred_map[sent] = ""
    metrics = evaluate_predictions(test_rows, pred_map, ev_ns)
    metrics["compiled_ok"] = compiled_ok
    return metrics


class InstrumentedLLMWrapper:
    """Wraps RealLLMClient to track exact LLM call count, estimated tokens, and wall-clock latency."""

    def __init__(self, base_client: RealLLMClient) -> None:
        self.base = base_client
        self.calls = 0
        self.prompt_chars = 0
        self.completion_chars = 0
        self.elapsed_sec = 0.0

    def reset_counters(self) -> None:
        self.calls = 0
        self.prompt_chars = 0
        self.completion_chars = 0
        self.elapsed_sec = 0.0

    def chat_json(
        self,
        messages: Any,
        temperature: float = 0.0,
        json_schema: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> str:
        t0 = time.perf_counter()
        self.calls += 1
        self.prompt_chars += len(json.dumps(messages, ensure_ascii=False))
        res = self.base.chat_json(messages, temperature=temperature, json_schema=json_schema)
        self.elapsed_sec += time.perf_counter() - t0
        self.completion_chars += len(str(res))
        return res


def run_single_t2d_direct_ast(
    sentence: str,
    few_shots: List[Tuple[str, str]],
    llm: InstrumentedLLMWrapper,
) -> str:
    """Same-model baseline: Direct One-Shot AST extraction (no Deontic PIM, no Counterfactual Probing)."""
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


def run_single_t2d_deontic(
    sentence: str,
    few_shots: List[Tuple[str, str]],
    llm: InstrumentedLLMWrapper,
    enable_counterfactual: bool = False,
    max_retry: int = 3,
) -> str:
    """Open-vocab Deontic PIM Compiler (+ optional Generic Counterfactual Probing & self-correction)."""
    deontic_schema_cls = build_constrained_deontic_schema(
        process_schema=None, open_vocab=True, extended_templates=True
    )
    deontic_json_schema = deontic_schema_cls.model_json_schema()

    examples_lines = []
    for s, c in few_shots:
        tpl, a, b = parse_t2d_constraint(c)
        mod, rel = T2D_TO_DEONTIC[tpl]
        ex_obj = {
            "article_id": "T2D",
            "deontic_modality": mod,
            "temporal_relation": rel,
            "anchor_activity": a,
            "consequent_activity": b,
            "attribute_guard": None,
            "guard_operator": None,
            "guard_threshold": None,
            "deadline_days": None,
            "unsupported_by_text": False,
        }
        examples_lines.append(f'- Sentence: "{s}"\n  JSON: {json.dumps(ex_obj)}')
    examples_block = "\n".join(examples_lines)

    messages: List[Dict[str, str]] = [
        {
            "role": "system",
            "content": (
                "You are a Deontic Model-Driven Engineering (MDE) compliance extractor for declarative process models.\n"
                "Extract a single structured DeonticNormativeFrame JSON object from the English process constraint sentence.\n"
                "Required JSON keys: article_id ('T2D'), deontic_modality, temporal_relation, anchor_activity, "
                "consequent_activity (null for unary), attribute_guard (null), guard_operator (null), "
                "guard_threshold (null), deadline_days (null), unsupported_by_text (false).\n"
                "DEONTIC EXTRACTION RULES:\n"
                "1. Activity Naming: Use concise CamelCase VerbNoun phrases faithful to the sentence (e.g., ReviewAssignment, ProcessPayment, CreateClaim).\n"
                "2. deontic_modality:\n"
                "   - 'OBLIGATION': Mandatory requirement, ordering, or occurrence bound ('must', 'should', 'needs to', 'required', 'starts by', 'ends with').\n"
                "   - 'PROHIBITION': Mutual exclusion / forbidden co-occurrence ('may not', 'cannot both', 'mutually exclusive', 'incompatible').\n"
                "   - 'PERMISSION_RIGHT': Discretionary/conditional right ('may', 'can only after') — automatically compiles MANDATORY_RESPONSE to Precedence.\n"
                "3. temporal_relation (11 canonical relations):\n"
                "   - Unary (consequent_activity=null): 'UNARY_CONDITION' (at least once), 'AT_MOST_ONCE' (at most once / 0 or 1 times), 'INIT_FIRST' (starts with / first activity), 'END_LAST' (ends with / final activity).\n"
                "   - Binary (requires consequent_activity):\n"
                "     * 'PREREQUISITE_BEFORE' (Precedence: A must occur BEFORE B; e.g. 'Before B, A must occur').\n"
                "     * 'IMMEDIATE_PREREQUISITE' (ChainPrecedence: A must occur RIGHT/IMMEDIATELY BEFORE B).\n"
                "     * 'MANDATORY_RESPONSE' (Response: Whenever A occurs, B must eventually follow AFTER A).\n"
                "     * 'IMMEDIATE_RESPONSE' (ChainResponse: B must occur RIGHT/IMMEDIATELY AFTER A).\n"
                "     * 'RESPONDED_EXISTENCE' (one-way order-free: If A occurs, B must also occur somewhere in the process, before or after — NO temporal sequence required).\n"
                "     * 'CO_EXISTENCE' (two-way symmetric order-free: A and B always occur together / correspond mutually / either both or neither, in any order).\n"
                "     * 'MUTUAL_EXCLUSION' (NotCoExistence: A and B cannot both occur in the same process instance).\n"
                f"Reference Examples (from training split):\n{examples_block}\n"
                "Return strictly valid JSON only."
            ),
        },
        {
            "role": "user",
            "content": f'Process Constraint Sentence: "{sentence}"\nReturn the DeonticNormativeFrame as a valid JSON object.',
        },
    ]

    effective_retries = max_retry if enable_counterfactual else 2
    last_t2d = ""

    for attempt in range(1, effective_retries + 1):
        raw = llm.chat_json(messages, temperature=0.0, json_schema=deontic_json_schema)
        ok_comp, compiled = validate_and_compile_deontic_or_ast(
            raw,
            process_schema=None,
            open_vocab=True,
            extended_templates=True,
        )
        if not ok_comp or not isinstance(compiled, dict):
            if attempt == effective_retries:
                return last_t2d
            messages.append({"role": "assistant", "content": str(raw)})
            messages.append(
                {
                    "role": "user",
                    "content": f"Compiler validation failed: {compiled}. Please output a valid DeonticNormativeFrame JSON.",
                }
            )
            continue

        last_t2d = ast_to_t2d_string(compiled)

        if not enable_counterfactual:
            return last_t2d

        ok_cf, cf_msg = verify_via_counterfactual_probing(
            compiled,
            retrieved_chunk={"article_id": "T2D", "text": sentence},
            llm_client=llm,
            process_schema=None,
            domain="generic",
        )
        if ok_cf:
            return last_t2d

        if attempt == effective_retries:
            return last_t2d

        messages.append({"role": "assistant", "content": str(raw)})
        messages.append(
            {
                "role": "user",
                "content": (
                    f"Counterfactual semantic probe flagged an issue: {cf_msg}\n"
                    "Please revise the DeonticNormativeFrame JSON to accurately match the sentence."
                ),
            }
        )

    return last_t2d


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Text2Declare (DSS 2026) public benchmark.")
    parser.add_argument("--oracle-check", action="store_true", help="Only run official baseline verification + oracle ceiling check (0 API calls).")
    parser.add_argument("--model", type=str, default="openai/gpt-oss-120b", help="LLM model name.")
    parser.add_argument("--limit", type=int, default=0, help="Optional limit on number of test sentences (0 = all 170).")
    parser.add_argument("--cache-only", action="store_true", help="Replay strictly from disk cache.")
    parser.add_argument("--skip-counterfactual", action="store_true", help="Skip the Counterfactual Probing arm.")
    args = parser.parse_args()

    ev_ns = load_official_evaluator()
    test_rows = load_t2d_csv(DATA_DIR / "test_data.csv")
    train_rows = load_t2d_csv(DATA_DIR / "training_data.csv")
    if args.limit > 0:
        test_rows = test_rows[: args.limit]

    print("=" * 90)
    print(f"TEXT2DECLARE (DSS 2026) PUBLIC BENCHMARK | Sentences: {len(test_rows)} | Model: {args.model}")
    print("=" * 90)

    # 1. Verify official published baselines from repo CSVs
    official_baselines: Dict[str, Dict[str, Any]] = {}
    for label, fname in [
        ("Few-Shot (Gemma-7b, DSS 2026)", "results_test_data_few_shot.csv"),
        ("Few-Shot CoT (Gemma-7b-it, DSS 2026)", "results_test_data_few_shot_cot.csv"),
        ("Fine-tuned LLM (Gemma-7b, DSS 2026 — Supervised)", "results_test_data_LLM.csv"),
    ]:
        rows_b = load_t2d_csv(DATA_DIR / fname)
        pred_b = {s: c for s, c in rows_b}
        m = evaluate_predictions(test_rows, pred_b, ev_ns)
        official_baselines[label] = m
        print(
            f"[Official Baseline] {label:52s} | TplAcc={m['template_accuracy_pct']:6.2f}% | "
            f"F1(a=2)={m['f1_a2']:.4f} | F1(a=4)={m['f1_a4']:.4f} | Rev={m['reversed_direction_pct']:.2f}%"
        )

    # 2. Oracle Ceiling Check
    oracle_m = run_oracle_ceiling_check(test_rows, ev_ns)
    print(
        f"[Oracle Ceiling]    {'Open-Vocab Deontic PIM Compiler (170/170)':52s} | "
        f"Compiled={oracle_m['compiled_ok']}/{oracle_m['samples']} | "
        f"TplAcc={oracle_m['template_accuracy_pct']:6.2f}% | F1(a=2)={oracle_m['f1_a2']:.4f}"
    )

    if args.oracle_check:
        return

    few_shots = select_clean_few_shots(train_rows, test_rows)
    base_llm = RealLLMClient(model_name=args.model, cache_file="text2declare_llm_cache.json")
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

    run_results: Dict[str, Dict[str, Any]] = {}
    all_preds: Dict[str, Dict[str, str]] = {}

    for label, mode in configs:
        print(f"\n--- Running: {label} ({len(test_rows)} sentences) ---")
        llm.reset_counters()
        pred_map: Dict[str, str] = {}
        t_start = time.perf_counter()
        for idx, (sent, _) in enumerate(test_rows, 1):
            if mode == "direct":
                pred = run_single_t2d_direct_ast(sent, few_shots, llm)
            elif mode == "deontic":
                pred = run_single_t2d_deontic(sent, few_shots, llm, enable_counterfactual=False)
            else:
                pred = run_single_t2d_deontic(sent, few_shots, llm, enable_counterfactual=True, max_retry=3)
            pred_map[sent] = pred
            if idx % 25 == 0 or idx == len(test_rows):
                print(f"  Progress {idx}/{len(test_rows)} | Calls={llm.calls} | Elapsed={time.perf_counter()-t_start:.1f}s", flush=True)

        m = evaluate_predictions(test_rows, pred_map, ev_ns)
        n = len(test_rows)
        m["avg_llm_calls"] = round(llm.calls / n, 2)
        m["avg_est_tokens"] = round((llm.prompt_chars + llm.completion_chars) / (4.0 * n), 1)
        m["avg_latency_sec"] = round(llm.elapsed_sec / n, 3)
        run_results[label] = m
        all_preds[label] = pred_map
        print(
            f"  => TplAcc={m['template_accuracy_pct']}% | P(a=2)={m['precision_a2']} | R(a=2)={m['recall_a2']} | "
            f"F1(a=2)={m['f1_a2']} | F1(a=4)={m['f1_a4']} | Rev={m['reversed_direction_pct']}% | "
            f"AvgCalls={m['avg_llm_calls']} | EstTok={m['avg_est_tokens']} | AvgLat={m['avg_latency_sec']}s"
        )

    out_json = PROJECT_ROOT / "results" / "public_text2declare_benchmark.json"
    out_md = PROJECT_ROOT / "results" / "public_text2declare_benchmark.md"
    payload = {
        "benchmark": "Text2Declare (Park, Kofferath & Cho — Decision Support Systems, 2026)",
        "dataset_file": "datasets/public_benchmarks/text2declare/test_data.csv",
        "num_sentences": len(test_rows),
        "model": args.model,
        "oracle_ceiling": oracle_m,
        "official_baselines": official_baselines,
        "evaluated_systems": run_results,
    }
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build clean Markdown table
    lines = [
        f"# Kết quả Kiểm chứng Trên Bộ Benchmark Công khai: Text2Declare (DSS 2026 | {len(test_rows)} Câu, 11 Mẫu DECLARE)",
        "",
        f"- **Nguồn dữ liệu chính thức**: `gyunamister/text2declare` (`test_data.csv`, {len(test_rows)} câu kiểm thử; 11 ví dụ few-shot sạch chọn hoàn toàn từ `training_data.csv`, 0 trùng lặp tập test).",
        "- **Hàm chấm chính thức**: `constraint_evaluator.py` nguyên bản của tác giả (`α = 2` & `α = 4`); các câu trống được ghi `""` để tính 0 điểm (khắc phục lỗi bỏ qua câu thiếu).",
        f"- **Trần kiến trúc (Oracle Ceiling)**: `{oracle_m['compiled_ok']}/{oracle_m['samples']}` câu biên dịch thành công (`Template Acc = {oracle_m['template_accuracy_pct']}%`, `F1 (α=2) = {oracle_m['f1_a2']}`).",
        "",
        "## Bảng Đối sánh Chất lượng & Hiệu năng trên `Text2Declare` (170 câu công khai)",
        "",
        "| Phương pháp / Hệ thống | Cần Fine-tune GPU? | Đúng Mẫu (%) ↑ | Precision (α=2) ↑ | Recall (α=2) ↑ | **F1 (α=2)** ↑ | F1 (α=4) ↑ | Đảo chiều (%) ↓ | Avg Calls | Avg Est. Tokens |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for lbl, m in official_baselines.items():
        ft_col = "Có (GPU ≥16GB)" if "Fine-tuned" in lbl else "Không"
        lines.append(
            f"| {lbl} *(Gốc DSS 2026)* | {ft_col} | {m['template_accuracy_pct']}% | {m['precision_a2']:.4f} | {m['recall_a2']:.4f} | **{m['f1_a2']:.4f}** | {m['f1_a4']:.4f} | {m['reversed_direction_pct']}% | — | — |"
        )
    for lbl, m in run_results.items():
        lines.append(
            f"| **{lbl}** | **Không (0h GPU)** | **{m['template_accuracy_pct']}%** | {m['precision_a2']:.4f} | {m['recall_a2']:.4f} | **{m['f1_a2']:.4f}** | {m['f1_a4']:.4f} | **{m['reversed_direction_pct']}%** | {m['avg_llm_calls']} | {m['avg_est_tokens']} |"
        )

    lines.append("")
    lines.append("## Độ đúng mẫu theo từng Template (Per-Template Accuracy %)")
    lines.append("")
    tpls = sorted(oracle_m["per_template_accuracy_pct"].keys())
    hdr = "| Hệ thống | " + " | ".join(tpls) + " |"
    sep = "| :--- | " + " | ".join([":---:"] * len(tpls)) + " |"
    lines.extend([hdr, sep])
    for lbl, m in list(official_baselines.items()) + list(run_results.items()):
        row_vals = [f"{m['per_template_accuracy_pct'].get(t, 0.0)}%" for t in tpls]
        lines.append(f"| {lbl} | " + " | ".join(row_vals) + " |")

    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved results to {out_json} and {out_md}")


if __name__ == "__main__":
    main()
