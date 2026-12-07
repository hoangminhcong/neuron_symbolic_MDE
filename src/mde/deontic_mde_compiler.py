"""
Giai đoạn 2: Trình biên dịch Mô hình Chuẩn tắc Hướng Hành vi (Behavioral-Aware Deontic MDE Compiler)
kết hợp Giải mã Ép Văn phạm (Grammar-Constrained Decoding) & Phân tích Tương thích Hành vi Quy trình.

Thay thế kiến trúc kiểm tra tĩnh chia tầng truyền thống bằng một trình biên dịch hợp nhất PIM -> PSM đặc thù
cho Khai phá Quy trình (Process Mining):
1. Khóa không gian sinh token (Literal Enum Schema) trực tiếp từ `process_schema.json`.
2. Phân tách Mô hình Chuẩn tắc Độc lập Nền tảng (Deontic PIM: Obligation, Prohibition, Permission, Exemption)
   và Biên dịch Tất định (Deterministic Deontic-Temporal M2M Compiler) sang `DeclareConstraintAST` (PSM),
   bao gồm ngữ nghĩa chuẩn cho cả `PROHIBITION` lẫn `PERMISSION_RIGHT` (non-obligatory precondition).
3. Chặn tức thì các điều khoản Miễn trừ (`EXEMPTION_OUT_OF_SCOPE`) và Thiếu thuộc tính Log (`UNMAPPED_MISSING_IN_LOG`)
   ngay tại thời điểm biên dịch (Zero-Retry).
4. Phân tích Tương thích Hành vi Quy trình (Behavioral Profile Static Analyzer) trên Ma trận Hành vi của Event Log:
   - Direct DFG Adjacency Check (`Chain Precedence` / `Chain Response`)
   - Strict Causal Direction Invariant Check (chặn Causal Inversion & Vacuous Reversed Prohibition)
   - Behavioral Mutual-Exclusion & Lifecycle Co-Occurrence Consistency Check
   - Causal Attribute Availability Check (tích hợp trong `ProcessSchemaValidator`)
"""

import json
from typing import Any, Dict, List, Literal, Optional, Tuple, Type, Union
from pydantic import BaseModel, Field, ValidationError, create_model

from src.mde.constraint_ast import (
    BINARY_TEMPLATES,
    UNARY_TEMPLATES,
    DeclareConstraintAST,
    extract_json_payload,
)
from src.mde.typing_environment import ProcessSchemaValidator

UNMAPPED_ATTR_TOKEN = "UNMAPPED_MISSING_IN_LOG"

DeonticModalityLiteral = Literal[
    "OBLIGATION",
    "PROHIBITION",
    "PERMISSION_RIGHT",
    "EXEMPTION_OUT_OF_SCOPE",
]

DeonticTemporalRelationLiteral = Literal[
    "PREREQUISITE_BEFORE",      # A phải xảy ra trước khi B được phép xảy ra (Precedence)
    "IMMEDIATE_PREREQUISITE",   # A phải xảy ra ngay sát trước B (Chain Precedence)
    "MANDATORY_RESPONSE",       # Khi A xảy ra thì B bắt buộc phải xảy ra sau đó (Response)
    "IMMEDIATE_RESPONSE",       # Khi A xảy ra thì B phải xảy ra ngay lập tức sau đó (Chain Response)
    "MUTUAL_EXCLUSION",         # A và B cấm cùng tồn tại trong một hồ sơ (Not Co-Existence)
    "UNARY_CONDITION",          # Ràng buộc đơn ngôi trên hoạt động A kèm điều kiện thuộc tính (Existence / Absence)
]

ExtendedDeonticTemporalRelationLiteral = Literal[
    "PREREQUISITE_BEFORE",      # Precedence(A, B): A must occur before B
    "IMMEDIATE_PREREQUISITE",   # Chain Precedence(A, B): A must occur immediately before B
    "MANDATORY_RESPONSE",       # Response(A, B): Whenever A occurs, B must eventually occur after it
    "IMMEDIATE_RESPONSE",       # Chain Response(A, B): Whenever A occurs, B must occur immediately next
    "RESPONDED_EXISTENCE",      # Responded Existence(A, B): If A occurs, B must also occur (before or after)
    "CO_EXISTENCE",             # Co-Existence(A, B): A and B must either both occur or neither occurs (any order)
    "MUTUAL_EXCLUSION",         # Not Co-Existence(A, B): A and B cannot both occur in the same instance
    "SUCCESSION",               # Succession(A, B): Both Response(A, B) and Precedence(A, B)
    "INIT_FIRST",               # Init(A): Process must start with activity A
    "END_LAST",                 # End(A): Process must end with activity A
    "AT_MOST_ONCE",             # AtMostOne(A): Activity A may occur at most once (0 or 1 times, never 2+)
    "UNARY_CONDITION",          # Existence(A) / AtLeastOne(A) (or Absence(A) under PROHIBITION)
]

GuardOperatorLiteral = Literal["==", "!=", "<", "<=", ">", ">="]


