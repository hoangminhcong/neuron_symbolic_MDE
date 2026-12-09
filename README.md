# Behavior-Aware Deontic MDE and Counterfactual Validation for Business Process Compliance Checking

A neuro-symbolic, Model-Driven Engineering (MDE) framework for automated post-mortem business process compliance checking from statutory text over real-world event logs.

The pipeline decouples statutory norm extraction from temporal-logic compilation via an intermediate **Deontic Platform-Independent Model (Deontic PIM)**, guides compilation with an untimed, **DECLARE-aligned Process Behavioral Profile** $B(L)$ under an **Advisory Normative Priority Override**, falsifies faulty rules via a **Numeric & Unit Entity Guard** and **Counterfactual Trace Mutation Probing** inside a CEGIS-inspired bounded repair loop ($\le 5$ rounds), and enforces activation-aligned three-valued epistemic safety ($\Phi$) with **Joint Audit Evidence Fidelity** verification.

- **Manuscript (Springer LNCS, 12 pages)**:
  - English: [`paper/Springer_LNCS_Paper.pdf`](paper/Springer_LNCS_Paper.pdf) · [`paper/Springer_LNCS_Paper.docx`](paper/Springer_LNCS_Paper.docx)
  - Vietnamese: [`paper/Springer_LNCS_Paper_VI.pdf`](paper/Springer_LNCS_Paper_VI.pdf) · [`paper/Springer_LNCS_Paper_VI.docx`](paper/Springer_LNCS_Paper_VI.docx)
- **Anonymous Supplementary Material**:
  - Full 30-rule benchmark specification (`R01–R30`): [`paper/appendix_rules_R01_R30.csv`](paper/appendix_rules_R01_R30.csv) · [`paper/appendix_rules_R01_R30.md`](paper/appendix_rules_R01_R30.md)
  - Sensitivity grid, template crosswalk, $\Phi$ decision matrix, and per-class/evidence tables (`Tables S1–S4`): [`paper/appendix_supplementary_tables.md`](paper/appendix_supplementary_tables.md)

---

## 1. Architecture Overview

```mermaid
flowchart TD
    subgraph S1["Stage 1: Statutory Segmentation & Behavioral Profiling"]
        D1["EU Directive 2008/48/EC"] -->|Paragraph Segmentation| D2["directive_chunks.json (77 chunks)"]
        L1["BPIC 2017 Event Log (31,411 completed traces)"] -->|Deterministic Mining| L2["process_schema.json: DECLARE-aligned B(L)<br/>Sup_Prec/ChPrec/Resp/ChResp, P_co, Unary, Avail"]
    end

    subgraph S2["Stage 2: Deontic PIM Synthesis & Behavior-Aware Compilation"]
        D2 -->|BM25 Top-5| RAG["Clauses + B(L) Context"]
        L2 --> RAG
        RAG -->|T = 0.0, Grammar-Constrained JSON| LLM["LLM Synthesizes Atomic Deontic PIM"]
        LLM --> COMP{"Deterministic Deontic Compiler<br/>PIM -> Declare4Py AST"}
        COMP -->|Hard Schema / Avail = 0 Error| R1["Structured Compile Diagnostics"]
        COMP -->|"Advisory B(L) Warning"| ADV{"Advisory Mode:<br/>Reaffirmed Next Round?"}
        ADV -->|First Trigger| R1
        ADV -->|Reaffirmed| OVR["Log Normative Priority Override"]
        R1 --> LLM
        COMP -->|EXEMPTION / UNSUPPORTED / x not in X| ZB["Zero-Retry Typed BASELESS"]
    end

    subgraph S3["Stage 3: Counterfactual Validation & Bounded Repair (<= 5 rounds)"]
        COMP -->|Compiled AST| PROBE{"Numeric & Unit Entity Guard +<br/>Counterfactual Mutants (tau+, tau-, Case C)<br/>+ Formula-Blind Semantic Judge"}
        OVR --> PROBE
        PROBE -->|Judge Disagreement| R2["Counterfactual Feedback"]
        R2 --> LLM
        PROBE -->|5 Rounds Exhausted| UNRES["BASELESS (REPAIR_UNRESOLVED)"]
        PROBE -->|Validated AST| EXEC["Log Activation Check & Declare4Py Execution"]
    end

    subgraph S4["Stage 4: Epistemic Guard (Phi) & Grounded Audit Explanations"]
        EXEC --> PHI{"Activation-Aligned Trace Guard Phi"}
        PHI -->|Missing/Null Data or Guarded No-Activation| BASE["BASELESS (Typed Reason)"]
        ZB --> BASE
        UNRES --> BASE
        PHI -->|Valid Trace| EVAL{"Declare4Py LTLf Verdict"}
        EVAL -->|Satisfied| ENT["ENTAILED"]
        EVAL -->|Violated| CON["CONTRADICTED + MCS / Counterexample"]
        BASE --> JT["Deterministic Justification Tree"]
        ENT --> JT
        CON --> JT
        JT --> XAI["LLM Audit Report (T = 0.0) +<br/>Post-hoc Grounding Guard"]
    end
```

