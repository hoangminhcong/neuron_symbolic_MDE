import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd
import pm4py

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


BPIC2017_ACTIVITY_DESCRIPTIONS: Dict[str, str] = {
    "A_Create Application": "Application state milestone logged when a new loan application record is first created.",
    "A_Concept": "Application state milestone recorded during initial concept and draft intake.",
    "A_Accepted": "Application state milestone indicating formal intake acceptance into active credit processing.",
    "A_Complete": "Application state milestone recorded when application workflow submission reaches completion.",
    "A_Validating": "Application state milestone indicating formal back-office application validation status.",
    "A_Pending": "Application state milestone indicating final approval and readiness for disbursement.",
    "A_Denied": "Application state milestone recorded when the loan application is declined.",
    "A_Cancelled": "Application state milestone recorded when the loan application is closed as cancelled.",
    "A_Incomplete": "Application state milestone indicating missing items or incomplete verification files.",
    "A_Submitted": "Application state milestone logged when an online application is submitted into workflow.",
    "O_Create Offer": "Offer lifecycle event logged when a loan offer record is drafted with financial terms.",
    "O_Created": "Offer lifecycle event logged when the finalized offer document is persisted in the system.",
    "O_Sent (mail and online)": "Offer dispatch event logged when an offer is sent via postal mail and online portal.",
    "O_Sent (online only)": "Offer dispatch event logged when an offer is sent via the online portal only.",
    "O_Returned": "Offer lifecycle event logged when a signed/returned offer response arrives from the customer.",
    "O_Accepted": "Offer lifecycle event logged when the loan offer is marked accepted.",
    "O_Refused": "Offer lifecycle event logged when the loan offer is marked declined.",
    "O_Cancelled": "Offer lifecycle event logged when the loan offer is marked cancelled.",
    "W_Validate application": "Human officer work-item task (repeatable staff activity) for reviewing files/documents during post-offer verification.",
    "W_Complete application": "Human officer work-item task (repeatable staff activity) for filling in application intake fields.",
    "W_Call after offers": "Human officer work-item task for outbound follow-up calls after offers are sent.",
    "W_Call incomplete files": "Human officer work-item task for calling applicants regarding missing documents.",
    "W_Handle leads": "Human officer work-item task for processing incoming leads.",
    "W_Assess potential fraud": "Human officer work-item task for reviewing flagged anomaly or fraud alerts.",
    "W_Personal Loan collection": "Human officer work-item task for personal loan collection follow-up.",
    "W_Shortened completion ": "Human officer work-item task for shortened completion processing.",
}


def load_bpic2017_dataframe(
    xes_path: Union[str, Path],
    parquet_cache_path: Optional[Union[str, Path]] = None,
    use_cache: bool = True,
) -> pd.DataFrame:
    """
    Đọc file BPI Challenge 2017 (.xes) bằng pm4py và hỗ trợ lưu/đọc bộ nhớ đệm Parquet
    để tăng tốc cho các giai đoạn suy luận phía sau.
    """
    xes_path = Path(xes_path)
    if parquet_cache_path is not None:
        parquet_cache_path = Path(parquet_cache_path)

    if use_cache and parquet_cache_path and parquet_cache_path.exists():
        print(f"Đang đọc Event Log từ bộ nhớ đệm Parquet: {parquet_cache_path} ...")
        df = pd.read_parquet(parquet_cache_path)
        if "time:timestamp" in df.columns:
            df["time:timestamp"] = pd.to_datetime(df["time:timestamp"], utc=True)
        return df

    if not xes_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file XES tại: {xes_path}")

    print(f"Đang đọc file XES bằng pm4py: {xes_path} ...")
    df = pm4py.read_xes(str(xes_path))

    if parquet_cache_path is not None:
        try:
            parquet_cache_path.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(parquet_cache_path, index=False)
            print(f"Đã lưu bản đệm Parquet tại: {parquet_cache_path}")
        except Exception as exc:
            print(f"Cảnh báo: Không thể lưu cache Parquet ({exc})")

    return df