def build_constrained_deontic_schema(
    process_schema: Optional[Dict[str, Any]] = None,
    open_vocab: bool = False,
    extended_templates: bool = False,
) -> Type[BaseModel]:
    """
    Tự động biên dịch `process_schema.json` thành Grammar-Constrained Pydantic Schema tại thời điểm chạy.
    - Chế độ mặc định (`open_vocab=False, extended_templates=False`): Khóa cứng tập token hoạt động
      (`ValidActEnum`) và thuộc tính (`ValidAttrEnum`) cho Event Log (giữ nguyên 100% SHA-256 cache BPIC 2017).
    - Chế độ từ vựng mở (`open_vocab=True, extended_templates=True`): Hỗ trợ các benchmark DECLARE tổng quát
      không có Event Log (như Text2Declare 11 templates / DECON), cho phép tên hoạt động tự do CamelCase.
    """
    schema_dict = process_schema or {}

    if open_vocab:
        ActFieldType: Any = str
        AttrFieldType: Any = str
    else:
        valid_acts = list(schema_dict.get("valid_activities", []))
        for alias in schema_dict.get("activity_aliases", {}):
            if alias not in valid_acts:
                valid_acts.append(alias)
        if not valid_acts:
            valid_acts = ["A_Create Application"]

        all_attrs = (
            list(schema_dict.get("case_attributes", {}).keys())
            + list(schema_dict.get("event_attributes", {}).keys())
        )
        for k in list(schema_dict.get("case_attributes", {}).keys()):
            short_k = k.replace("case:", "", 1)
            if short_k not in all_attrs:
                all_attrs.append(short_k)
        if UNMAPPED_ATTR_TOKEN not in all_attrs:
            all_attrs.append(UNMAPPED_ATTR_TOKEN)

        ActFieldType = Literal[tuple(valid_acts)]  # type: ignore[valid-type]
        AttrFieldType = Literal[tuple(all_attrs)]  # type: ignore[valid-type]

    if extended_templates:
        RelFieldType: Any = ExtendedDeonticTemporalRelationLiteral
        rel_desc = (
            "Temporal/declarative relation between process activities: "
            "'PREREQUISITE_BEFORE' (Precedence: A must occur before B), "
            "'IMMEDIATE_PREREQUISITE' (Chain Precedence: A must occur immediately before B), "
            "'MANDATORY_RESPONSE' (Response: A triggers B afterwards), "
            "'IMMEDIATE_RESPONSE' (Chain Response: A must be followed immediately by B), "
            "'RESPONDED_EXISTENCE' (Responded Existence: if A occurs, B must also occur before or after), "
            "'CO_EXISTENCE' (Co-Existence: A and B must either both occur or neither occurs in any order), "
            "'MUTUAL_EXCLUSION' (Not Co-Existence: A and B cannot both occur in the same instance), "
            "'SUCCESSION' (Succession: both Response(A,B) and Precedence(A,B)), "
            "'INIT_FIRST' (Init: A must be the first activity of the process), "
            "'END_LAST' (End: A must be the last activity of the process), "
            "'AT_MOST_ONCE' (AtMostOne: A may occur at most once — 0 or 1 times, never 2+), "
            "'UNARY_CONDITION' (AtLeastOne/Existence: A must occur at least once; or Absence under PROHIBITION)"
        )
    else:
        RelFieldType = DeonticTemporalRelationLiteral
        rel_desc = (
            "Temporal relation between process activities: "
            "'PREREQUISITE_BEFORE' (Precedence: A must be completed before B), "
            "'IMMEDIATE_PREREQUISITE' (Chain Precedence: A must occur immediately before B), "
            "'MANDATORY_RESPONSE' (Response: A triggers an obligation to execute B afterwards), "
            "'IMMEDIATE_RESPONSE' (Chain Response: A must be followed immediately by B as next step), "
            "'MUTUAL_EXCLUSION' (Not Co-Existence: A and B cannot co-occur in the same case), "
            "'UNARY_CONDITION' (Existence/Absence: unary attribute constraint on activity A)"
        )

    DeonticNormativeFrame = create_model(
        "DeonticNormativeFrame",
        article_id=(
            str,
            Field(description="Directive article reference, e.g., Article 8(1), Article 14(1)"),
        ),
        deontic_modality=(
            DeonticModalityLiteral,
            Field(
                description=(
                    "Deontic legal modality of the clause: "
                    "'OBLIGATION' (mandatory requirement - shall/must), "
                    "'PROHIBITION' (forbidden action - shall not/forbidden), "
                    "'PERMISSION_RIGHT' (time-bounded right - may/right to withdraw), "
                    "or 'EXEMPTION_OUT_OF_SCOPE' (statutory scope exclusion - shall not apply)"
                )
            ),
        ),
        temporal_relation=(
            RelFieldType,
            Field(description=rel_desc),
        ),
        anchor_activity=(
            ActFieldType,
            Field(description="First activity (A - Prerequisite or Activation activity)"),
        ),
        consequent_activity=(
            Optional[ActFieldType],
            Field(default=None, description="Second activity (B - Consequent or Target activity; None if UNARY_CONDITION)"),
        ),
        attribute_guard=(
            Optional[AttrFieldType],
            Field(
                default=None,
                description=(
                    "Data attribute to check against a threshold (or 'UNMAPPED_MISSING_IN_LOG' "
                    "if the clause requires an attribute absent from the event log schema)"
                ),
            ),
        ),
        guard_operator=(
            Optional[GuardOperatorLiteral],
            Field(default=None, description="Comparison operator for the attribute guard (==, !=, <, <=, >, >=)"),
        ),
        guard_threshold=(
            Optional[Union[float, int, str, bool]],
            Field(default=None, description="Threshold value for the attribute guard condition"),
        ),
        deadline_days=(
            Optional[int],
            Field(default=None, description="Maximum time window in calendar days (if specified by the legal clause)"),
        ),
        unsupported_by_text=(
            bool,
            Field(
                default=False,
                description="True if the legal clause text contains no enforceable process obligation or required bound",
            ),
        ),
    )
    return DeonticNormativeFrame


def format_behavioral_profile_for_prompt(
    process_schema: Dict[str, Any],
    top_k: int = 110,
) -> str:
    """
    Trích xuất tóm tắt Ma trận Quan hệ Hành vi (Behavioral Profile / DFG Structural Prior)
    từ `process_schema.json` để làm ngữ cảnh neo thực thể cho LLM.
    """
    bp = process_schema.get("behavioral_profile", {})
    causal_pairs = bp.get("strict_causal_pairs", [])
    mutex_pairs = bp.get("mutually_exclusive_pairs", [])

    lines: List[str] = []
    if causal_pairs:
        lines.append(
            "Empirical Process Behavioral Profile (Prefixes: A_*=Application milestone, O_*=Offer event, "
            "W_*=repeatable human work-item w/ inflated DFG loops; DFG=Direct-Follows, EF=Eventually-Follows):"
        )
        for p in causal_pairs[:top_k]:
            direct_cnt = p.get("direct_dfg_count", 0)
            direct_tag = f"DFG:{direct_cnt}" if direct_cnt > 0 else "EF"
            lines.append(
                f"- {p['from']} -> {p['to']} ({p['order_ratio']:.0%},{direct_tag})"
            )
    elif process_schema.get("frequent_transitions"):
        lines.append("Frequent Directly-Follows Transitions (A -> B) in Event Log:")
        for t in process_schema["frequent_transitions"][:top_k]:
            lines.append(f"  - {t['from']} -> {t['to']} ({t['count']} transitions)")

    if mutex_pairs:
        mutex_strs = [f"({m['act_a']}, {m['act_b']})" for m in mutex_pairs[:8]]
        lines.append(f"Mutually Exclusive Activity Pairs in Event Log (Co-occurrence <= 1%): {', '.join(mutex_strs)}")

    return "\n".join(lines)


POSITIVE_ORDERING_TEMPLATES = {
    "Precedence",
    "Chain Precedence",
    "Alternate Precedence",
    "Response",
    "Chain Response",
    "Alternate Response",
}

POSITIVE_COOCCURRENCE_TEMPLATES = POSITIVE_ORDERING_TEMPLATES | {
    "Responded Existence",
}