### Core Mechanisms
1. **DECLARE-Aligned Behavioral Profile $B(L)$** ([`src/preprocessing/extract_process_schema.py`](src/preprocessing/extract_process_schema.py)): Mined deterministically over **31,411 completed BPIC 2017 traces** (after removing 98 incomplete cases lacking terminal `A_Pending`, `A_Cancelled`, or `A_Denied`) without legal keywords. Captures occurrence-level supports (`Sup_Prec`, `Sup_ChPrec`, `Sup_Resp`, `Sup_ChResp`), unordered case co-occurrence (`P_co`), unary trace rates (`CaseRate`, `InitRate`, `EndRate`, `AtMostOneRate`), and forward-fill attribute availability (`Avail`).
2. **Deterministic Deontic PIM Compiler** ([`src/mde/deontic_mde_compiler.py`](src/mde/deontic_mde_compiler.py)): Supports 6 closed-schema financial relations plus 6 open-vocabulary relations covering all 11 official Text2Declare templates and `Succession`. Compiles trigger-bounded discretionary permissions (`PERMISSION_RIGHT`) deterministically to `Precedence` / `Chain Precedence`, applies one-sided monotonic guard gating, separates direct `Not Precedence` conflicts from a **Reverse-Order Dominance Warning**, and uses **Advisory Normative Priority Override** so historical violations never veto an explicit statute.
3. **Counterfactual Validation & Bounded Repair** ([`src/symbolic/verbalizer_roundtrip.py`](src/symbolic/verbalizer_roundtrip.py), [`src/symbolic/counterfactual_prober.py`](src/symbolic/counterfactual_prober.py)): Combines a schema-aware **Numeric & Unit Entity Guard** (checking both numeric value and compatible quantity unit across deadlines and guards) with counterfactual narrative mutants ($\tau^+$, $\tau^-$, and asymmetry probe Case C) evaluated by a **Formula-Blind Semantic Judge** inside a $\le 5$-round CEGIS-inspired loop ([`src/neural/synthesis_loop.py`](src/neural/synthesis_loop.py)). Exhausting 5 rounds abstains safely under `BASELESS [REPAIR_UNRESOLVED]`.
4. **Activation-Aligned Epistemic Guard $\Phi$ & Grounded XAI** ([`src/evaluation/trace_safety_classifier.py`](src/evaluation/trace_safety_classifier.py), [`src/evaluation/grounded_auditor.py`](src/evaluation/grounded_auditor.py)): Aligns vacuous satisfaction and abstention strictly with DECLARE activation roles (`b` for `Precedence`, `a` for `Response`), packages every verdict into a deterministic Justification Tree, and checks generated audit narratives with a Post-hoc Grounding Guard.

---

## 2. Headline Experimental Results

All metrics are loaded verbatim from `results/*.json` (deterministic `temperature = 0.0`, grammar-constrained JSON, SHA-256 disk caches).

### 2.1. Tier 1: EU Directive 2008/48/EC + BPIC 2017 (30 Rules, 300 Balanced Cases)