def compute_declare_behavioral_profile(
    df: pd.DataFrame,
    min_support_occ: int = 100,
    min_support_cases_for_occ: int = 50,
    min_support_cases: int = 100,
    min_support_prohibition: int = 1000,
) -> Dict[str, Any]:
    """
    Khai phá Hồ sơ Hành vi Đầy đủ theo Ngữ nghĩa DECLARE (DECLARE-Faithful Behavioral Profile):
      - Unary / Boundary (`Init`, `End`, `AtMostOne`, `Existence`, `Absence`): tỷ lệ đầu/cuối vết, số lần <= 1, độ phủ vết.
      - Occurrence-level Precedence & Chain Precedence: đánh giá trên TOÀN BỘ lần xuất hiện của B (bao gồm cả vết chỉ có B).
      - Occurrence-level Response & Chain Response: đánh giá trên TOÀN BỘ lần xuất hiện của A (xử lý chính xác vết lặp B->A->B).
      - Purely Unordered Co-Existence & Not Co-Existence: P_co(B|A) và P_co(A|B) tách biệt hoàn toàn khỏi thứ tự thời gian.
    Mọi trigger đều gắn ngưỡng hỗ trợ mẫu số tối thiểu (min_support_occ, min_support_prohibition).
    """
    if df.empty or "case:concept:name" not in df.columns or "concept:name" not in df.columns:
        return {
            "total_cases": 0,
            "min_support_occ": min_support_occ,
            "min_support_prohibition": min_support_prohibition,
            "unary_stats": {},
            "pair_stats": {},
        }

    work_df = df[["case:concept:name", "concept:name", "time:timestamp"]].copy()
    work_df["time:timestamp"] = pd.to_datetime(work_df["time:timestamp"], utc=True)
    work_df = work_df.sort_values(["case:concept:name", "time:timestamp"], kind="mergesort").reset_index(drop=True)

    acts = sorted(work_df["concept:name"].dropna().unique().tolist())
    act_to_idx = {a: i for i, a in enumerate(acts)}
    k = len(acts)
    act_codes = work_df["concept:name"].map(act_to_idx).to_numpy(dtype=np.int32)
    case_ids, case_starts = np.unique(work_df["case:concept:name"].to_numpy(), return_index=True)
    total_cases = len(case_ids)
    case_ends = np.append(case_starts[1:], len(work_df))

    cases_present = np.zeros(k, dtype=np.int64)
    occ_total = np.zeros(k, dtype=np.int64)
    init_count = np.zeros(k, dtype=np.int64)
    end_count = np.zeros(k, dtype=np.int64)
    at_most_one_cases = np.zeros(k, dtype=np.int64)
    co_cases = np.zeros((k, k), dtype=np.int64)
    resp_sat = np.zeros((k, k), dtype=np.int64)
    prec_sat = np.zeros((k, k), dtype=np.int64)
    ch_resp_sat = np.zeros((k, k), dtype=np.int64)
    ch_prec_sat = np.zeros((k, k), dtype=np.int64)

    for s, e in zip(case_starts, case_ends):
        seq = act_codes[s:e]
        seq_len = len(seq)
        if seq_len == 0:
            continue
        init_count[seq[0]] += 1
        end_count[seq[-1]] += 1
        counts = np.bincount(seq, minlength=k)
        present = counts > 0
        cases_present += present
        occ_total += counts
        at_most_one_cases += (counts <= 1)
        p_idx = np.flatnonzero(present)
        co_cases[np.ix_(p_idx, p_idx)] += 1

        if seq_len > 1:
            a_prev = seq[:-1]
            b_next = seq[1:]
            np.add.at(ch_resp_sat, (a_prev, b_next), 1)
            np.add.at(ch_prec_sat, (a_prev, b_next), 1)

        first_pos: Dict[int, int] = {}
        last_pos: Dict[int, int] = {}
        for pos, code in enumerate(seq):
            c = int(code)
            if c not in first_pos:
                first_pos[c] = pos
            last_pos[c] = pos

        p_list = list(first_pos.keys())
        for pos, code in enumerate(seq):
            c = int(code)
            for other in p_list:
                if pos < last_pos[other]:
                    resp_sat[c, other] += 1
                if pos > first_pos[other]:
                    prec_sat[other, c] += 1

    unary_stats: Dict[str, Dict[str, Any]] = {}
    for i, a in enumerate(acts):
        ca = int(cases_present[i])
        oa = int(occ_total[i])
        unary_stats[a] = {
            "cases": ca,
            "occ": oa,
            "case_rate": round(ca / float(max(total_cases, 1)), 4),
            "init_rate": round(int(init_count[i]) / float(max(total_cases, 1)), 4),
            "end_rate": round(int(end_count[i]) / float(max(total_cases, 1)), 4),
            "at_most_one_rate": round(int(at_most_one_cases[i]) / float(max(total_cases, 1)), 4),
        }

    pair_stats: Dict[str, Dict[str, Any]] = {}
    for i, a in enumerate(acts):
        ca = int(cases_present[i])
        oa = int(occ_total[i])
        if oa == 0:
            continue
        for j, b in enumerate(acts):
            if i == j:
                continue
            cb = int(cases_present[j])
            ob = int(occ_total[j])
            if ob == 0:
                continue
            co_c = int(co_cases[i, j])
            pair_stats[f"{a}||{b}"] = {
                "occ_a": oa,
                "occ_b": ob,
                "cases_a": ca,
                "cases_b": cb,
                "co_cases": co_c,
                "sup_prec": round(int(prec_sat[i, j]) / float(ob), 4),
                "sup_resp": round(int(resp_sat[i, j]) / float(oa), 4),
                "sup_ch_prec": round(int(ch_prec_sat[i, j]) / float(ob), 4),
                "sup_ch_resp": round(int(ch_resp_sat[i, j]) / float(oa), 4),
                "p_b_given_a": round(co_c / float(max(ca, 1)), 4),
                "p_a_given_b": round(co_c / float(max(cb, 1)), 4),
            }

    return {
        "total_cases": total_cases,
        "min_support_occ": min_support_occ,
        "min_support_cases_for_occ": min_support_cases_for_occ,
        "min_support_cases": min_support_cases,
        "min_support_prohibition": min_support_prohibition,
        "min_support_prohibition_occ": min_support_prohibition,
        "min_support_prohibition_cases": min_support_prohibition,
        "unary_stats": unary_stats,
        "pair_stats": pair_stats,
    }