def check_behavioral_profile_grounding(
    ast_obj: DeclareConstraintAST,
    process_schema: Dict[str, Any],
) -> Tuple[bool, Optional[str]]:
    """
    Bộ Phân tích Tương thích Hành vi Quy trình theo Ngữ nghĩa DECLARE (Untimed Activity-Level Screening):
      Khi lược đồ chứa `behavioral_profile.declare_profile` (thống kê occurrence-level, unordered & boundary):
        - Phân tách rõ đơn vị ngưỡng hỗ trợ:
            * n_occ (>= 100) kèm n_case_occ (>= 50): ngưỡng tối thiểu cho thống kê mức sự kiện (tránh 1 trace lặp chi phối).
            * n_case (>= 100): ngưỡng tối thiểu mức hồ sơ cho Responded Existence / Co-Existence / Unary dương.
            * n_prohib_occ (>= 1000) kèm n_case_occ (>= 50) cho Not Precedence / Not Response;
              n_prohib_case (>= 1000) cho Not Co-Existence / Absence.
        - Precedence / Alternate Precedence(a, b) (cả unguarded & guarded nhờ đơn điệu Sup_Prec(a_g,b) <= Sup_Prec(a,b)):
            cảnh báo khi Sup_Prec(a, b) <= 0.01 (occ_b >= n_occ ∧ cases_b >= n_case_occ).
        - Chain Precedence(a, b): cảnh báo khi Sup_ChPrec(a, b) <= 0.01 (occ_b >= n_occ ∧ cases_b >= n_case_occ).
        - Response / Alternate Response(a, b) (chỉ unguarded để tránh false positive khi g thu hẹp mẫu số occ(a)):
            cảnh báo khi Sup_Resp(a, b) <= 0.01 (occ_a >= n_occ ∧ cases_a >= n_case_occ).
        - Chain Response(a, b) (chỉ unguarded): cảnh báo khi Sup_ChResp(a, b) <= 0.01 (occ_a >= n_occ ∧ cases_a >= n_case_occ).
        - Succession(a, b): kiểm tra đồng thời nhánh Precedence(a, b) và (nếu unguarded) nhánh Response(a, b).
        - Not Precedence(a, b) (unguarded):
            + Direct Conflict (untimed): Sup_Prec(a, b) >= 0.99 (occ_b >= n_prohib_occ ∧ cases_b >= n_case_occ).
            + Reverse-Order Dominance Warning (untimed & timed): Sup_Prec(a, b) <= 0.01 ∧ Sup_Prec(b, a) >= 0.95
              (occ_a >= n_occ ∧ co_cases >= n_case_occ) — cảnh báo nghi ngờ đảo ngược chiều tham số (không gọi là vacuity).
        - Not Response(a, b) (untimed & unguarded): xung đột khi Sup_Resp(a, b) >= 0.99 (occ_a >= n_prohib_occ ∧ cases_a >= n_case_occ).
        - Responded Existence(a, b) (unguarded): cảnh báo khi P_co(b|a) <= 0.01 (cases_a >= n_case).
        - Co-Existence(a, b) (unguarded): cảnh báo khi min(P_co(b|a), P_co(a|b)) <= 0.01 (cases_a, cases_b >= n_case).
        - Not Co-Existence(a, b) (untimed & unguarded): xung đột khi min(P_co(b|a), P_co(a|b)) >= 0.99 (co_cases >= n_prohib_case).
        - Unary / Boundary (Init, End, AtMostOne, Existence, Absence không điều kiện): kiểm tra tỷ lệ mức vết.
      Với các lược đồ tối giản (unit test cũ không có `declare_profile`), dự phòng về kiểm tra tương thích ngược.
    """
    act_a = ast_obj.activation_activity
    act_b = ast_obj.target_activity
    tpl = ast_obj.template_name
    is_untimed = ast_obj.time_max is None
    is_unguarded = ast_obj.activation_attr is None

    freq_trans = process_schema.get("frequent_transitions", [])
    bp = process_schema.get("behavioral_profile", {})
    decl_prof = bp.get("declare_profile")

    # =========================================================================
    # NHÁNH CHÍNH: Hồ sơ Hành vi Đầy đủ theo Ngữ nghĩa DECLARE (`declare_profile`)
    # =========================================================================
    if isinstance(decl_prof, dict) and (decl_prof.get("unary_stats") or decl_prof.get("pair_stats")):
        total_cases = int(decl_prof.get("total_cases", 0))
        n_occ = int(decl_prof.get("min_support_occ", 100))
        n_case_occ = int(decl_prof.get("min_support_cases_for_occ", min(50, n_occ)))
        n_case = int(decl_prof.get("min_support_cases", n_occ))
        n_prohib_occ = int(decl_prof.get("min_support_prohibition_occ", decl_prof.get("min_support_prohibition", 1000)))
        n_prohib_case = int(decl_prof.get("min_support_prohibition_cases", decl_prof.get("min_support_prohibition", 1000)))
        unary_stats = decl_prof.get("unary_stats", {})
        pair_stats = decl_prof.get("pair_stats", {})

        # 1. Unary / Boundary Templates (Init, End, AtMostOne, Existence, Absence)
        if not act_b:
            ua = unary_stats.get(act_a)
            if not ua or total_cases < n_case:
                return True, None
            cases_a = int(ua.get("cases", 0))
            case_rate = float(ua.get("case_rate", 0.0))
            if tpl == "Init" and float(ua.get("init_rate", 0.0)) <= 0.01:
                return (
                    False,
                    f"[Behavioral Boundary Conflict]: Template 'Init({act_a})' requires traces to start with '{act_a}', "
                    f"but init_rate={ua['init_rate']:.4f} across {total_cases} cases (<= 1%).",
                )
            if tpl == "End" and float(ua.get("end_rate", 0.0)) <= 0.01:
                return (
                    False,
                    f"[Behavioral Boundary Conflict]: Template 'End({act_a})' requires traces to end with '{act_a}', "
                    f"but end_rate={ua['end_rate']:.4f} across {total_cases} cases (<= 1%).",
                )
            if tpl == "AtMostOne" and is_unguarded and cases_a >= n_case and float(ua.get("at_most_one_rate", 1.0)) <= 0.01:
                return (
                    False,
                    f"[Behavioral Cardinality Conflict]: Template 'AtMostOne({act_a})' restricts '{act_a}' to <=1 occurrence, "
                    f"but at_most_one_rate={ua['at_most_one_rate']:.4f} across {cases_a} cases (<= 1%).",
                )
            if tpl == "Existence" and case_rate <= 0.01:
                return (
                    False,
                    f"[Behavioral Existence Conflict]: Template 'Existence({act_a})' requires '{act_a}' to occur, "
                    f"but case_rate={case_rate:.4f} ({cases_a}/{total_cases} cases <= 1%).",
                )
            if tpl == "Absence" and is_unguarded and total_cases >= n_prohib_case and case_rate >= 0.99:
                return (
                    False,
                    f"[Behavioral Absence Conflict]: Unconditional 'Absence({act_a})' forbids '{act_a}', "
                    f"but '{act_a}' occurs in {case_rate:.4f} ({cases_a}/{total_cases} >= 99%) of traces.",
                )
            return True, None

        # 2. Binary Templates (Occurrence-level Ordering/Chain + Unordered Co-Existence)
        ps = pair_stats.get(f"{act_a}||{act_b}")
        ps_rev = pair_stats.get(f"{act_b}||{act_a}")
        if ps is None:
            return True, None

        occ_a = int(ps.get("occ_a", 0))
        occ_b = int(ps.get("occ_b", 0))
        cases_a = int(ps.get("cases_a", 0))
        cases_b = int(ps.get("cases_b", 0))
        co_cases = int(ps.get("co_cases", 0))
        sup_prec = float(ps.get("sup_prec", 0.0))
        sup_resp = float(ps.get("sup_resp", 0.0))
        sup_ch_prec = float(ps.get("sup_ch_prec", 0.0))
        sup_ch_resp = float(ps.get("sup_ch_resp", 0.0))
        p_b_given_a = float(ps.get("p_b_given_a", 0.0))
        p_a_given_b = float(ps.get("p_a_given_b", 0.0))

        # 2A. Precedence / Alternate Precedence (sound one-sided screen even with guard g since Sup_Prec(a_g, b) <= Sup_Prec(a, b))
        if tpl in ("Precedence", "Alternate Precedence"):
            if occ_b >= n_occ and cases_b >= n_case_occ and sup_prec <= 0.01:
                sup_prec_rev = float(ps_rev.get("sup_prec", 0.0)) if ps_rev else 0.0
                if co_cases >= n_case_occ and sup_prec_rev >= 0.95:
                    tag = "Behavioral Causal Inversion Violation"
                elif max(p_b_given_a, p_a_given_b) <= 0.01:
                    tag = "Behavioral Mutual-Exclusion Conflict"
                else:
                    tag = "Behavioral Precedence Conflict"
                return (
                    False,
                    f"[{tag}]: '{tpl}({act_a}, {act_b})' requires '{act_a}' before every '{act_b}', "
                    f"but empirical Sup_Prec({act_a}, {act_b})={sup_prec:.4f} across {occ_b} occurrences ({cases_b} cases) of '{act_b}' (<= 1%, including B-only traces). "
                    f"Check activity direction or lifecycle feasibility.",
                )

        # 2B. Chain Precedence (sound one-sided screen even with guard g since Sup_ChPrec(a_g, b) <= Sup_ChPrec(a, b))
        if tpl == "Chain Precedence":
            if occ_b >= n_occ and cases_b >= n_case_occ and sup_ch_prec <= 0.01:
                return (
                    False,
                    f"[Behavioral Chain Precedence Conflict]: 'Chain Precedence({act_a}, {act_b})' requires '{act_a}' immediately before '{act_b}', "
                    f"but empirical Sup_ChPrec({act_a}, {act_b})={sup_ch_prec:.4f} across {occ_b} occurrences ({cases_b} cases) of '{act_b}' (<= 1%). "
                    f"Use 'Precedence' instead or select an immediately preceding activity.",
                )

        # 2C. Response / Alternate Response (unguarded only: guard g narrows denominator occ(a)->occ(a_g) non-monotonically)
        if tpl in ("Response", "Alternate Response") and is_unguarded:
            if occ_a >= n_occ and cases_a >= n_case_occ and sup_resp <= 0.01:
                sup_resp_rev = float(ps_rev.get("sup_resp", 0.0)) if ps_rev else 0.0
                if max(p_b_given_a, p_a_given_b) <= 0.01:
                    tag = "Behavioral Mutual-Exclusion Conflict"
                elif co_cases >= n_case_occ and sup_resp_rev >= 0.95:
                    tag = "Behavioral Causal Inversion Violation"
                else:
                    tag = "Behavioral Response Conflict"
                return (
                    False,
                    f"[{tag}]: '{tpl}({act_a}, {act_b})' requires '{act_b}' after every '{act_a}', "
                    f"but empirical Sup_Resp({act_a}, {act_b})={sup_resp:.4f} across {occ_a} occurrences ({cases_a} cases) of '{act_a}' (<= 1%). "
                    f"Check activity direction or lifecycle feasibility.",
                )

        # 2D. Chain Response (unguarded only for denominator monotonicity)
        if tpl == "Chain Response" and is_unguarded:
            if occ_a >= n_occ and cases_a >= n_case_occ and sup_ch_resp <= 0.01:
                return (
                    False,
                    f"[Behavioral Chain Response Conflict]: 'Chain Response({act_a}, {act_b})' requires '{act_b}' immediately after '{act_a}', "
                    f"but empirical Sup_ChResp({act_a}, {act_b})={sup_ch_resp:.4f} across {occ_a} occurrences ({cases_a} cases) of '{act_a}' (<= 1%). "
                    f"Use 'Response' instead or select an immediately following activity.",
                )

        # 2D-bis. Succession(a, b) = Precedence(a, b) ∧ Response(a, b)
        if tpl == "Succession":
            if occ_b >= n_occ and cases_b >= n_case_occ and sup_prec <= 0.01:
                return (
                    False,
                    f"[Behavioral Succession Conflict (Precedence)]: 'Succession({act_a}, {act_b})' requires '{act_a}' before every '{act_b}', "
                    f"but empirical Sup_Prec({act_a}, {act_b})={sup_prec:.4f} across {occ_b} occurrences ({cases_b} cases) of '{act_b}' (<= 1%).",
                )
            if is_unguarded and occ_a >= n_occ and cases_a >= n_case_occ and sup_resp <= 0.01:
                return (
                    False,
                    f"[Behavioral Succession Conflict (Response)]: 'Succession({act_a}, {act_b})' requires '{act_b}' after every '{act_a}', "
                    f"but empirical Sup_Resp({act_a}, {act_b})={sup_resp:.4f} across {occ_a} occurrences ({cases_a} cases) of '{act_a}' (<= 1%).",
                )

        # 2E. Not Precedence(a, b): G(b -> !P(a)) — activation is B, forbids A occurring before B
        if tpl == "Not Precedence" and is_unguarded:
            # Direct violation conflict (untimed only; requires high prohibition support n_prohib_occ)
            if is_untimed and occ_b >= n_prohib_occ and cases_b >= n_case_occ and sup_prec >= 0.99:
                return (
                    False,
                    f"[Behavioral Not-Precedence Conflict]: 'Not Precedence({act_a}, {act_b})' forbids '{act_a}' before '{act_b}', "
                    f"but empirical Sup_Prec({act_a}, {act_b})={sup_prec:.4f} across {occ_b} occurrences ({cases_b} cases) of '{act_b}' (>= 99% direct violation).",
                )
            # Reverse-Order Dominance Warning (NOT vacuity: B activates & satisfies Not Precedence, but B->A dominates >=95%, flagging possible inverted arguments)
            sup_prec_rev = float(ps_rev.get("sup_prec", 0.0)) if ps_rev else 0.0
            if occ_a >= n_occ and co_cases >= n_case_occ and sup_prec <= 0.01 and sup_prec_rev >= 0.95:
                return (
                    False,
                    f"[Behavioral Reverse-Order Dominance Warning]: 'Not Precedence({act_a}, {act_b})' forbids '{act_a}' before '{act_b}', "
                    f"but '{act_b}' already precedes '{act_a}' in {sup_prec_rev:.1%} of occurrences ({co_cases} co-occurring cases, Sup_Prec(a,b)={sup_prec:.4f}). "
                    f"Verify whether the activity arguments are inverted.",
                )

        # 2F. Not Response(a, b): G(a -> !F(b)) — activation is A, forbids B occurring after A
        if tpl == "Not Response" and is_untimed and is_unguarded:
            if occ_a >= n_prohib_occ and cases_a >= n_case_occ and sup_resp >= 0.99:
                return (
                    False,
                    f"[Behavioral Not-Response Conflict]: 'Not Response({act_a}, {act_b})' forbids '{act_b}' after '{act_a}', "
                    f"but empirical Sup_Resp({act_a}, {act_b})={sup_resp:.4f} across {occ_a} occurrences ({cases_a} cases) of '{act_a}' (>= 99% direct violation).",
                )

        # 2G. Responded Existence(a, b): unordered P_co(b|a) (unguarded only)
        if tpl == "Responded Existence" and is_unguarded:
            if cases_a >= n_case and p_b_given_a <= 0.01:
                return (
                    False,
                    f"[Behavioral Co-Occurrence Conflict]: 'Responded Existence({act_a}, {act_b})' requires '{act_b}' whenever '{act_a}' occurs, "
                    f"but unordered P_co({act_b}|{act_a})={p_b_given_a:.4f} across {cases_a} cases (<= 1%).",
                )

        # 2H. Co-Existence(a, b): symmetric unordered min(P_co(b|a), P_co(a|b)) (unguarded only)
        if tpl == "Co-Existence" and is_unguarded:
            if cases_a >= n_case and cases_b >= n_case and min(p_b_given_a, p_a_given_b) <= 0.01:
                return (
                    False,
                    f"[Behavioral Co-Existence Conflict]: 'Co-Existence({act_a}, {act_b})' requires bidirectional co-occurrence, "
                    f"but unordered P_co({act_b}|{act_a})={p_b_given_a:.4f} and P_co({act_a}|{act_b})={p_a_given_b:.4f} (min <= 1%).",
                )

        # 2I. Not Co-Existence(a, b): purely order-independent bilateral co-occurrence
        if tpl == "Not Co-Existence" and is_untimed and is_unguarded:
            if co_cases >= n_prohib_case and min(p_b_given_a, p_a_given_b) >= 0.99:
                return (
                    False,
                    f"[Behavioral Lifecycle Contradiction]: 'Not Co-Existence({act_a}, {act_b})' forbids co-occurrence of '{act_a}' and '{act_b}', "
                    f"but unordered P_co({act_b}|{act_a})={p_b_given_a:.4f} and P_co({act_a}|{act_b})={p_a_given_b:.4f} across {co_cases} co-occurring cases (>= 99% bilateral presence).",
                )

        return True, None

    # =========================================================================
    # NHÁNH DỰ PHÒNG (Legacy Minimal Unit-Test Schemas không chứa `declare_profile`)
    # =========================================================================
    if not act_b:
        return True, None

    bp_pairs = bp.get("strict_causal_pairs", [])
    mutex_pairs = bp.get("mutually_exclusive_pairs", [])

    if not freq_trans and not bp_pairs and not mutex_pairs:
        return True, None

    # 1. Direct DFG Adjacency Check cho Chain Precedence / Chain Response
    if tpl in ("Chain Precedence", "Chain Response"):
        has_direct = any(
            t.get("from") == act_a and t.get("to") == act_b and t.get("count", 0) > 0
            for t in freq_trans
        ) or any(
            p.get("from") == act_a and p.get("to") == act_b and p.get("direct_dfg_count", 0) > 0
            for p in bp_pairs
        )
        if not has_direct:
            return (
                False,
                f"[Behavioral DFG Adjacency Violation]: Template '{tpl}' requires direct adjacency "
                f"(Directly-Follows > 0) between '{act_a}' and '{act_b}', but they are not directly adjacent in the DFG. "
                f"Use 'Precedence' or 'Response' instead, or select a directly adjacent pair.",
            )

    # 2. Strict Causal Direction Invariant Check (trên strict_causal_pairs)
    rev_strict = next(
        (
            p
            for p in bp_pairs
            if p.get("from") == act_b
            and p.get("to") == act_a
            and p.get("order_ratio", 0.0) >= 0.99
            and p.get("co_occurrence_cases", 0) >= 100
        ),
        None,
    )
    if rev_strict is not None:
        ratio_pct = rev_strict.get("order_ratio", 1.0) * 100.0
        co_cases = rev_strict.get("co_occurrence_cases", 0)
        if tpl in POSITIVE_ORDERING_TEMPLATES:
            return (
                False,
                f"[Behavioral Causal Inversion Violation]: Template '{tpl}({act_a}, {act_b})' "
                f"requires '{act_a}' to occur before '{act_b}', but in the empirical Process Behavioral Profile "
                f"'{act_b}' strictly precedes '{act_a}' ({ratio_pct:.1f}% across {co_cases} cases). "
                f"Swap anchor_activity/consequent_activity or select activities consistent with lifecycle causality.",
            )
        if tpl == "Not Precedence" and is_unguarded:
            return (
                False,
                f"[Behavioral Vacuous Reversed Prohibition]: Template 'Not Precedence({act_a}, {act_b})' forbids "
                f"'{act_a}' from occurring before '{act_b}', but in the empirical Process Behavioral Profile "
                f"'{act_b}' already strictly precedes '{act_a}' ({ratio_pct:.1f}% across {co_cases} cases), making this "
                f"prohibition structurally vacuous. Check whether the activity order is inverted or whether a positive "
                f"prerequisite ('PREREQUISITE_BEFORE' / 'PERMISSION_RIGHT' with anchor='{act_b}', consequent='{act_a}') was intended.",
            )

    # 3. Behavioral Mutual-Exclusion & Lifecycle Co-Occurrence Consistency Check
    is_mutex = any(
        (
            (m.get("act_a") == act_a and m.get("act_b") == act_b)
            or (m.get("act_a") == act_b and m.get("act_b") == act_a)
        )
        and m.get("co_occurrence_rate", 0.0) <= 0.01
        for m in mutex_pairs
    )
    if is_mutex and tpl in POSITIVE_COOCCURRENCE_TEMPLATES:
        return (
            False,
            f"[Behavioral Mutual-Exclusion Conflict]: Template '{tpl}({act_a}, {act_b})' "
            f"requires '{act_a}' and '{act_b}' to co-occur in the same trace, but the Process Behavioral Profile "
            f"shows they lie on mutually exclusive lifecycle branches (co-occurrence <= 1%). "
            f"Use 'MUTUAL_EXCLUSION' / 'PROHIBITION' or revise the chosen activities.",
        )

    if tpl == "Not Co-Existence" and is_untimed and is_unguarded:
        invariant_co = next(
            (
                p
                for p in bp_pairs
                if (
                    (p.get("from") == act_a and p.get("to") == act_b)
                    or (p.get("from") == act_b and p.get("to") == act_a)
                )
                and p.get("prob_to_given_from", 0.0) >= 0.99
                and p.get("prob_from_given_to", 0.0) >= 0.99
                and p.get("co_occurrence_cases", 0) >= 1000
            ),
            None,
        )
        if invariant_co is not None:
            return (
                False,
                f"[Behavioral Lifecycle Contradiction]: Template 'Not Co-Existence({act_a}, {act_b})' forbids "
                f"co-occurrence of '{act_a}' and '{act_b}', but in the Process Behavioral Profile they are an "
                f"invariant co-occurring lifecycle pair ({invariant_co.get('co_occurrence_cases')} cases, >=99% bidirectional support). "
                f"Select genuinely conflicting terminal/outcome activities instead.",
            )

    return True, None