Stratified into `DEV` (15 rules, 150 cases: 50/50/50) and unseen `HELDOUT_TEST` (11 normative rules over 100 traces + 4 adversarial traps over 50 traces; zero rule-signature or case-ID overlap).

#### RQ1: Unweighted Rule-Level Semantic Equivalence (`R01–R22`, `openai/gpt-oss-120b`)

| Pipeline / Complexity Tier | Eq. (%) ↑ | Str/Wk (%) ↓ | Rev. (%) ↓ | WAct (%) ↓ | Oth (%) ↓ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| *1A. Round-1 PIM (no Probing / Repair)* | | | | | |
| Tier 1: Control-Flow (12 rules) | 58.33 | 8.33 | 0.0 | 33.33 | 0.00 |
| Tier 2: Temporal & Data (10 rules) | 100.00 | 0.00 | 0.0 | 0.00 | 0.00 |
| Overall Normative (22 rules) | 77.27 | 4.55 | 0.0 | 18.18 | 0.00 |
| *1B. Full Pipeline (Compiler + Probing + Repair)* | | | | | |
| Tier 1: Control-Flow (12 rules) | 66.67 | 8.33 | 0.0 | 25.00 | 0.00 |
| Tier 2: Temporal & Data (10 rules) | 90.00 | 0.00 | 0.0 | 0.00 | 10.00 |
| Overall Normative (22 rules) | 77.27 | 4.55 | 0.0 | 13.64 | 4.55 |
| **Unseen `HELDOUT_TEST` (11 rules)** | **81.82** | **0.00** | **0.0** | **9.09** | **9.09** |

- **Lifecycle-Aligned vs. Workflow/Proxy Split (`R01–R22`)**: The 16 lifecycle-aligned rules achieve **81.25% rule equivalence** and **92.47% trace accuracy**, outperforming the 6 workflow/cancellation-proxy rules (66.67% equivalence, 79.63% accuracy).

#### RQ2: Leave-One-Out Ablation & Cross-Model Generalization (DECLARE-Aligned $B(L)$, Advisory Mode)

| Model & Configuration | D / B / R | HO NEq | HO F1 | Hdl (n=300) | Trap (n=100) | F1 (300) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 120B — B1: Vanilla RAG QA | — | — | — | N/A | 57% | 0.5532 |
| 120B — B2: One-Shot DECLARE | ✗/✗/✗ | 64% | 0.6453 | 90.7% | 63% | 0.6772 |
| 120B — (−) Deontic & Profile | ✗/✗/✓ | 46% | 0.7133 | 90.7% | 76% | 0.7586 |
| 120B — (−) Behavioral Profile (`D+R` on) | ✓/✗/✓ | 62% | 0.7033 | 100.0% | 74% | 0.8196 |
| 120B — (−) Repair Loop (1-round) | ✓/✓/✗ | 72% | 0.7877 | 95.7% | 87% | 0.8520 |
| **120B — Full (Advisory Override)** | **✓/✓/✓** | **82%** | **0.8391** | **100.0%** | **87%** | **0.8836** |
| 27B — B2: One-Shot DECLARE | ✗/✗/✗ | 72% | 0.4960 | 100.0% | 24% | 0.4878 |
| **27B — Full Proposed Pipeline** | **✓/✓/✓** | **74%** | **0.8457** | **100.0%** | **75%** | **0.8582** |
| 20B — B2: One-Shot DECLARE | ✗/✗/✗ | 62% | 0.5777 | 93.3% | 25% | 0.5262 |
| **20B — Full Proposed Pipeline** | **✓/✓/✓** | **80%** | **0.6494** | **100.0%** | **36%** | **0.6821** |

