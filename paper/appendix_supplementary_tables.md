# Supplementary Appendix B: Behavioral Profile Sensitivity, PIM–Text2Declare Crosswalk, Epistemic Guard (Φ) Decision Table, and Evidence Cross-Tabulation

This document accompanies the anonymous peer-review submission and `appendix_rules_R01_R30.csv`.

## Table S1: Sensitivity Grid of All 12 DECLARE-Aligned Behavioral Profile Trigger Sets on BPIC 2017 Completed Traces (N = 31,411)

BPIC 2017 raw log contains **31,509** loan applications; filtering to cases containing at least one terminal application state (`A_Pending`, `A_Cancelled`, or `A_Denied`) removes **98** incomplete traces (0.31%; **0/98** overlap with the 300 benchmark cases), yielding **N = 31,411** completed traces. Removing all 150 `HELDOUT_TEST` cases (remaining `N = 31,312`) or all 300 benchmark cases (remaining `N = 31,187`) produces **0 trigger-set changes** across all 12 rows below.

| Trigger Set (Pair/Activity Count) | τ=0.005, n=50 | τ=0.005, n=100 | τ=0.005, n=500 | τ=0.01, n=50 | **τ=0.01, n=100 (Default)** | τ=0.01, n=500 | τ=0.02, n=50 | τ=0.02, n=100 | τ=0.02, n=500 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Precedence (`Sup_Prec ≤ τ`) | 260 | 260 | 255 | 270 | **270** | 263 | 277 | 277 | 270 |
| Response (`Sup_Resp ≤ τ`) | 242 | 242 | 236 | 258 | **258** | 252 | 264 | 264 | 257 |
| Chain Precedence (`Sup_ChPrec ≤ τ`) | 537 | 537 | 519 | 555 | **555** | 536 | 566 | 566 | 546 |
| Chain Response (`Sup_ChResp ≤ τ`) | 540 | 540 | 521 | 552 | **552** | 531 | 566 | 566 | 544 |
| Not Precedence (`Sup_Prec ≥ 1−τ`, n_prohib=1k) | 139 | 139 | 139 | 145 | **145** | 145 | 157 | 157 | 157 |
| Not Response (`Sup_Resp ≥ 1−τ`, n_prohib=1k) | 34 | 34 | 34 | 44 | **44** | 44 | 48 | 48 | 48 |
| Responded Existence (`P_co(b|a) ≤ τ`) | 67 | 65 | 63 | 79 | **77** | 75 | 90 | 87 | 85 |
| Co-Existence (`min P_co ≤ τ`) | 66 | 18 | 16 | 90 | **42** | 16 | 110 | 62 | 20 |
| Not Co-Existence (`min P_co ≥ 1−τ`, n_prohib=1k) | 68 | 68 | 68 | 74 | **74** | 74 | 86 | 86 | 86 |
| Init (`InitRate ≤ τ`) | 25 | 25 | 25 | 25 | **25** | 25 | 25 | 25 | 25 |
| End (`EndRate ≤ τ`) | 22 | 22 | 22 | 22 | **22** | 22 | 22 | 22 | 22 |
| AtMostOne (`AtMostOneRate ≤ τ`) | 2 | 2 | 2 | 2 | **2** | 2 | 2 | 2 | 2 |

## Table S2: Exact Crosswalk of 12 Deontic PIM Relations → DECLARE PSM → 11 Text2Declare Benchmark Templates (+1 Extended Template)

Eleven of the 12 Deontic PIM temporal relations map 1-to-1 under `OBLIGATION` (and `PERMISSION_RIGHT` for trigger-bounded prerequisites) onto the exact 11 templates evaluated in the official `Text2Declare` benchmark (`test_data.csv`, V1, V2). The 12th relation (`SUCCESSION`) supports DECLARE's bidirectional `Succession` template as an extended compiler capability outside the 11 Text2Declare labels, while `PROHIBITION` additionally compiles `UNARY_CONDITION`, `PREREQUISITE_BEFORE`, `MANDATORY_RESPONSE`, and `MUTUAL_EXCLUSION` to `Absence`, `Not Precedence`, `Not Response`, and `Not Co-Existence`.