def compile_deontic_to_declare4py(
    frame_dict: Dict[str, Any],
    process_schema: Optional[Dict[str, Any]] = None,
    retrieved_chunk: Optional[Dict[str, Any]] = None,
    open_vocab: bool = False,
    behavioral_mode: str = "strict",
    allow_behavioral_override: bool = False,
) -> Tuple[str, Union[Dict[str, Any], str]]:
    """
    Bộ biên dịch MDE Tất định (Deterministic Model-to-Model Compiler):
    Chuyển đổi Khung Chuẩn tắc (`DeonticNormativeFrame`) sang công thức `DeclareConstraintAST` / Declare4Py
    mà không để LLM tự viết cú pháp DECLARE.

    Tham số `behavioral_mode`:
      - "strict": chặn lỗi biên dịch khi vi phạm tiên nghiệm thống kê B(L) (mặc định tương thích ngược).
      - "advisory": cảnh báo mềm lần đầu (`BEHAVIORAL_ADVISORY`), cho phép ghi đè theo nguyên tắc ưu tiên
        nguồn chuẩn tắc (`allow_behavioral_override=True`) nếu LLM tái khẳng định quy phạm từ văn bản luật
        để chuyển sang Giai đoạn 3 (Counterfactual Validation) xác minh.
      - "off": tắt hoàn toàn các tiên nghiệm thống kê B(L) (DFG/Ord/Co) để chạy nhánh ablation độc lập,
        vẫn giữ nguyên Deontic PIM Compiler và kiểm tra lược đồ/kiểu dữ liệu cứng.

    Trả về:
      - ("BASELESS_OR_EXEMPT", diagnostic_reason) nếu là điều khoản Miễn trừ hoặc Không có căn cứ.
      - ("BASELESS_MISSING_ATTR", diagnostic_reason) nếu yêu cầu thuộc tính ngoài lược đồ Log (vi phạm Φ).
      - ("BEHAVIORAL_ADVISORY", diagnostic_payload) nếu gặp cảnh báo hành vi ở chế độ advisory chưa override.
      - ("COMPILE_ERROR", diagnostic_error) nếu vi phạm ràng buộc cứng (Self-loop, Arity, Type Conformance, Schema).
      - ("COMPILED_OK", compiled_dict) nếu biên dịch thành công.
    """
    # 1. Kiểm tra cờ Miễn trừ Phạm vi (Statutory Exemption) hoặc Không có căn cứ
    baseless_status: Optional[str] = None
    baseless_reason: Optional[str] = None

    raw_guard_val = frame_dict.get("guard_threshold")

    if frame_dict.get("deontic_modality") == "EXEMPTION_OUT_OF_SCOPE" or frame_dict.get("unsupported_by_text") is True:
        baseless_status = "BASELESS_OR_EXEMPT"
        baseless_reason = (
            f"[Semantic BASELESS]: [Deontic MDE Compiler -> OUT_OF_DIRECTIVE_SCOPE]: "
            f"Clause '{frame_dict.get('article_id', '')}' is classified as a statutory exemption "
            f"('shall not apply' / out-of-scope) or contains no enforceable process obligation."
        )

    # 2. Kiểm tra thuộc tính thiếu trong Process Schema TRƯỚC khi kiểm tra tính toàn vẹn bộ ba điều kiện thuộc tính
    attr_guard = frame_dict.get("attribute_guard")
    guard_op_raw = frame_dict.get("guard_operator")
    if attr_guard == UNMAPPED_ATTR_TOKEN:
        if baseless_status is None and guard_op_raw is None and raw_guard_val is None:
            return (
                "COMPILE_ERROR",
                "[Deontic MDE Structural Error]: 'attribute_guard=UNMAPPED_MISSING_IN_LOG' was set without "
                "'guard_operator' or 'guard_threshold'. For pure ordering or deadline rules that do not check "
                "a data attribute threshold, set attribute_guard=null; only use 'UNMAPPED_MISSING_IN_LOG' paired "
                "with 'guard_operator' and 'guard_threshold' when enforcing a numeric/data metric absent from the schema.",
            )
        baseless_status = "BASELESS_MISSING_ATTR"
        baseless_reason = (
            f"[Semantic BASELESS]: [Deontic MDE Compiler -> MISSING_LOG_EVIDENCE_PHI_VIOLATION]: "
            f"Clause '{frame_dict.get('article_id', '')}' requires a quantitative metric/attribute that is absent from "
            f"the Process Schema (UNMAPPED_MISSING_IN_LOG)."
        )

    attr_triplet = [attr_guard is not None, guard_op_raw is not None, raw_guard_val is not None]
    if baseless_status is None and any(attr_triplet) and not all(attr_triplet):
        return (
            "COMPILE_ERROR",
            "[Deontic MDE Structural Error]: Data guard condition requires all three fields "
            "('attribute_guard', 'guard_operator', 'guard_threshold') to be set together, or all set to null.",
        )

    deadline_val = frame_dict.get("deadline_days")
    if deadline_val is not None:
        try:
            if int(deadline_val) <= 0:
                return (
                    "COMPILE_ERROR",
                    "[Deontic MDE Compiler Error]: deadline_days must be a positive integer (> 0) or null if no calendar-day deadline is specified.",
                )
        except (ValueError, TypeError):
            return "COMPILE_ERROR", f"[Deontic MDE Compiler Error]: Invalid deadline_days '{deadline_val}'."

    # 3. Ánh xạ tất định từ (deontic_modality, temporal_relation) sang Template của Declare4Py
    raw_rel = frame_dict.get("temporal_relation")
    modality = frame_dict.get("deontic_modality", "OBLIGATION")

    # Nếu mô hình trả về EXEMPTION_OUT_OF_SCOPE hoặc khung BASELESS với temporal_relation=None/rỗng/omitted,
    # chuẩn hóa về UNARY_CONDITION để biên dịch an toàn thành AST Exemption thay vì CRASH Round 1.
    # Riêng các lỗi schema thực sự như OBLIGATION với chuỗi rác "None" vẫn bị từ chối COMPILE_ERROR.
    if "temporal_relation" not in frame_dict:
        rel = "UNARY_CONDITION" if baseless_status is not None else "PREREQUISITE_BEFORE"
    elif (raw_rel is None or (isinstance(raw_rel, str) and not raw_rel.strip())) and (
        modality == "EXEMPTION_OUT_OF_SCOPE" or baseless_status is not None
    ):
        rel = "UNARY_CONDITION"
    elif modality == "EXEMPTION_OUT_OF_SCOPE" and str(raw_rel).strip().lower() in ("none", "null", "n/a"):
        rel = "UNARY_CONDITION"
    else:
        rel = raw_rel

    rel_to_template = {
        "PREREQUISITE_BEFORE": "Precedence",
        "IMMEDIATE_PREREQUISITE": "Chain Precedence",
        "MANDATORY_RESPONSE": "Response",
        "IMMEDIATE_RESPONSE": "Chain Response",
        "RESPONDED_EXISTENCE": "Responded Existence",
        "CO_EXISTENCE": "Co-Existence",
        "MUTUAL_EXCLUSION": "Not Co-Existence",
        "SUCCESSION": "Succession",
        "INIT_FIRST": "Init",
        "END_LAST": "End",
        "AT_MOST_ONCE": "AtMostOne",
        "UNARY_CONDITION": "Existence",
    }
    if rel not in rel_to_template:
        return "COMPILE_ERROR", f"[Deontic MDE Compiler Error]: Unknown temporal_relation '{rel}'."

    tpl = rel_to_template[rel]

    # Xử lý chuẩn xác ngữ nghĩa chuẩn tắc (Deontic-Temporal Modality Compilation):
    # - PROHIBITION: đảo ngữ nghĩa sang tập cấm đoán (Absence / Not Response / Not Precedence / Not Succession / Not Co-Existence).
    # - PERMISSION_RIGHT: quyền tự nguyện có điều kiện/thời hạn (may/right to perform B after A)
    #   KHÔNG bắt buộc B phải xảy ra sau mỗi A; do đó MANDATORY_RESPONSE/IMMEDIATE_RESPONSE
    #   được biên dịch sang ngữ nghĩa tiền điều kiện không bắt buộc (Precedence / Chain Precedence).
    if modality == "PROHIBITION":
        if tpl == "Existence":
            tpl = "Absence"
        elif tpl == "Response":
            tpl = "Not Response"
        elif tpl == "Precedence":
            tpl = "Not Precedence"
        elif tpl == "Succession":
            tpl = "Not Succession"
        elif tpl == "Responded Existence":
            tpl = "Not Responded Existence"
        elif tpl == "Co-Existence":
            tpl = "Not Co-Existence"
        elif tpl in ("Chain Precedence", "Chain Response"):
            if baseless_status is not None:
                tpl = "Absence"
            else:
                return (
                    "COMPILE_ERROR",
                    "[Deontic MDE Compiler Error]: PROHIBITION modality is incompatible with "
                    f"{rel} (use PREREQUISITE_BEFORE, MANDATORY_RESPONSE, MUTUAL_EXCLUSION, or UNARY_CONDITION).",
                )
    elif modality == "PERMISSION_RIGHT":
        if tpl == "Response":
            tpl = "Precedence"
        elif tpl == "Chain Response":
            tpl = "Chain Precedence"

    act_a = frame_dict.get("anchor_activity")
    act_b = frame_dict.get("consequent_activity")

    if open_vocab and baseless_status is None:
        if not act_a or not str(act_a).strip():
            return "COMPILE_ERROR", "[Deontic MDE Structural Error]: 'anchor_activity' must be a non-empty activity name."
        if tpl in BINARY_TEMPLATES:
            if not act_b or not str(act_b).strip():
                return "COMPILE_ERROR", f"[Deontic MDE Structural Error]: Binary template '{tpl}' requires a non-empty 'consequent_activity'."
            if str(act_a).strip() == str(act_b).strip():
                return "COMPILE_ERROR", f"[Deontic MDE Structural Error]: 'anchor_activity' and 'consequent_activity' cannot be identical ('{act_a}')."

    # Nếu là khung BASELESS/EXEMPT và thiếu act_b (hoặc tự lặp), chuẩn hóa an toàn về Existence đơn ngôi
    # (giữ nguyên act_a=None -> "None" để không tự hợp thức hóa Raw_Log_Executable_Rate cho điều khoản miễn trừ)
    if baseless_status is not None and (not act_b or act_b == act_a):
        tpl = "Existence"
        act_b = None
    if baseless_status is not None and act_a == "":
        act_a = None

    # Chuẩn hóa arity nếu là UNARY_CONDITION
    if tpl in UNARY_TEMPLATES:
        act_b = None

    guard_op = frame_dict.get("guard_operator") if attr_guard else None
    guard_val = frame_dict.get("guard_threshold") if attr_guard else None
    deadline_days = frame_dict.get("deadline_days")
    has_complete_guard = attr_guard is not None and guard_op is not None and guard_val is not None

    # Kiểm tra cấu trúc AST qua DeclareConstraintAST
    # (Với khung BASELESS/EXEMPT chưa đủ bộ ba thuộc tính, vẫn dựng AST an toàn để truyền baseless_reason sang Counterfactual Probe)
    try:
        ast_obj = DeclareConstraintAST(
            article_id=str(frame_dict.get("article_id", "")),
            template_name=tpl,  # type: ignore[arg-type]
            activation_activity=str(act_a),
            target_activity=str(act_b) if act_b else None,
            activation_attr=str(attr_guard) if (has_complete_guard or baseless_status is None) and attr_guard else None,
            activation_op=guard_op if (has_complete_guard or baseless_status is None) else None,
            activation_val=guard_val if (has_complete_guard or baseless_status is None) else None,
            time_min=0 if deadline_days is not None else None,
            time_max=int(deadline_days) if deadline_days is not None else None,
            time_unit="d" if deadline_days is not None else None,
        )
    except ValidationError as exc:
        err_msg = "; ".join(f"{'.'.join(str(loc) for loc in e['loc'])}: {e['msg']}" for e in exc.errors())
        return "COMPILE_ERROR", f"[Deontic MDE Structural Error]: {err_msg}"

    # 4. Nếu có process_schema (và không ở chế độ open_vocab): Kiểm tra Schema/Causal Attribute Availability & Behavioral Profile Consistency
    behavioral_advisory_warning: Optional[str] = None
    normative_override_applied: bool = False
    if process_schema is not None and not open_vocab and baseless_status is None:
        schema_validator = ProcessSchemaValidator(process_schema)
        ok_schema, schema_err = schema_validator.validate_ast(ast_obj, retrieved_chunk=retrieved_chunk)
        if not ok_schema:
            return "COMPILE_ERROR", str(schema_err)

        if behavioral_mode != "off":
            ok_bp, bp_err = check_behavioral_profile_grounding(ast_obj, process_schema)
            if not ok_bp:
                if behavioral_mode == "advisory":
                    if allow_behavioral_override:
                        behavioral_advisory_warning = str(bp_err)
                        normative_override_applied = True
                    else:
                        advisory_msg = (
                            f"[Behavioral Advisory Warning — Normative Verification Requested]: {bp_err} "
                            f"Verify against the statutory text: if this is an inverted activity/template error, repair it; "
                            f"if the statute explicitly mandates '{ast_obj.template_name}({ast_obj.activation_activity}, "
                            f"{ast_obj.target_activity})' despite widespread historical non-compliance in the log, "
                            f"re-affirm the exact same constraint to apply a Normative Priority Override."
                        )
                        return "BEHAVIORAL_ADVISORY", {
                            "warning": advisory_msg,
                            "signature": (
                                ast_obj.template_name,
                                ast_obj.activation_activity,
                                ast_obj.target_activity,
                            ),
                            "ast_preview": ast_obj.model_dump(),
                        }
                else:
                    return "COMPILE_ERROR", str(bp_err)

        if ast_obj.activation_attr is not None:
            raw_attr = ast_obj.activation_attr.strip()
            if raw_attr.startswith(("A.", "T.", "a.", "t.")):
                ast_obj = ast_obj.model_copy(update={"activation_attr": raw_attr[2:]})

    decl_line = ast_obj.to_declare4py_line()
    compiled_payload: Dict[str, Any] = {
        **ast_obj.model_dump(),
        "decl_line": decl_line,
        "deontic_modality": modality,
        "temporal_relation": rel,
        "deontic_status": baseless_status or "COMPILED_OK",
        "deontic_baseless_reason": baseless_reason,
    }
    if behavioral_advisory_warning is not None:
        compiled_payload["behavioral_advisory_warning"] = behavioral_advisory_warning
        compiled_payload["normative_override_applied"] = normative_override_applied
    if baseless_status is not None:
        return baseless_status, compiled_payload
    return "COMPILED_OK", compiled_payload