- **Resolved Handling (`Hdl`)**: Across all three LLMs individually, Full achieves **100.0%** (`96.0%` [288/300 per model] raw AST execution + `4.0%` [12/300] safe abstention on missing-attribute trap `R27` + `0.0%` runtime crashes), **0/22** direction reversals, and **24/24 (100.0%)** trace-safety $\Phi$ detection (`R29–R30`).
- **Audit Fidelity & Runtime (`120B`, n = 300)**: Balanced class F1 (`ENTAILED` 0.8767, `CONTRADICTED` 0.8817 with 0.9535 precision, `BASELESS` 0.8923), **4.2 ms/trace** symbolic Declare4Py checking on a single Intel CPU worker, **100.0%** Post-hoc Grounding, and **79.67% Joint Audit Evidence Fidelity** (`Proof 239 ⊆ Verdict 265 ⊆ Grounding 300`).
- **Real vs. Fault-Injected Traces (`120B`)**: **88.39% Acc / 0.8716 F1** on 224 unaltered real BPIC 2017 traces vs. 88.16% / 0.7965 on 76 fault-injected traces.
- **Exclusion & Sensitivity Audits**: Re-mining $B(L)$ without the 150 held-out cases (`N = 31,312`) or all 300 benchmark cases (`N = 31,187`) yields **zero changes** across all 12 behavioral trigger sets.

---

### 2.2. Tier 2: External Cross-Domain Benchmarks (`Text2Declare`, `V1`, `V2` — Zero-FT)

Evaluated verbatim via official `constraint_evaluator.py` (11-template open vocabulary, 11 zero-overlap few-shot examples from `training_data.csv`; Oracle Gold-PIM ceiling = 100.0% template accuracy across all three splits).

| Split | Method / Work (Regime) | TplAcc ↑ | F1 ($\alpha=2$) ↑ | Rev. ↓ | Calls |
| :--- | :--- | :---: | :---: | :---: | :---: |
| T2D (170) | Few-Shot Gemma-7b *(Park et al., DSS 2026 — 0-FT)* | 45.88% | 0.2676 | 4.76% | — |
| T2D (170) | Few-Shot CoT Gemma-7b-it *(Park et al., DSS 2026 — 0-FT)* | 56.47% | 0.5980 | 7.14% | — |
| T2D (170) | Fine-tuned Gemma-7b *(Park et al., DSS 2026 — LoRA ≥16G)* | 99.41% | 0.9113 | 0.79% | — |
| T2D (170) | Direct AST One-Shot (`120B`, 0-FT) | 85.88% | 0.7951 | 1.59% | 1.00 |
| **T2D (170)** | **Deontic PIM Compiler (`120B`, 0-FT)** | **85.88%** | **0.7882** | **0.00%** | **1.00** |
| T2D (170) | Deontic PIM + Counterfactual (`120B`, 0-FT) | 85.29% | 0.7799 | 0.00% | 2.16 |
| V1 (80) | van der Aa et al. *(CAiSE 2019 — Rule NLP)* | 53.80% | — | — | — |
| V1 (80) | Fine-tuned Gemma-7b *(Park et al., DSS 2026 — LoRA ≥16G)* | 98.75% | 0.9000 | 0.00% | — |
| V1 (80) | Direct AST One-Shot (`120B`, 0-FT) | 90.00% | 0.7771 | 4.62% | 1.00 |
| **V1 (80)** | **Deontic PIM Compiler (`120B`, 0-FT)** | **92.50%** | **0.7990** | **0.00%** | **1.00** |
| V1 (80) | Deontic PIM + Counterfactual (`120B`, 0-FT) | 92.50% | 0.7990 | 0.00% | 2.01 |
| V2 (45) | van der Aa et al. *(CAiSE 2019 — Rule NLP)* | 82.20% | — | — | — |
| V2 (45) | Fine-tuned Gemma-7b *(Park et al., DSS 2026 — LoRA ≥16G)* | 95.56% | 0.9222 | 2.50% | — |
| V2 (45) | Direct AST One-Shot (`120B`, 0-FT) | 75.56% | 0.8167 | 7.50% | 1.00 |
| V2 (45) | Direct AST + Permission Hint (`120B`, Control) | 91.11% | 0.8833 | 0.00% | 1.00 |
| **V2 (45)** | **Deontic PIM Compiler (`120B`, 0-FT)** | **97.78%** | **0.9278** | **0.00%** | **1.00** |
| V2 (45) | Deontic PIM + Counterfactual (`120B`, 0-FT) | 95.56% | 0.9167 | 0.00% | 2.18 |