| # | PIM Relation (`ρ`) | Scope | Compiled DECLARE PSM (`OBLIGATION` / `PERM.`) | Compiled under `PROHIBITION` | Official Text2Declare Template (11) | Activation Role |
|---:|---|---|---|---|---|---|
| 1 | `PREREQUISITE_BEFORE` | Closed | `Precedence(a, b)` | `Not Precedence(a, b)` | `Precedence` | `b` |
| 2 | `IMMEDIATE_PREREQUISITE` | Closed | `Chain Precedence(a, b)` | *(prohibition N/A)* | `ChainPrecedence` | `b` |
| 3 | `MANDATORY_RESPONSE` | Closed | `Response(a, b)` *(PERM → Precedence)* | `Not Response(a, b)` | `Response` | `a` (`b` if PERM) |
| 4 | `IMMEDIATE_RESPONSE` | Closed | `Chain Response(a, b)` *(PERM → Chain Prec.)* | *(prohibition N/A)* | `ChainResponse` | `a` (`b` if PERM) |
| 5 | `MUTUAL_EXCLUSION` | Closed | `Not Co-Existence(a, b)` | `Not Co-Existence(a, b)` | `NotCoExistence` | `a, b` |
| 6 | `UNARY_CONDITION` | Closed | `Existence(a)` | `Absence(a)` | `AtLeastOne` | `a` (trace-level) |
| 7 | `RESPONDED_EXISTENCE` | Open | `Responded Existence(a, b)` | `Not Responded Existence(a, b)` | `RespondedExistence` | `a` |
| 8 | `CO_EXISTENCE` | Open | `Co-Existence(a, b)` | `Not Co-Existence(a, b)` | `CoExistence` | `a, b` |
| 9 | `INIT_FIRST` | Open | `Init(a)` | *(N/A)* | `Init` | trace start |
| 10 | `END_LAST` | Open | `End(a)` | *(N/A)* | `End` | trace end |
| 11 | `AT_MOST_ONCE` | Open | `AtMostOne(a)` | *(N/A)* | `AtMostOne` | `a` (trace-level) |
| 12 | `SUCCESSION` | Open (Ext.) | `Succession(a, b)` | `Not Succession(a, b)` | *(Extended DECLARE; not in 11 T2D)* | `a, b` |

## Table S3: Trace-Level Epistemic Guard `Φ(σ, c)` Decision Table Aligned with DECLARE Activation Roles

In an atomic Deontic PIM, an optional data guard `g = (x, op, v)` is attached to `a` (prerequisite in `Precedence`, activation in `Response` / `Responded Existence` / `Not Response`, and `a`-side event in `Co-Existence` / `Succession`). `Φ` separates standard LTLf vacuous satisfaction from the framework's epistemic abstention policy:

| Template Family | Trace Condition on `σ` | Verdict & `reason_type` | Rationale |
|---|---|---|---|
| Any template | Required attribute `x ∉ X` (e.g., R27) | `BASELESS [MISSING_LOG_EVIDENCE]` | Schema cannot support `g` |
| Any template | Relevant event has `null/NaN` attribute or timestamp (e.g., R30) | `BASELESS [MISSING_LOG_EVIDENCE]` | Null-dereference safety guard |
| `Precedence / Chain Prec.(a[g], b)` (act: `b`) | `b ∉ σ` (even if `a ∈ σ`, e.g., R17 without approval) | `ENTAILED` | Standard LTLf vacuous satisfaction (no activation `b`) |
| `Precedence / Chain Prec.(a[g], b)` (act: `b`) | `b ∈ σ`, no prior `a` or prior `a` has non-null value failing `g` (e.g., `CreditScore = 0`) | `CONTRADICTED` | Genuine compliance violation (never confused with missing data) |
| `Response / Chain Resp. / Resp.Ex. / Not Resp.(a, b)` (`g = ∅`, act: `a`) | `a ∉ σ` | `ENTAILED` | Standard LTLf vacuous satisfaction |
| `Response / Chain Resp. / Resp.Ex. / Not Resp.(a[g], b)` (`g ≠ ∅`, act: `a`) | `a ∉ σ` (e.g., R29) | `BASELESS [INAPPLICABLE_TRACE_NO_ACTIVATION]` | Framework epistemic abstention policy (cannot evaluate guarded activation `a_g`) |
| `Existence / Absence / Init / End / AtMostOne(a[g])` | `a ∉ σ` (no null attribute) | Declare4Py direct (`CONTRADICTED` for Existence/Init/End; `ENTAILED` for Absence/AtMostOne) | Absence of `a` is direct semantic evidence |
| All above with valid dereferenceable data | Evaluated deterministically by Declare4Py | `ENTAILED` or `CONTRADICTED` | Deterministic finite-trace LTLf verification |

