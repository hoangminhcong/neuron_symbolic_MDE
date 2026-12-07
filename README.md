# Neuro-Symbolic + MDE for Trustworthy Reasoning in Process Mining

Dự án nghiên cứu kết hợp **Trí tuệ nhân tạo Tượng trưng - Nơ-ron (Neuro-Symbolic AI)** và **Kỹ nghệ Hướng mô hình (Model-Driven Engineering - MDE)** nhằm giải quyết vấn đề ảo giác (hallucination), thiếu khả năng giải trình và chi phí tính toán cao khi ứng dụng Mô hình ngôn ngữ lớn (LLM) vào kiểm tra tuân thủ quy trình kinh doanh (Business Process Compliance Checking).

Hệ thống được kiểm chứng thực nghiệm trên văn bản pháp lý tín dụng tiêu dùng châu Âu (**Directive 2008/48/EC**) và nhật ký sự kiện ngân hàng thực tế quy mô lớn (**BPI Challenge 2017** gồm 31.509 hồ sơ và 1,2 triệu sự kiện), đánh giá chéo trên 3 mô hình LLM mã nguồn mở (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`).

---

## 1. Kiến trúc Hệ thống & Quy trình Thực thi (System Architecture)

Hệ thống hoạt động theo quy trình **4 giai đoạn hợp nhất hướng hành vi (Behavioral-Aware Deontic Neuro-Symbolic Pipeline)** — không chia tầng kiểm tra tĩnh kiểu OCL, mà biên dịch trực tiếp văn bản pháp lý qua Mô hình Chuẩn tắc Độc lập Nền tảng (**Deontic PIM**) sang công thức **DECLARE PSM** được neo vào **Ma trận Hành vi Quy trình (Process Behavioral Profile)** của Event Log:

```mermaid
flowchart TD
    subgraph Phase1["Giai đoạn 1: Phân rã Luật & Khai phá Behavioral Profile"]
        D1["Văn bản Luật: Directive 2008/48/EC"] -->|Phân rã điều khoản nghiệp vụ| D2["directive_chunks.json: Articles 1–24"]
        L1["Nhật ký Sự kiện BPIC 2017"] -->|Khai phá Lược đồ & Ma trận Hành vi| L2["process_schema.json: Hoạt động, Thuộc tính, DFG, Strict Causal & Mutex Pairs"]
    end

    subgraph Phase2["Giai đoạn 2: Tổng hợp Deontic PIM & Biên dịch Hướng Hành vi"]
        D2 -->|BM25 RAG Retrieval| RAG["Ngữ cảnh Luật + Behavioral Profile"]
        L2 --> RAG
        RAG -->|Grammar-Constrained Decoding| LLM["LLM (temperature = 0.0)<br/>Sinh DeonticNormativeFrame (PIM)"]
        LLM -->|JSON Deontic Frame| Compiler{"Behavioral-Aware Deontic M2M Compiler<br/>PIM -> DECLARE PSM"}
        Compiler -->|Vi phạm Schema / Nhân quả thuộc tính /<br/>DFG Adjacency / Causal Inversion / Mutex| Retry1["Phản hồi Chẩn đoán Hành vi Quy trình"]
        Retry1 --> LLM
        Compiler -->|EXEMPTION / UNMAPPED_MISSING_IN_LOG| ZeroRetry["Chặn tức thì BASELESS (Zero-Retry)"]
    end

    subgraph Phase3["Giai đoạn 3: Thẩm định Phản thực tế & Thực thi Tượng trưng"]
        Compiler -->|DECLARE PSM hợp lệ| Probe{"Counterfactual Trace Mutation Probing<br/>Numeric Entity Guard + Mutant Traces τ+/τ- + Blind Judge"}
        Probe -->|Lệch chiều / Lệch ngưỡng / Sai hoạt động| Retry2["Phản hồi Đột biến Phản thực tế"]
        Retry2 --> LLM
        Probe -->|Bẫy luật vô căn cứ| BaseTrap["BASELESS (Rule/Schema Trap)"]
        Probe -->|Semantically Faithful| Vac{"Log-Grounded Vacuity Check &<br/>Declare4Py Symbolic Engine"}
        Vac -->|0 kích hoạt trên Log| Vac_Alert["Cảnh báo Vacuous"]
        Vac -->|Không rỗng| Exec["Thực thi LTLf/DECLARE trên Event Log"]
    end

    subgraph Phase4["Giai đoạn 4: Phán quyết 3 Trạng thái Φ & Báo cáo Giải trình"]
        Exec --> Phi_Check{"Tập Điều kiện An toàn Phi<br/>Epistemic Trace Safety Guard"}
        Phi_Check -->|Thiếu thuộc tính / Ngoài phạm vi áp dụng| Base["BASELESS<br/>Thiếu bằng chứng / Bẫy luật"]
        ZeroRetry --> Base
        BaseTrap --> Base
        Phi_Check -->|Dữ liệu đầy đủ| Trace_Eval{"Phán quyết Declare4Py"}
        Trace_Eval -->|Thỏa mãn công thức| Ent["ENTAILED<br/>Tuân thủ"]
        Trace_Eval -->|Vi phạm công thức| Cont["CONTRADICTED<br/>Vi phạm + Counterexample Snapshot"]

        Base --> JTree["Cây Biện minh Tất định<br/>Gắn Luật - Công thức - Bằng chứng Log"]
        Ent --> JTree
        Cont --> JTree
        JTree --> Auditor["LLM Diễn giải Báo cáo Giải trình"]
        Auditor --> Guard["Post-hoc Grounding Guard<br/>Khóa nguồn case_id, ngày, Article"]
    end
```

### Điểm khác biệt cốt lõi của **Behavioral-Aware Deontic MDE Compiler** (`src/mde/deontic_mde_compiler.py`)
1. **Deontic-Temporal Modality Compilation (PIM $\rightarrow$ PSM)**: Ánh xạ tất định đầy đủ cả 4 thái độ chuẩn tắc (`OBLIGATION`, `PROHIBITION` $\rightarrow$ `Absence` / `Not Response` / `Not Precedence`, `PERMISSION_RIGHT` $\rightarrow$ tiền điều kiện không bắt buộc `Precedence` / `Chain Precedence`, `EXEMPTION_OUT_OF_SCOPE` $\rightarrow$ chặn tức thì).
2. **Direct DFG Adjacency Check**: Ràng buộc liền kề (`Chain Precedence` / `Chain Response`) phải tồn tại cạnh trực tiếp (`direct_dfg_count > 0`) trong DFG của Event Log.
3. **Strict Causal Direction Invariant Check**: Chặn đảo chiều nhân quả (**Causal Direction Inversion**) và lệnh cấm rỗng do đảo chiều (**Vacuous Reversed Prohibition**, ví dụ `Not Precedence(A, B)` khi `B` luôn xảy ra trước `A` với `order_ratio >= 0.99`).
4. **Behavioral Mutual-Exclusion & Lifecycle Co-Occurrence Check**: Chặn ràng buộc đồng xuất hiện dương trên các cặp nhánh loại trừ (`co_occurrence_rate <= 0.01`) và chặn `Not Co-Existence` trên các cặp bất biến vòng đời (`>= 99%` đồng xuất hiện hai chiều).
5. **Causal Attribute Availability Check** (`src/mde/typing_environment.py` — `ProcessSchemaValidator`): Kiểm tra tính hợp lệ thực thể, kiểu toán tử và tính khả dụng nhân quả của thuộc tính sự kiện theo thứ tự phát sinh trong Behavioral Profile.

### 1.1. Định vị Kiến trúc so với Các Công trình Liên quan (2023–2026)

| Công trình (Năm) | Luật thực | IR / Deontic PIM | Zero-FT (0h GPU) | Behavioral Profile | Counterf. & Sửa luật | Chạy trên Event Log | 3 Trạng thái $\Phi$ / Bẫy | XAI khóa trích dẫn |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Fionda et al. *(IJCAI 2025)* | ✗ | ✗ (`LTLf`) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Req2LTL *(ASE 2025)* | ✗ | ◐ (`OnionL`) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Text2Declare *(DSS 2026)*\* | ✗ | ✗ | ✗ (`LoRA`) | ✗ | ✗ | ✗ | ✗ | ✗ |
| Mustroph et al. *(BPM 2023)* | ◐ | ◐ (`RC Pat.`) | ✓ | ◐ (`Res.`) | ✗ | ✓ | ✗ | ✗ |
| Gianola & Zerva *(OVERLAY 2025)* | ✓ *(Pos.)* | ◐ *(Đề xuất)* | ✓ *(Pos.)* | ◐ *(RQ3 mở)* | ✗ | ✗ *(Pos.)* | ✗ | ◐ *(Đề xuất)* |
| PC-VERA *(CEUR Vol-4279, 2026)* | ◐ | ◐ (`AST/PST`) | ✓ | ◐ (`PST`) | ◐ *(Sửa QT)* | ✓ (`XES`) | ✗ | ◐ (`Log XES`) |
| **Hệ thống Đề xuất (Nhóm)** | **✓ (EU Dir.)** | **✓ (Deontic PIM)** | **✓ (0h GPU)** | **✓ (BPIC17)** | **✓ (CEGIS+CF)** | **✓ (Declare4Py)** | **✓ (3-Val $\Phi$)** | **✓ (Guard)** |

> *Ghi chú*: Hệ thống hiện thực hóa thực nghiệm câu hỏi mở `RQ3` của *Gianola & Zerva (OVERLAY 2025)*, bổ trợ chiều sửa ngược công thức luật & chốt 3 trạng thái $\Phi$ so với hướng sửa mô hình quy trình của *PC-VERA (Loebbecke et al., 2026)*, và được đối sánh định lượng trực tiếp với *Text2Declare (DSS 2026)*\* cùng *van der Aa et al. (CAiSE 2019)* tại Mục 2.3.

---

## 2. Kết quả Thực nghiệm Sạch & Khách quan (Clean Benchmark Results)

Toàn bộ thực nghiệm sử dụng **Bộ 30 Quy tắc Chuẩn `R01–R30`** (`DEV`: 15 quy tắc / 150 mẫu; `HELDOUT_TEST`: 15 quy tắc / 150 mẫu; 0 trùng lặp quy tắc và 0 trùng lặp mã hồ sơ) trên **300 hồ sơ phân tầng** (100 `ENTAILED`, 100 `CONTRADICTED`, 100 `BASELESS`; 224/300 = 74.7% vết nguyên bản từ BPIC 2017, loại bỏ `bfill()` để đảm bảo tính nhân quả, không từ khóa khớp luật trong `process_schema.json`, `CRASH` phạt trực tiếp vào Precision/F1, `temperature = 0.0`).

### 2.1. Kết quả Chính trên `openai/gpt-oss-120b` (`results/rq1_rq2_rq3_paper_tables.md`)

#### Bảng 1 (RQ1): Kiểm chứng Ngữ nghĩa Ràng buộc theo Độ phức tạp (`R01–R22`)

| Độ phức tạp Ràng buộc (Complexity Tier) | Đúng Ngữ nghĩa - Eq. (%) ↑ | Quá Chặt (%) ↓ | Quá Lỏng (%) ↓ | Đảo Chiều (%) ↓ | Sai Hoạt động (%) ↓ | Từ chối / Lỗi khác (%) ↓ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1A. Round-1 Behavioral Deontic Synthesis (Tắt Counterfactual Probe & tự sửa)** | | | | | | |
| • Tier 1: Control-Flow Only | **58.33%** | 0.0% | 8.33% | 0.0% | 33.33% | 0.0% |
| • Tier 2: Temporal & Data-Aware | **100.0%** | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| • **Overall Pipeline (One-Shot MDE)** | **77.27%** | 0.0% | 4.55% | 0.0% | 18.18% | 0.0% |
| **1B. Full Pipeline (Bật Behavioral Deontic Compiler + Counterfactual Probe + Tự sửa)** | | | | | | |
| • Tier 1: Control-Flow Only | **66.67%** | 0.0% | 8.33% | 0.0% | 25.0% | 0.0% |
| • Tier 2: Temporal & Data-Aware | **90.0%** | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% |
| • **Overall Pipeline (Full)** | **77.27%** | 0.0% | 4.55% | 0.0% | 13.64% | 4.55% |

> *Ghi chú Bảng 1*: Cả 1A và 1B đều có `Reversed = 0.0%`, `Crash = 0.0%` và `Vacuous = 0.0%` (`Abstained = 4.55%` ở 1B).

#### Bảng 2 (RQ2): Nghiên cứu Triệt tiêu (Ablation Study) & So sánh Baseline (300 mẫu)

| Cấu hình Thực nghiệm (Configuration) | Thực thi Hợp lệ (%) ↑ | Norm Eq (`R01–R22` %) ↑ | Trap Detect (`R23–R30` %) ↑ | Accuracy (%) ↑ | Macro-F1 ↑ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Baseline 1: Vanilla RAG + LLM Direct QA** | *N/A* | *N/A* | 57.0% | 55.67% | **0.5532** |
| **Baseline 2: One-Shot LLM-to-DECLARE** *(Không qua Compiler & Counterfactual)* | 90.67% | 67.0% | 63.0% | 67.67% | **0.6772** |
| **- Self-Correction Loop** *(Tắt Vòng lặp Tự sửa)* | 100.0% | 71.0% | 87.0% | 85.0% | **0.85** |
| **- Behavioral Deontic Compiler** *(Tắt Biên dịch Deontic & Behavioral Profile)* | 90.67% | 54.0% | 76.0% | 76.0% | **0.7586** |
| **Full Neuro-Symbolic Pipeline (Đề xuất)** | **100.0%** | **76.0%** | **87.0%** | **88.33%** | **0.8836** |

> *Chi tiết Bảng 2*:
> - **Phân tách `DEV` vs `HELDOUT_TEST` (Full Pipeline, 150 mẫu/tập)**: `DEV` đạt `Accuracy = 92.67%`, `Macro-F1 = 0.9258` (`Trap = 100.0%`); `HELDOUT_TEST` (150 mẫu & 15 quy tắc hoàn toàn ẩn) đạt `Accuracy = 84.0%`, `Macro-F1 = 0.8391` (`Normative Acc = 89.0%`, `Normative Macro-F1 = 0.9270`, `RQ1 HELDOUT Eq = 81.82%`).
> - **Đánh giá Triệt tiêu Riêng trên Tập Kiểm thử Ẩn `HELDOUT_TEST` (`openai/gpt-oss-120b`, 150 mẫu chưa từng thấy)**:
>   - `Baseline 2 (One-Shot LLM-to-DECLARE)`: Exec `89.33%`, Norm Eq `64.0%`, Acc `64.67%`, **Macro-F1 = `0.6453`**
>   - `- Behavioral Deontic Compiler`: Exec `89.33%`, Norm Eq `46.0%`, Acc `72.67%`, **Macro-F1 = `0.7133`**
>   - `- Self-Correction Loop`: Exec `100.0%`, Norm Eq `72.0%`, Acc `77.33%`, **Macro-F1 = `0.7757`**
>   - **Full Neuro-Symbolic Pipeline (Đề xuất)**: Exec **`100.0%`**, Norm Eq **`82.0%`**, Acc **`84.0%`**, **Macro-F1 = `0.8391`** (`+0.1938` F1 so với Baseline 2; trên `qwen/qwen3.8-27b`: `0.4960 → 0.8457`; trên `openai/gpt-oss-20b`: `0.5777 → 0.6509`).
> - **Phát hiện bẫy `R23–R30` (Full Pipeline)**: `Rule/Schema Trap = 82.89%` (`5/6` loại bẫy luật/lược đồ: `R23, R24, R25, R27, R28`), `Trace Φ = 100.0%` (`2/2` loại bẫy log: `R29, R30`); tổng hợp `Trap Detect = 87.0%`.
> - **Tỷ lệ `Crash`**: Baseline 2 và `- Behavioral Deontic Compiler` có `Crash = 9.33%`; Full Pipeline và `- Self-Correction` có `Crash = 0.0%`.

#### Bảng 3 (RQ3): Hiệu năng Chẩn đoán 3 Trạng thái & Giải trình (300 mẫu, bật `--with-explanations`)

| Nhãn Phân loại Tuân thủ (Compliance Verdict) | Precision ↑ | Recall ↑ | F1-Score ↑ | Số vòng sửa TB | Thời gian TB (s) ↓ | Citation Fidelity (%) ↑ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **ENTAILED (Tuân thủ)** | 0.8067 | 0.96 | **0.8767** | 0.05 | 0.0067s | **76.0%** |
| **CONTRADICTED (Vi phạm)** | 0.9535 | 0.82 | **0.8817** | 0.05 | 0.0046s | **76.0%** |
| **BASELESS (Ảo giác / Thiếu Φ)** | 0.9158 | 0.87 | **0.8923** | 0.0 | 0.0013s | **87.0%** |
| **Trung bình Toàn hệ thống (Overall)** | **0.892** | **0.8833** | **0.8836** | **0.03** | **0.0042s** | **79.67%** |

---

### 2.2. Khái quát hóa Đa mô hình (Cross-Model Generalization, 300 mẫu)

| Model | Baseline 2 Macro-F1 | `- Deontic Compiler` Macro-F1 | `- SelfCorr` Macro-F1 | Full Exec (%) ↑ | Full Reversed (%) ↓ | Full Trap Detect (%) ↑ | Full Trace Φ (%) ↑ | Full Accuracy (%) ↑ | Full Macro-F1 ↑ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`openai/gpt-oss-20b`** | 0.5262 | 0.6484 | 0.6213 | **100.0%** | **0.0%** | 36.0% | **100.0%** | 70.67% | **0.6824** |
| **`qwen/qwen3.8-27b`** | 0.4878 | 0.8298 | 0.8582 | **100.0%** | **0.0%** | 75.0% | **100.0%** | 86.0% | **0.8582** |
| **`openai/gpt-oss-120b`** | 0.6772 | 0.7586 | 0.85 | **100.0%** | **0.0%** | **87.0%** | **100.0%** | **88.33%** | **0.8836** |

> *Lưu ý*: `qwen/qwen3.8-27b` và `openai/gpt-oss-20b` được chạy ở chế độ tắt Baseline 1 và tắt `--with-explanations` (`results/qwen3_8_27b_paper_tables.md`, `results/gpt_oss_20b_paper_tables.md`). Trên cả 3 mô hình ở 3 kích cỡ/kiến trúc khác nhau, **Full Pipeline** đều đạt **100.0% Thực thi Hợp lệ (`0.0% Crash`)**, **0.0% lỗi Đảo chiều (`Reversed`)**, **100.0% Trace Safety Guard ($\Phi$)** và vượt rõ rệt Baseline 2 lẫn cấu hình tắt Behavioral Deontic Compiler.

---

### 2.3. Kiểm chứng Tổng quát hóa trên Bộ Benchmark Công khai: `Text2Declare` (DSS 2026 — 170 câu, 11 mẫu DECLARE)

Để kiểm chứng khả năng tổng quát hóa ngoài miền tài chính của lõi **Deontic PIM Compiler** & **Generic Counterfactual Probing** trên một bộ benchmark độc lập vừa công bố, hệ thống được mở rộng sang chế độ từ vựng mở (`open_vocab=True, extended_templates=True`) và đánh giá trực tiếp trên toàn bộ **170 câu kiểm thử công khai** của **Text2Declare** (*Park, Kofferath & Cho — Decision Support Systems, 2026*, `gyunamister/text2declare`) bằng đúng hàm chấm nguyên bản `constraint_evaluator.py` ($\alpha = 2$ và $\alpha = 4$, 11 ví dụ few-shot lấy hoàn toàn từ `training_data.csv`, 0 trùng lặp tập test; Oracle Ceiling = `170/170` biên dịch hợp lệ, `100.0%` đúng mẫu, `F1(α=2) = 0.9985`):

| Phương pháp / Hệ thống | Cần Fine-tune GPU? | Đúng Mẫu (%) ↑ | **F1 ($\alpha=2$)** ↑ | F1 ($\alpha=4$) ↑ | Đảo chiều (%) ↓ | Avg Calls | Avg Est. Tokens |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Few-Shot (Gemma-7b) *(Gốc DSS 2026)* | Không | 45.88% | **0.2676** | 0.3337 | 4.76% | — | — |
| Few-Shot CoT (Gemma-7b-it) *(Gốc DSS 2026)* | Không | 56.47% | **0.5980** | 0.5878 | 7.14% | — | — |
| Fine-tuned LLM (Gemma-7b, Supervised) *(Gốc DSS 2026)* | Có (GPU ≥16GB) | 99.41% | **0.9113** | 0.9398 | 0.79% | — | — |
| Direct AST One-Shot (`openai/gpt-oss-120b`) | Không (0h GPU) | 85.88% | **0.7951** | 0.8180 | 1.59% | 1.00 | 1051.3 |
| **Deontic PIM Compiler (`openai/gpt-oss-120b`, Zero-FT)** | **Không (0h GPU)** | **85.88%** | **0.7882** | **0.8133** | **0.00%** | **1.00** | 1890.9 |
| **Deontic PIM + Counterfactual Probing (`openai/gpt-oss-120b`, Zero-FT)** | **Không (0h GPU)** | 85.29% | **0.7799** | 0.8057 | **0.00%** | 2.16 | 3178.1 |

> *Phân tích sâu từ `results/public_text2declare_benchmark.md`*:
> - **Vượt trội ở chế độ Zero-Fine-Tuning (0h GPU)**: `Deontic PIM Compiler` vượt **`+29.41%` độ đúng mẫu** (`+0.1902 F1 α=2`) so với *Few-Shot CoT* gốc của bài báo mà không cần huấn luyện lại GPU.
> - **Triệt tiêu tuyệt đối lỗi đảo chiều nhân quả (`0.00% Reversed`)**: Trên cùng mô hình `openai/gpt-oss-120b`, `Deontic PIM` xóa sạch lỗi đảo chiều (`1.59% → 0.00%`, thậm chí thấp hơn cả Gemma-7b Fine-tuned `0.79%`), đẩy độ đúng mẫu `Precedence` lên **`100.0%`** (`20/20`) và `Response` từ `85.71% → 96.43%` (đạt **`100.0%`**, `28/28` khi bật Counterfactual Probing).
> - **Giải mã nguồn lỗi & Ranh giới chi phí–lợi ích**: Trên **10/11 mẫu không mơ hồ (`152` câu, trừ `RespondedExistence`)**, `Deontic PIM Compiler` đạt **`94.74%` (`144/152`)** hoàn toàn Zero-FT (vượt `92.11%` của Direct AST cùng mô hình). Tới `16/24` lỗi (66.7%) tập trung duy nhất ở mẫu `RespondedExistence` (`11.11%`) do quy ước diễn đạt tổng hợp đặc thù của tập `Text2Declare` (ví dụ *"should coincide with"*, *"When X, should also Y"*). Đồng thời, thực nghiệm chỉ ra ranh giới ứng dụng rõ ràng: với bài toán dịch câu đơn gọn không bẫy (`Text2Declare`), `Deontic PIM Compiler` đơn lượt (`1.0` call) là điểm tối ưu Pareto; còn với bài toán kiểm toán luật–nhật ký có bẫy ngoại lệ, ngưỡng số và lược đồ thực (`BPIC 2017`), `Counterfactual Probing + Tự sửa` đóng vai trò quyết định (`HELDOUT Macro-F1: 0.7757 → 0.8391`).

#### Đối sánh 3 Thế hệ Nghiên cứu trên 2 Tập Kiểm chứng Ngoại vi `V1` (80 câu) & `V2` (45 câu gốc *van der Aa et al., CAiSE 2019*)

Sử dụng **nguyên bộ lược đồ mở 11 mẫu DECLARE** (không thu hẹp về 4 mẫu, 11 ví dụ few-shot sạch từ `training_data.csv`, 0 trùng lặp `V1 ∪ V2`, `results/public_v1_v2_benchmark.md`):

| Tập | Phương pháp / Công trình | Cần Fine-tune GPU? | Đúng Mẫu (%) ↑ | **F1 ($\alpha=2$)** ↑ | F1 ($\alpha=4$) ↑ | Đảo chiều (%) ↓ | Avg Calls |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **V1** *(80)* | van der Aa et al. *(CAiSE 2019 — Rule-based NLP)* | Không | 53.80% | — | — | — | — |
| **V1** *(80)* | Park et al. *(DSS 2026 — Fine-tuned Gemma-7b, 849 mẫu)* | Có (GPU ≥16GB) | 98.75% | **0.9000** | 0.9300 | 0.00% | — |
| **V1** *(80)* | Direct AST One-Shot (`openai/gpt-oss-120b`) | Không (0h GPU) | 90.00% | 0.7771 | 0.8192 | 4.62% | 1.00 |
| **V1** *(80)* | **Deontic PIM Compiler (`openai/gpt-oss-120b`, Zero-FT)** | **Không (0h GPU)** | **92.50%** | **0.7990** | **0.8413** | **0.00%** | **1.00** |
| **V1** *(80)* | Deontic PIM + Counterfactual Probing (`gpt-oss-120b`, Zero-FT) | Không (0h GPU) | 92.50% | 0.7990 | 0.8413 | **0.00%** | 2.01 |
| **V2** *(45)* | van der Aa et al. *(CAiSE 2019 — Rule-based NLP)* | Không | 82.20% | — | — | — | — |
| **V2** *(45)* | Park et al. *(DSS 2026 — Fine-tuned Gemma-7b, 849 mẫu)* | Có (GPU ≥16GB) | 95.56% | 0.9222 | 0.9333 | 2.50% | — |
| **V2** *(45)* | Direct AST One-Shot (`openai/gpt-oss-120b`) | Không (0h GPU) | 75.56% | 0.8167 | 0.7963 | 7.50% | 1.00 |
| **V2** *(45)* | Direct AST + Permission Hint (`gpt-oss-120b`, Control) | Không (0h GPU) | 91.11% | 0.8833 | 0.8926 | **0.00%** | 1.00 |
| **V2** *(45)* | **Deontic PIM Compiler (`openai/gpt-oss-120b`, Zero-FT)** | **Không (0h GPU)** | **97.78%** | **0.9278** | **0.9444** | **0.00%** | **1.00** |
| **V2** *(45)* | Deontic PIM + Counterfactual Probing (`gpt-oss-120b`, Zero-FT) | Không (0h GPU) | 95.56% | 0.9167 | 0.9296 | **0.00%** | 2.18 |

> *Phân tách biến nhiễu trên `V2` & Ghi chú Công bằng So sánh*:
> - **Tách bạch đóng góp của Prompt vs Kiến trúc trên cùng mô hình `120B`**: Khi bổ sung trực tiếp quy tắc quyền cho phép vào prompt (`Direct AST + Permission Hint`), độ đúng mẫu tăng từ `75.56% → 91.11%` (`F1 α=2: 0.8167 → 0.8833`, `Rev: 7.50% → 0.00%`), nhưng vẫn mắc 4/14 lỗi trên `Response` (`71.43%`, nhầm sang `RespondedExistence`). Việc tách 2 bước qua **kiến trúc `Deontic PIM Compiler`** mang lại thêm **`+6.67%` đúng mẫu (`91.11% → 97.78%`)** và **`+0.0445` F1 (`0.8833 → 0.9278`)**, đẩy `Response` lên **`100.0%` (`14/14`)** — chứng minh giá trị kiến trúc thuần túy vượt lên trên kỹ thuật viết prompt đơn thuần.
> - **Ghi chú chênh lệch kích thước mô hình nền (`120B` vs `7B`)**: So sánh ngang hàng cùng backbone nằm ở nhóm `openai/gpt-oss-120b` (`Direct AST` vs `Direct AST + Permission Hint` vs `Deontic PIM` vs `Deontic PIM + Counterfactual`); còn `Gemma-7b` (*Park et al., DSS 2026*) là điểm tham chiếu khác mô hình nền (`7B` fine-tune có giám sát trên 679–849 câu so với `120B` Zero-FT 0h GPU). Trên `V1`, `Deontic PIM` đạt **`92.50%`** (`+38.70%` so với *van der Aa 2019*, `+2.50%` so với `Direct AST`, `0.00%` đảo chiều).

---

## 3. Cấu trúc Thư mục Dự án (Project Structure)

```text
neuron_symbolic_reasoning/
├── configs/
│   └── config.yaml                          # Tham số cấu hình đường dẫn dữ liệu & mô hình
├── datasets/                                # Dữ liệu thực nghiệm gốc
│   ├── directive_2008_48_EC.pdf             # Văn bản luật EU Consumer Credit Directive 2008/48/EC
│   ├── BPI Challenge 2017.xes               # Nhật ký sự kiện ngân hàng (31,509 hồ sơ, 1.2M+ sự kiện)
│   └── public_benchmarks/text2declare/      # Bộ benchmark công khai Text2Declare (DSS 2026: 170 câu test)
├── data/
│   ├── interim/
│   │   └── bpic2017_events.parquet          # Bản đệm Parquet tăng tốc truy vấn sự kiện
│   └── processed/
│       ├── directive_chunks.json            # Phân đoạn điều khoản pháp lý Articles 1–24
│       ├── process_schema.json              # Lược đồ sự kiện, thuộc tính & Behavioral Profile (DFG/Causal/Mutex)
│       ├── benchmark_rules_30.json          # Bộ 30 quy tắc chuẩn R01–R30 (DEV / HELDOUT_TEST)
│       └── benchmark_items.json             # 300 mẫu hồ sơ phân tầng chuẩn (100/100/100)
├── src/                                     # Mã nguồn kiến trúc 4 giai đoạn
│   ├── preprocessing/                       # Giai đoạn 1: Bóc tách luật & Khai phá Behavioral Profile
│   ├── mde/                                 # Giai đoạn 2: Behavioral-Aware Deontic M2M Compiler & Schema Validator
│   ├── neural/                              # Giai đoạn 2: BM25 RAG & Vòng lặp Tự sửa CEGIS
│   ├── symbolic/                            # Giai đoạn 3: Counterfactual Probing, Vacuity Check & Declare4Py
│   └── evaluation/                          # Giai đoạn 4 & RQ1–RQ3: Phán quyết Φ 3 Trạng thái & Giải trình
├── scripts/
│   ├── run_clean_evaluation_without_b1.py   # Kịch bản thực nghiệm sạch đa model (tùy chọn B1 & XAI)
│   ├── run_public_text2declare_benchmark.py # Kịch bản đánh giá bộ benchmark công khai Text2Declare (DSS 2026: 170 câu)
│   ├── run_public_v1_v2_benchmark.py        # Kịch bản đối sánh ngoại vi V1 (80) & V2 (45) với van der Aa 2019 & DSS 2026
│   ├── rerun_full_benchmark_300.py          # Kịch bản tái chạy 300 mẫu trên cache/model mặc định
│   ├── regenerate_benchmark.py              # Tái sinh benchmark_rules_30.json & benchmark_items.json
│   ├── verify_benchmark_health.py           # Kiểm tra liêm chính & phân tầng dữ liệu benchmark
│   ├── build_benchmark.py                   # Khởi tạo file benchmark chuẩn
│   └── inspect_case.py                      # Công cụ kiểm tra thủ công từng ca benchmark (CLI)
├── tests/                                   # Bộ Unit Tests tự động (58 tests — unittest)
├── results/
│   ├── real_llm_trajectories.json           # Nhật ký tự sửa (openai/gpt-oss-120b)
│   ├── rq1_rq2_rq3_evaluation_tables.json   # Số liệu RQ1–RQ3 định dạng JSON (120B)
│   ├── rq1_rq2_rq3_paper_tables.md          # Bảng kết quả sạch đầy đủ (120B + Baseline 1 + XAI)
│   ├── qwen3_8_27b_paper_tables.md          # Bảng kết quả sạch trên qwen/qwen3.8-27b
│   ├── gpt_oss_20b_paper_tables.md          # Bảng kết quả sạch trên openai/gpt-oss-20b
│   ├── public_text2declare_benchmark.md     # Kết quả benchmark công khai Text2Declare (DSS 2026: 170 câu)
│   ├── public_text2declare_benchmark.json   # Số liệu chi tiết Text2Declare (JSON)
│   ├── public_v1_v2_benchmark.md            # Đối sánh ngoại vi V1 (80) & V2 (45) với van der Aa 2019 & DSS 2026
│   └── public_v1_v2_benchmark.json          # Số liệu chi tiết V1 & V2 (JSON)
├── real_llm_cache.json                      # Disk Cache lưu phản hồi LLM BPIC 2017 theo SHA-256
├── text2declare_llm_cache.json              # Disk Cache tách biệt cho Text2Declare (170 câu)
├── text2declare_v1_v2_llm_cache.json        # Disk Cache tách biệt cho External Validation V1 & V2 (125 câu)
├── vanilla_rag_real_cache.json              # Disk Cache cho Baseline 1 (Vanilla RAG)
├── requirements.txt                         # Danh sách thư viện phụ thuộc
└── README.md                                # Tài liệu tổng quan dự án
```

---

## 4. Hướng dẫn Cài đặt & Tái lập Thực nghiệm (Reproducibility)

### 4.1. Khởi tạo môi trường
Yêu cầu Python 3.11+ (khuyến nghị Python 3.12 / 3.13):

```powershell
# Tạo môi trường ảo và kích hoạt
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Cài đặt toàn bộ thư viện cần thiết
pip install -r requirements.txt
```

### 4.2. Cấu hình API Key (Groq API / OpenAI-compatible)
Tạo file `.env` tại thư mục gốc của dự án. Hệ thống hỗ trợ xoay tua nhiều API Key (Round-Robin Key Rotation) khi chạm giới hạn token:
```bash
GROQ_API_KEY=gsk_primary_key_here
GROQ_API_KEYS=gsk_primary_key,gsk_backup_key_1,gsk_backup_key_2
LLM_MODEL_NAME=openai/gpt-oss-120b
LLM_BASE_URL=https://api.groq.com/openai/v1
```

### 4.3. Chạy Bộ Kiểm thử Tự động (Unit Tests) & Kiểm tra Benchmark
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
.\.venv\Scripts\python.exe scripts/verify_benchmark_health.py
```

### 4.4. Chạy Thực nghiệm Đánh giá Đa Mô hình
```powershell
# Chạy đầy đủ Baseline 1 + Baseline 2 + Ablation + Citation Fidelity (Step 4.3) trên 120B
.\.venv\Scripts\python.exe scripts/run_clean_evaluation_without_b1.py --model openai/gpt-oss-120b --with-baseline1 --with-explanations

# Chạy trên model khác và lưu ra file riêng theo prefix
.\.venv\Scripts\python.exe scripts/run_clean_evaluation_without_b1.py --model qwen/qwen3.8-27b --out-prefix qwen3_8_27b
.\.venv\Scripts\python.exe scripts/run_clean_evaluation_without_b1.py --model openai/gpt-oss-20b --out-prefix gpt_oss_20b

# Tái lập tức thì 100% từ Disk Cache (không gọi API)
.\.venv\Scripts\python.exe scripts/run_clean_evaluation_without_b1.py --model openai/gpt-oss-120b --with-baseline1 --with-explanations --cache-only

# Kiểm chứng Oracle Ceiling & chạy / tái lập từ cache trên Text2Declare (170 câu) và V1/V2 (125 câu)
.\.venv\Scripts\python.exe scripts/run_public_text2declare_benchmark.py --oracle-check
.\.venv\Scripts\python.exe scripts/run_public_text2declare_benchmark.py --model openai/gpt-oss-120b --cache-only
.\.venv\Scripts\python.exe scripts/run_public_v1_v2_benchmark.py --model openai/gpt-oss-120b --cache-only
```