def compute_behavioral_profile_matrix(
    df: pd.DataFrame,
    dfg: Dict[Tuple[str, str], int],
) -> Dict[str, Any]:
    """
    Tính toán Ma trận Quan hệ Hành vi (Behavioral Profile Matrix) từ Event Log:
      1. strict_causal_pairs: Các cặp sự kiện (A, B) có quan hệ thứ tự nhân quả trong hồ sơ thực tế
         kèm xác suất chuyển tiếp P(B|A), P(A|B), tỷ lệ thứ tự bất đối xứng (order_ratio) và
         khoảng thời gian trung vị median_days.
      2. mutually_exclusive_pairs: Các cặp sự kiện (A, B) xung khắc (tỷ lệ đồng xuất hiện <= 1%).
    Hoàn toàn dựa trên thống kê dữ liệu quy trình, không chứa bất kỳ quy tắc viết cứng nào.
    """
    if df.empty or "case:concept:name" not in df.columns or "concept:name" not in df.columns:
        return {"strict_causal_pairs": [], "mutually_exclusive_pairs": []}

    work_df = df[["case:concept:name", "concept:name", "time:timestamp"]].copy()
    work_df["time:timestamp"] = pd.to_datetime(work_df["time:timestamp"], utc=True)
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    work_df["_ts_sec"] = (work_df["time:timestamp"] - epoch).dt.total_seconds()

    # Ma trận thời điểm xuất hiện đầu tiên của mỗi hoạt động trên từng hồ sơ (n_cases x n_activities)
    first_ts_df = (
        work_df.groupby(["case:concept:name", "concept:name"], sort=False)["_ts_sec"]
        .min()
        .unstack()
    )
    total_cases = len(first_ts_df)
    min_support = max(2, int(total_cases * 0.02))

    act_names = list(first_ts_df.columns)
    ts_mat = first_ts_df.to_numpy(dtype=float)
    has_mat = ~np.isnan(ts_mat)
    case_counts = has_mat.sum(axis=0)

    strict_causal_pairs: List[Dict[str, Any]] = []
    mutually_exclusive_pairs: List[Dict[str, Any]] = []

    for i, act_a in enumerate(act_names):
        count_a = int(case_counts[i])
        if count_a < min_support:
            continue
        for j, act_b in enumerate(act_names):
            if i == j:
                continue
            count_b = int(case_counts[j])
            if count_b < min_support:
                continue

            co_mask = has_mat[:, i] & has_mat[:, j]
            co_count = int(co_mask.sum())

            # Kiểm tra loại trừ lẫn nhau (Mutual Exclusion) một chiều i < j để không trùng lặp
            if i < j:
                co_ratio = co_count / float(min(count_a, count_b))
                if co_ratio <= 0.01:
                    mutually_exclusive_pairs.append(
                        {
                            "act_a": act_a,
                            "act_b": act_b,
                            "cases_a": count_a,
                            "cases_b": count_b,
                            "co_occurrence_cases": co_count,
                            "co_occurrence_rate": round(co_ratio, 4),
                        }
                    )

            if co_count < min_support:
                continue

            a_before_b_mask = co_mask & (ts_mat[:, i] <= ts_mat[:, j])
            a_before_b_count = int(a_before_b_mask.sum())
            order_ratio = a_before_b_count / float(co_count)

            # Nếu A xảy ra trước B trong >= 90% số hồ sơ đồng xuất hiện
            if order_ratio >= 0.90:
                deltas_days = (ts_mat[a_before_b_mask, j] - ts_mat[a_before_b_mask, i]) / 86400.0
                median_days = round(float(np.median(deltas_days)), 2) if len(deltas_days) > 0 else 0.0
                direct_count = int(dfg.get((act_a, act_b), 0))
                strict_causal_pairs.append(
                    {
                        "from": act_a,
                        "to": act_b,
                        "co_occurrence_cases": co_count,
                        "order_ratio": round(order_ratio, 4),
                        "prob_to_given_from": round(a_before_b_count / float(count_a), 4),
                        "prob_from_given_to": round(a_before_b_count / float(count_b), 4),
                        "direct_dfg_count": direct_count,
                        "median_days": median_days,
                    }
                )

    # Giữ cả nhóm Direct-DFG cao (phục vụ Chain) lẫn nhóm Eventually-Follows bất biến (phục vụ Precedence/Response
    # ngay cả khi có event trung gian như W_* chen giữa khiến direct_dfg_count = 0).
    direct_ranked = sorted(
        strict_causal_pairs,
        key=lambda x: (x["direct_dfg_count"], x["co_occurrence_cases"]),
        reverse=True,
    )
    eventual_ranked = sorted(
        [
            p for p in strict_causal_pairs
            if p["order_ratio"] >= 0.95 and p["prob_from_given_to"] >= 0.90
        ],
        key=lambda x: (x["co_occurrence_cases"], x["order_ratio"], -x["median_days"]),
        reverse=True,
    )
    merged_pairs: List[Dict[str, Any]] = []
    seen_edges: set[Tuple[str, str]] = set()
    for p in direct_ranked[:40] + eventual_ranked[:80]:
        edge_key = (p["from"], p["to"])
        if edge_key not in seen_edges:
            seen_edges.add(edge_key)
            merged_pairs.append(p)
    merged_pairs.sort(
        key=lambda x: (x["direct_dfg_count"], x["co_occurrence_cases"]),
        reverse=True,
    )

    mutually_exclusive_pairs.sort(
        key=lambda x: (x["co_occurrence_rate"], -(x["cases_a"] + x["cases_b"]))
    )

    declare_profile = compute_declare_behavioral_profile(df)

    return {
        "total_cases": total_cases,
        "min_support_cases": min_support,
        "strict_causal_pairs": merged_pairs[:110],
        "mutually_exclusive_pairs": mutually_exclusive_pairs[:20],
        "declare_profile": declare_profile,
    }


