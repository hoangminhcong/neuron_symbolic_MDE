# Springer LNCS Manuscript Package (`<= 12 pages` including References)

## Included Files
- `main.tex` — Complete Springer LNCS manuscript (`\documentclass[runningheads]{llncs}`, ~11.2–11.8 estimated pages including References).
- `references.bib` — 20 verified BibTeX references (`splncs04` style, 100% matched with `\cite{...}` in `main.tex`).
- `figures/fig1_architecture.pdf` (and `.png`) — Stage 1–4 Behavioral-Aware Deontic Neuro-Symbolic architecture + Article 14(1) running example.
- `figures/fig2_ablation_v2.pdf` (and `.png`) — (a) BPIC 2017 `HELDOUT_TEST` cross-model Macro-F1; (b) External V2 confounder separation staircase.
- `generate_figures.py` — Script that regenerates both vector figures directly from `results/*.json`.

## 3-Step Compilation on Overleaf (Springer Official LNCS Template)
1. Open Overleaf → **New Project** → **Templates** → search **"Springer Lecture Notes in Computer Science (LNCS)"** (this provides official `llncs.cls` and `splncs04.bst`).
2. Upload `main.tex`, `references.bib`, and the `figures/` folder (`fig1_architecture.pdf`, `fig2_ablation_v2.pdf`) into the Overleaf project, replacing the template's sample `.tex`.
3. Update `\author{...}`, `\institute{...}`, and `\email{...}` in `main.tex`, then click **Recompile** (`pdfLaTeX`).

## Quick Fine-Tuning Tips if Overleaf PDF Page Count Slightly Shifts
- **If 12.2–12.5 pages**: Reduce `\vspace` slightly around figures/tables (`\vspace{-4pt}` before `\caption`) or trim 2–3 lines in Section 6.
- **If 10.5–11.0 pages**: You have ~1 page of comfortable margin to expand the Case Study (`R15`, `R05`, `R18`, `R03`) or add a compact summary of the 8 adversarial traps (`R23–R30`).