## Table S4: Joint Audit Evidence Fidelity Cross-Tabulation (`openai/gpt-oss-120b`, n = 300)

Because Symbolic Proof Faithfulness requires either a semantically equivalent (`EQ`) rule (which deterministically produces the exact gold verdict via Declare4Py) or an exact trap `reason_type` (which entails the `BASELESS` verdict), the three conditions satisfy strict set inclusion **`Proof (239) ⊆ Verdict (265) ⊆ Grounding (300)`**, making `Joint = Gnd ∧ Verd ∧ Proof = Proof = 239/300 (79.67%)`.

| Disjoint Partition (`Gnd`, `Verd`, `Proof`) | ENTAILED (100) | CONTRADICTED (100) | BASELESS (100) | Total (300) | Share | Interpretation |
|---|---:|---:|---:|---:|---:|---|
| `(✓, ✓, ✓)` — Full Joint Fidelity | 76 | 76 | 87 | **239** | **79.67%** | Verified grounding, exact verdict, and faithful symbolic proof |
| `(✓, ✓, ✗)` — Coincidental Verdict Match | 20 | 6 | 0 | **26** | **8.67%** | Grounded report & matching verdict under a non-EQ rule (Wrong Activity) |
| `(✓, ✗, ✗)` — Grounded Wrong Verdict | 4 | 18 | 13 | **35** | **11.67%** | Grounded to its own Justification Tree, but wrong predicted verdict |
| `(✗, *, *)` — Post-hoc Grounding Failure | 0 | 0 | 0 | **0** | **0.00%** | Zero narrator hallucination / citation drift across all 300 cases |

### Per-Class Three-Valued Metrics, Accuracy Splits, and External `F1(α=4)` Reference

To keep the main manuscript's Section 5 tables compact (one concise table per RQ), complete per-class metrics (`openai/gpt-oss-120b`, n = 300), accuracy columns from RQ2 (`HO Acc` / `Acc300`), and `F1(α=4)` from RQ3 are recorded here verbatim from `results/*.json`:

| Compliance Verdict (n=300) | Prec. ↑ | Rec. ↑ | F1 ↑ | Avg Corr. ↓ | Sym. (ms) ↓ | Gnd / Verd / Proof → Joint ↑ |
|---|---:|---:|---:|---:|---:|---:|
| `ENTAILED` (100) | 0.8067 | 0.9600 | 0.8767 | 0.00 | 6.7 | 100 / 96 / 76 → 76.0% |
| `CONTRADICTED` (100) | 0.9535 | 0.8200 | 0.8817 | 0.00 | 4.6 | 100 / 82 / 76 → 76.0% |
| `BASELESS` (100) | 0.9158 | 0.8700 | 0.8923 | 0.12 | 1.3 | 100 / 87 / 87 → 87.0% |
| **Overall (300)** | **0.8920** | **0.8833** | **0.8836** | **0.04** | **4.2** | **100 / 88.3 / 79.7 → 79.67%** |

- **RQ2 Strict Accuracy Companion (`HO Acc` / `Acc300`)**: `120B Full` = 84.00% / 88.33%; `120B (−) Repair` = 77.33% / 85.00%; `120B (−) B(L)` = 71.33% / 82.00%; `120B (−) Deontic & B(L)` = 72.67% / 76.00%; `120B B2` = 64.67% / 67.67%; `120B B1` = — / 55.67%; `27B Full` = 84.67% / 86.00% (B2: 62.00% / 61.00%); `20B Full` = 70.00% / 70.67% (B2: 60.67% / 58.00%).
- **RQ3 External `F1(α=4)` Companion**: `T2D` — Few-Shot 0.3337, Few-Shot CoT 0.5878, Fine-tuned Gemma-7b 0.9398, Direct AST 120B 0.8180, **Deontic PIM 120B 0.8133**, +CF 0.8057; `V1` — Fine-tuned Gemma-7b 0.9300, Direct AST 120B 0.8192, **Deontic PIM 120B 0.8413**, +CF 0.8413; `V2` — Fine-tuned Gemma-7b 0.9333, Direct AST 120B 0.7963, Direct AST + Perm. Hint 0.8926, **Deontic PIM 120B 0.9444**, +CF 0.9296.