- **Zero Reversals Across 231 Binary Constraints**: Single-pass Deontic PIM observes **0.00% reversals** on T2D (0/126), V1 (0/65), and V2 (0/40), offering a favorable cost–accuracy trade-off for clean sentence translation.
- **Confounder Separation on V2**: Adding an explicit permission hint on the same 120B backbone lifts Direct AST by +15.56 pp (`75.56% → 91.11%`) but leaves `Response` at 71.43%; switching to Deontic PIM adds **+6.67 pp pure architectural gain** (`91.11% → 97.78%`, `Response` = 100.0%).

---

## 3. Scope and Honest Limitations

- **Application-Level Log Scope**: BPIC 2017 traces are evaluated at the application level (`case:concept:name`) without cross-event `OfferID` object correlation (27.16% of applications contain multiple offers). Offer-activity pairs such as `R05` (classified as a workflow consistency indicator) and `R07` therefore act as application-level ordering indicators rather than per-offer lifecycle checks.
- **Legal & Schema Conventions**: EU Directive 2008/48/EC serves as the historical EU-level benchmark (repealed for new contracts by Directive (EU) 2023/2225 effective November 20, 2026); the 30 gold rules are author-curated without independent legal-expert adjudication; `CreditScore = 0` (64.5% of `O_Create Offer` records) is handled strictly as a BPIC 2017 log-schema convention.
- **Shared-Backbone Judge & Override**: Because the Formula-Blind Judge shares the generator's LLM backbone, Advisory Normative Priority Override serves as false-positive suppression rather than independent verification (illustrated empirically on `20B` `R03`: `0.6494` vs. `0.6509` strict).

---

## 4. Project Structure

```text
neuron_symbolic_reasoning/
├── configs/config.yaml                           # Paths and model configuration
├── datasets/
│   ├── directive_2008_48_EC.pdf                  # EU Consumer Credit Directive 2008/48/EC
│   ├── BPI Challenge 2017.xes                    # BPIC 2017 event log (31,509 raw / 31,411 completed)
│   └── public_benchmarks/text2declare/           # Official Text2Declare, V1, and V2 splits
├── data/
│   ├── interim/bpic2017_events.parquet           # Cached Parquet event log
│   └── processed/
│       ├── directive_chunks.json                 # 77 segmented Article-paragraph chunks
│       ├── process_schema.json                   # Schema & DECLARE-aligned B(L) (N = 31,411)
│       ├── benchmark_rules_30.json               # 30 stratified gold rules (R01–R30)
│       └── benchmark_items.json                  # 300 balanced cases (100/100/100)
├── src/
│   ├── preprocessing/                            # Stage 1: Statute parser & B(L) miner
│   ├── mde/                                      # Stage 2: Deontic PIM compiler & schema validator
│   ├── neural/                                   # Stage 2: BM25 retrieval & bounded repair loop
│   ├── symbolic/                                 # Stage 3: Numeric/unit guard, counterfactual prober, Declare4Py
│   └── evaluation/                               # Stage 4: Epistemic guard Phi, Justification Tree, XAI, runner
├── scripts/
│   ├── run_declare_profile_v2_evaluation.py      # Full DECLARE-aligned v2 evaluation (120B, 27B, 20B)
│   ├── run_behavioral_profile_ablation.py        # Leave-one-out B(L) ablation & sensitivity grid
│   ├── audit_declare_profile_replay.py           # Exclusion audit (31,312 / 31,187) & gold-rule replay
│   ├── run_clean_evaluation_without_b1.py        # Multi-model baseline & XAI runner
│   ├── run_public_text2declare_benchmark.py      # External Text2Declare (170 sentences) benchmark
│   ├── run_public_v1_v2_benchmark.py             # External V1 (80) & V2 (45) + confounder control
│   ├── verify_benchmark_health.py                # Benchmark integrity and split verification
│   └── inspect_case.py                           # CLI inspector for individual benchmark cases
├── tests/                                        # 77 automated unit & regression tests (unittest)
│   ├── test_declare_behavioral_profile.py        # Occurrence supports, monotonicity, Phi activation roles
│   ├── test_normative_override.py                # Advisory override (99.5% violating log), REPAIR_UNRESOLVED
│   ├── test_deontic_and_counterfactual.py        # Deontic PIM compilation & counterfactual probing
│   ├── test_audit_fixes_regression.py            # Numeric/unit guard, causal ffill, grounding guard
│   └── ...                                       # Phase 1–5 & preprocessing tests
├── results/                                      # Verified JSON & Markdown evaluation outputs
├── paper/
│   ├── Springer_LNCS_Paper.{docx,pdf}            # Camera-ready 12-page English LNCS manuscript
│   ├── Springer_LNCS_Paper_VI.{docx,pdf}         # Camera-ready 12-page Vietnamese LNCS manuscript
│   ├── appendix_rules_R01_R30.{csv,md}           # Complete R01–R30 operationalization table
│   ├── appendix_supplementary_tables.md          # Supplementary Tables S1–S4
│   ├── generate_springer_lncs_docx.py            # Deterministic EN DOCX generator (reads results/*.json)
│   ├── generate_springer_lncs_docx_vi.py         # Deterministic VI DOCX generator (reads results/*.json)
│   └── figures/                                  # 300-DPI architecture figure
├── *_llm_cache.json                              # Deterministic SHA-256 LLM response caches
└── requirements.txt                              # Python dependencies
```

