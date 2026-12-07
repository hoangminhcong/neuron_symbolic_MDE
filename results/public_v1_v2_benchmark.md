# Kết quả Kiểm chứng Ngoại vi `V1` (80 câu) & `V2` (45 câu): Đối sánh 3 Thế hệ Nghiên cứu

- **Tập dữ liệu chính thức**: `gyunamister/text2declare/data/external_validation/baseline_declare_extraction_van_der_Aa_2019/` (`test_set_V1.csv`: 80 câu đa miền; `test_set_V2.csv`: 45 câu gốc của *van der Aa et al., CAiSE 2019*).
- **Công bằng phương pháp**: Sử dụng nguyên bộ lược đồ mở 11 mẫu DECLARE (không thu hẹp về 4 mẫu) và 11 ví dụ few-shot sạch rút từ `training_data.csv` (0 trùng lặp `V1 ∪ V2`), tương đương với Fine-tuned Gemma-7b của *Park et al. (DSS 2026)*.
- **Hàm chấm chính thức**: `constraint_evaluator.py` nguyên bản (`α = 2` & `α = 4`).

## Bảng Đối sánh Trực tiếp 3 Thế hệ Nghiên cứu trên `V1` (80 câu) & `V2` (45 câu)

| Tập | Phương pháp / Công trình | Cần Fine-tune GPU? | Đúng Mẫu (%) ↑ | **F1 (α=2)** ↑ | F1 (α=4) ↑ | Đảo chiều (%) ↓ | Avg Calls | Avg Est. Tokens |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **V1** | van der Aa et al. *(CAiSE 2019 — Rule-based NLP)* | Không | 53.8% | — | — | — | — | — |
| **V1** | Park et al. *(DSS 2026 — Fine-tuned Gemma-7b, 849 mẫu)* | Có (GPU ≥16GB) | 98.75% | **0.9000** | 0.9300 | 0.0% | — | — |
| **V1** | **Direct AST One-Shot (openai/gpt-oss-120b)** | **Không (0h GPU)** | **90.0%** | **0.7771** | 0.8192 | **4.62%** | 1.0 | 1041.1 |
| **V1** | **Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)** | **Không (0h GPU)** | **92.5%** | **0.7990** | 0.8413 | **0.0%** | 1.0 | 1881.6 |
| **V1** | **Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT)** | **Không (0h GPU)** | **92.5%** | **0.7990** | 0.8413 | **0.0%** | 2.01 | 2901.1 |
| **V2** | van der Aa et al. *(CAiSE 2019 — Rule-based NLP)* | Không | 82.2% | — | — | — | — | — |
| **V2** | Park et al. *(DSS 2026 — Fine-tuned Gemma-7b, 849 mẫu)* | Có (GPU ≥16GB) | 95.56% | **0.9222** | 0.9333 | 2.5% | — | — |
| **V2** | **Direct AST One-Shot (openai/gpt-oss-120b)** | **Không (0h GPU)** | **75.56%** | **0.8167** | 0.7963 | **7.5%** | 1.0 | 1040.3 |
| **V2** | **Direct AST + Permission Hint (openai/gpt-oss-120b, Control)** | **Không (0h GPU)** | **91.11%** | **0.8833** | 0.8926 | **0.0%** | 1.0 | 1100.7 |
| **V2** | **Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)** | **Không (0h GPU)** | **97.78%** | **0.9278** | 0.9444 | **0.0%** | 1.0 | 1880.7 |
| **V2** | **Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT)** | **Không (0h GPU)** | **95.56%** | **0.9167** | 0.9296 | **0.0%** | 2.18 | 3167.7 |

## Độ đúng mẫu theo từng Template (Per-Template Accuracy %)

### Tập V1 (80 câu)
| Hệ thống | End | Init | Precedence | Response |
| :--- | :---: | :---: | :---: | :---: |
| Park et al. Fine-tuned Gemma-7b (DSS 2026) | 100.0% | 91.67% | 100.0% | 100.0% |
| Direct AST One-Shot (openai/gpt-oss-120b) | 66.67% | 83.33% | 92.86% | 91.89% |
| Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT) | 0.0% | 83.33% | 100.0% | 97.3% |
| Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT) | 0.0% | 83.33% | 100.0% | 97.3% |

### Tập V2 (45 câu)
| Hệ thống | End | Init | Precedence | Response |
| :--- | :---: | :---: | :---: | :---: |
| Park et al. Fine-tuned Gemma-7b (DSS 2026) | 100.0% | 100.0% | 96.15% | 92.86% |
| Direct AST One-Shot (openai/gpt-oss-120b) | 100.0% | 100.0% | 73.08% | 71.43% |
| Direct AST + Permission Hint (openai/gpt-oss-120b, Control) | 100.0% | 100.0% | 100.0% | 71.43% |
| Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT) | 100.0% | 100.0% | 96.15% | 100.0% |
| Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT) | 100.0% | 100.0% | 92.31% | 100.0% |