def validate_and_compile_deontic_or_ast(
    raw_response: Union[str, Dict[str, Any]],
    process_schema: Optional[Dict[str, Any]] = None,
    retrieved_chunk: Optional[Dict[str, Any]] = None,
    open_vocab: bool = False,
    extended_templates: bool = False,
    behavioral_mode: str = "strict",
    allow_behavioral_override: bool = False,
    warned_behavioral_signatures: Optional[set] = None,
) -> Tuple[bool, Union[Dict[str, Any], str]]:
    """
    Hàm tích hợp hỗ trợ đồng thời cả 2 định dạng đầu ra:
      1. Định dạng `DeonticNormativeFrame` (có `deontic_modality`, `temporal_relation`, `anchor_activity`).
      2. Định dạng `DeclareConstraintAST` (có `template_name`, `activation_activity`) để tương thích ngược
         với bộ kiểm thử và dữ liệu cache hiện có.
    """
    try:
        if isinstance(raw_response, str):
            clean_json = extract_json_payload(raw_response)
            data = json.loads(clean_json)
        elif isinstance(raw_response, dict):
            data = raw_response
        else:
            return False, f"[Deontic Syntax Error]: Unsupported payload type {type(raw_response).__name__}."
    except json.JSONDecodeError as exc:
        return False, f"[Deontic JSON Decode Error]: Output is not valid JSON ({exc})."

    # Trường hợp 1: Đầu ra là DeonticNormativeFrame
    if "deontic_modality" in data or "anchor_activity" in data or "temporal_relation" in data:
        # Nếu chưa phải trường hợp miễn trừ/missing attr thì kiểm tra schema DeonticNormativeFrame
        if not data.get("unsupported_by_text") and data.get("deontic_modality") != "EXEMPTION_OUT_OF_SCOPE":
            if data.get("attribute_guard") != UNMAPPED_ATTR_TOKEN:
                DeonticSchemaCls = build_constrained_deontic_schema(
                    process_schema,
                    open_vocab=open_vocab,
                    extended_templates=extended_templates,
                )
                try:
                    validated_frame = DeonticSchemaCls.model_validate(data)
                    data = validated_frame.model_dump()
                except ValidationError as exc:
                    error_details = "; ".join(
                        f"field '{'.'.join(str(loc) for loc in err['loc'])}': {err['msg']}"
                        for err in exc.errors()
                    )
                    return False, f"[Deontic Grammar-Constrained Schema Violation]: {error_details}"

        status, result = compile_deontic_to_declare4py(
            data,
            process_schema=process_schema,
            retrieved_chunk=retrieved_chunk,
            open_vocab=open_vocab,
            behavioral_mode=behavioral_mode,
            allow_behavioral_override=allow_behavioral_override,
        )
        if status == "BEHAVIORAL_ADVISORY" and isinstance(result, dict):
            sig = result.get("signature")
            if warned_behavioral_signatures is not None and sig in warned_behavioral_signatures:
                # LLM đã tái khẳng định cùng quy phạm chuẩn tắc sau cảnh báo -> áp dụng Normative Priority Override
                status, result = compile_deontic_to_declare4py(
                    data,
                    process_schema=process_schema,
                    retrieved_chunk=retrieved_chunk,
                    open_vocab=open_vocab,
                    behavioral_mode=behavioral_mode,
                    allow_behavioral_override=True,
                )
            else:
                if warned_behavioral_signatures is not None and sig is not None:
                    warned_behavioral_signatures.add(sig)
                return False, str(result.get("warning", "Behavioral Advisory Warning"))
        if status in ("COMPILED_OK", "BASELESS_OR_EXEMPT", "BASELESS_MISSING_ATTR"):
            assert isinstance(result, dict)
            return True, result
        return False, str(result)

    # Trường hợp 2: Đầu ra là DeclareConstraintAST (tương thích ngược)
    if open_vocab or process_schema is None:
        from src.mde.constraint_ast import validate_declare_ast

        ok_ast, res_ast = validate_declare_ast(data)
        if not ok_ast:
            return False, str(res_ast)
        assert isinstance(res_ast, DeclareConstraintAST)
        if res_ast.target_activity is not None and res_ast.target_activity == res_ast.activation_activity:
            return False, f"[Deontic MDE Structural Error]: Self-loop '{res_ast.activation_activity}'."
        return True, res_ast.model_dump()

    from src.mde.typing_environment import validate_ast_against_process_schema as _validate_direct_ast

    ok_schema, res_schema = _validate_direct_ast(data, process_schema, retrieved_chunk)
    if not ok_schema:
        return False, str(res_schema)

    assert isinstance(res_schema, DeclareConstraintAST)
    if behavioral_mode != "off":
        ok_bp, bp_err = check_behavioral_profile_grounding(res_schema, process_schema)
        if not ok_bp:
            sig = (res_schema.template_name, res_schema.activation_activity, res_schema.target_activity)
            if behavioral_mode == "advisory":
                already_warned = allow_behavioral_override or (
                    warned_behavioral_signatures is not None and sig in warned_behavioral_signatures
                )
                if already_warned:
                    out_d = res_schema.model_dump()
                    out_d["behavioral_advisory_warning"] = str(bp_err)
                    out_d["normative_override_applied"] = True
                    return True, out_d
                if warned_behavioral_signatures is not None:
                    warned_behavioral_signatures.add(sig)
                return False, (
                    f"[Behavioral Advisory Warning — Normative Verification Requested]: {bp_err} "
                    f"Re-affirm the same constraint if explicitly mandated by the statute to apply Normative Priority Override."
                )
            return False, f"- [Behavioral Compiler Error]: {bp_err}"

    return True, res_schema.model_dump()
