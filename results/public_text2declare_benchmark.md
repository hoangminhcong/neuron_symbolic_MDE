# Kết quả Kiểm chứng Trên Bộ Benchmark Công khai: Text2Declare (DSS 2026 | 170 Câu, 11 Mẫu DECLARE)

- **Nguồn dữ liệu chính thức**: `gyunamister/text2declare` (`test_data.csv`, 170 câu kiểm thử; 11 ví dụ few-shot sạch chọn hoàn toàn từ `training_data.csv`, 0 trùng lặp tập test).
- **Hàm chấm chính thức**: `constraint_evaluator.py` nguyên bản của tác giả (`α = 2` & `α = 4`); các câu trống được ghi `` để tính 0 điểm (khắc phục lỗi bỏ qua câu thiếu).
- **Trần kiến trúc (Oracle Ceiling)**: `170/170` câu biên dịch thành công (`Template Acc = 100.0%`, `F1 (α=2) = 0.9985`).

## Bảng Đối sánh Chất lượng & Hiệu năng trên `Text2Declare` (170 câu công khai)

| Phương pháp / Hệ thống | Cần Fine-tune GPU? | Đúng Mẫu (%) ↑ | Precision (α=2) ↑ | Recall (α=2) ↑ | **F1 (α=2)** ↑ | F1 (α=4) ↑ | Đảo chiều (%) ↓ | Avg Calls | Avg Est. Tokens |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Few-Shot (Gemma-7b, DSS 2026) *(Gốc DSS 2026)* | Không | 45.88% | 0.2676 | 0.2676 | **0.2676** | 0.3337 | 4.76% | — | — |
| Few-Shot CoT (Gemma-7b-it, DSS 2026) *(Gốc DSS 2026)* | Không | 56.47% | 0.5980 | 0.5980 | **0.5980** | 0.5878 | 7.14% | — | — |
| Fine-tuned LLM (Gemma-7b, DSS 2026 — Supervised) *(Gốc DSS 2026)* | Có (GPU ≥16GB) | 99.41% | 0.9113 | 0.9113 | **0.9113** | 0.9398 | 0.79% | — | — |
| **Direct AST One-Shot (openai/gpt-oss-120b)** | **Không (0h GPU)** | **85.88%** | 0.7951 | 0.7951 | **0.7951** | 0.8180 | **1.59%** | 1.0 | 1051.3 |
| **Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)** | **Không (0h GPU)** | **85.88%** | 0.7882 | 0.7882 | **0.7882** | 0.8133 | **0.0%** | 1.0 | 1890.9 |
| **Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT)** | **Không (0h GPU)** | **85.29%** | 0.7799 | 0.7799 | **0.7799** | 0.8057 | **0.0%** | 2.16 | 3178.1 |

## Độ đúng mẫu theo từng Template (Per-Template Accuracy %)

| Hệ thống | AtLeastOne | AtMostOne | ChainPrecedence | ChainResponse | CoExistence | End | Init | NotCoExistence | Precedence | RespondedExistence | Response |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Few-Shot (Gemma-7b, DSS 2026) | 0.0% | 44.44% | 0.0% | 72.73% | 35.29% | 69.23% | 50.0% | 68.18% | 50.0% | 44.44% | 42.86% |
| Few-Shot CoT (Gemma-7b-it, DSS 2026) | 100.0% | 100.0% | 0.0% | 72.73% | 23.53% | 38.46% | 16.67% | 95.45% | 85.0% | 50.0% | 39.29% |
| Fine-tuned LLM (Gemma-7b, DSS 2026 — Supervised) | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 95.0% | 100.0% | 100.0% |
| Direct AST One-Shot (openai/gpt-oss-120b) | 100.0% | 100.0% | 100.0% | 90.91% | 100.0% | 69.23% | 83.33% | 100.0% | 95.0% | 33.33% | 85.71% |
| Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT) | 100.0% | 100.0% | 100.0% | 90.91% | 100.0% | 76.92% | 75.0% | 100.0% | 100.0% | 11.11% | 96.43% |
| Deontic PIM + Counterfactual Probing (openai/gpt-oss-120b, Zero-FT) | 90.0% | 100.0% | 100.0% | 90.91% | 100.0% | 69.23% | 75.0% | 100.0% | 100.0% | 11.11% | 100.0% |