def extract_bpic2017_schema(
    xes_path: Union[str, Path],
    output_schema_path: Union[str, Path],
    parquet_cache_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Phần 1B: Trích xuất Lược đồ Quy trình (Process Metamodel / Typing Environment Γ)
    từ BPI_Challenge_2017.xes sang process_schema.json.
    """
    output_schema_path = Path(output_schema_path)

    # 1. Đọc file XES bằng pm4py (trả về DataFrame chuẩn của pm4py)
    df = load_bpic2017_dataframe(xes_path, parquet_cache_path=parquet_cache_path)

    # 2. Trích xuất danh mục Hoạt động (Activities) gom theo phân hệ (EventOrigin)
    activities_by_origin: Dict[str, list] = {}
    if "EventOrigin" in df.columns:
        for origin, group in df.groupby("EventOrigin"):
            activities_by_origin[str(origin)] = sorted(
                group["concept:name"].dropna().unique().tolist()
            )

    all_activities = sorted(df["concept:name"].dropna().unique().tolist())

    # 3. Trích xuất Kiểu dữ liệu & Miền hoạt động áp dụng của các Thuộc tính (Process Schema)
    case_attributes: Dict[str, Dict[str, Any]] = {}
    event_attributes: Dict[str, Dict[str, Any]] = {}
    for col in df.columns:
        non_null_series = df[col].dropna()
        dtype_str = str(non_null_series.dtype).lower()
        unique_vals = non_null_series.unique()[:3]
        samples = [str(v) for v in unique_vals]

        is_bool_col = (
            "bool" in dtype_str
            or (len(samples) > 0 and set(samples).issubset({"True", "False"}))
        )
        mapped_type = (
            "Boolean" if is_bool_col else
            "Float" if "float" in dtype_str else
            "Integer" if "int" in dtype_str else
            "Timestamp" if ("datetime" in dtype_str or "timestamp" in dtype_str) else
            "String"
        )

        if col.startswith("case:"):
            case_attributes[col] = {"type": mapped_type, "samples": samples}
        else:
            applicable_acts = (
                sorted(df.loc[df[col].notna(), "concept:name"].dropna().unique().tolist())
                if "concept:name" in df.columns and col != "concept:name"
                else all_activities
            )
            event_attributes[col] = {
                "type": mapped_type,
                "samples": samples,
                "applicable_activities": applicable_acts,
            }

    # 4. Lọc các hồ sơ đã hoàn tất (có trạng thái kết thúc A_Pending / A_Cancelled / A_Denied) theo giả định hậu kiểm
    terminal_acts = {"A_Pending", "A_Cancelled", "A_Denied"}
    raw_total_cases = int(df["case:concept:name"].nunique()) if "case:concept:name" in df.columns else 0
    if "case:concept:name" in df.columns and "concept:name" in df.columns:
        completed_case_ids = set(df.loc[df["concept:name"].isin(terminal_acts), "case:concept:name"].unique())
        completed_df = df[df["case:concept:name"].isin(completed_case_ids)].copy()
        completed_cases_used = int(len(completed_case_ids))
        filtered_incomplete_cases = raw_total_cases - completed_cases_used
    else:
        completed_df = df
        completed_cases_used = raw_total_cases
        filtered_incomplete_cases = 0

    # Khám phá các cặp sự kiện nối tiếp phổ biến (Directly-Follows Graph) trên tập hồ sơ đã hoàn tất
    dfg, start_acts, end_acts = pm4py.discover_dfg(completed_df)
    # Chỉ giữ lại các cặp chuyển trạng thái xuất hiện >= 500 lần để lọc nhiễu
    frequent_transitions = [
        {"from": k[0], "to": k[1], "count": int(v)}
        for k, v in sorted(dfg.items(), key=lambda x: x[1], reverse=True)
        if v >= 500 and k[0] != k[1]
    ][:30]

    # 5. Tính Ma trận Quan hệ Hành vi trên tập hồ sơ đã hoàn tất
    behavioral_profile = compute_behavioral_profile_matrix(completed_df, dfg)

    schema: Dict[str, Any] = {
        "dataset": "BPI Challenge 2017 (Consumer Loan Process)",
        "trace_completion_filter": {
            "raw_total_cases": raw_total_cases,
            "filtered_incomplete_cases": filtered_incomplete_cases,
            "completed_cases_used": completed_cases_used,
            "terminal_activities": sorted(terminal_acts),
        },
        "activity_aliases": {},
        "activity_descriptions": BPIC2017_ACTIVITY_DESCRIPTIONS,
        "valid_activities": all_activities,
        "activities_by_origin": activities_by_origin,
        "case_attributes": case_attributes,
        "event_attributes": event_attributes,
        "start_activities": list(start_acts.keys()),
        "end_activities": list(end_acts.keys()),
        "frequent_transitions": frequent_transitions,
        "behavioral_profile": behavioral_profile,
    }

    output_schema_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_schema_path, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)
    print(f"Đã xuất Process Schema ra {output_schema_path}")
    return schema


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[2]
    default_xes = project_root / "datasets" / "BPI Challenge 2017.xes"
    default_output = project_root / "data" / "processed" / "process_schema.json"
    default_cache = project_root / "data" / "interim" / "bpic2017_events.parquet"
    extract_bpic2017_schema(default_xes, default_output, parquet_cache_path=default_cache)