---

## 5. Setup & Deterministic Reproduction

### 5.1. Environment Setup
Requires Python 3.11+ (tested on Python 3.13, Windows 10):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

For live API runs (not required for `--cache-only` reproduction), create `.env` in the repository root:

```bash
GROQ_API_KEY=gsk_primary_key_here
GROQ_API_KEYS=gsk_primary_key,gsk_backup_key_1
LLM_MODEL_NAME=openai/gpt-oss-120b
LLM_BASE_URL=https://api.groq.com/openai/v1
```

### 5.2. Run Automated Tests & Integrity Audits

```powershell
# Run all 77 unit and regression tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v

# Verify benchmark stratification and zero data leakage
.\.venv\Scripts\python.exe scripts/verify_benchmark_health.py

# Run exclusion audit (N = 31,312 / 31,187) and 12-trigger sensitivity audit
.\.venv\Scripts\python.exe scripts/audit_declare_profile_replay.py
```

### 5.3. Reproduce All Paper Tables (Offline / Cache-Backed)

```powershell
# Tier 1: DECLARE-aligned v2 evaluation across 120B, 27B, 20B (uses declare_profile_v2_llm_cache.json)
.\.venv\Scripts\python.exe scripts/run_declare_profile_v2_evaluation.py

# Tier 1: Leave-one-out Behavioral Profile ablation (100% cache-only)
.\.venv\Scripts\python.exe scripts/run_behavioral_profile_ablation.py --model openai/gpt-oss-120b --cache-only

# Tier 1: Full baselines + XAI grounding evaluation (100% cache-only)
.\.venv\Scripts\python.exe scripts/run_clean_evaluation_without_b1.py --model openai/gpt-oss-120b --with-baseline1 --with-explanations --cache-only

# Tier 2: External Text2Declare (170) and V1/V2 (125) benchmarks (100% cache-only)
.\.venv\Scripts\python.exe scripts/run_public_text2declare_benchmark.py --oracle-check
.\.venv\Scripts\python.exe scripts/run_public_text2declare_benchmark.py --model openai/gpt-oss-120b --cache-only
.\.venv\Scripts\python.exe scripts/run_public_v1_v2_benchmark.py --model openai/gpt-oss-120b --cache-only
```

### 5.4. Regenerate Camera-Ready Springer LNCS Manuscripts

```powershell
.\.venv\Scripts\python.exe paper/generate_springer_lncs_docx.py
.\.venv\Scripts\python.exe paper/generate_springer_lncs_docx_vi.py
```
