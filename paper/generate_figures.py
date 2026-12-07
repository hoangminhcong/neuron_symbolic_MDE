"""Generate publication-grade vector PDF & 300-DPI PNG figures for the Springer LNCS paper
directly from verified experimental JSON files."""

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = PROJECT_ROOT / "paper" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "#1B365D"
BLUE = "#2B5B84"
TEAL = "#0F766E"
AMBER = "#B45309"
SLATE = "#475569"
LIGHT_BLUE = "#EBF2F7"
LIGHT_TEAL = "#E6F4F1"
LIGHT_AMBER = "#FEF3C7"
LIGHT_GRAY = "#F8FAFC"
BORDER = "#94A3B8"


def draw_box(ax, x, y, w, h, title, body, fc, ec, title_color=NAVY, fontsize_title=9.8, fontsize_body=8.5):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.008,rounding_size=0.018",
        facecolor=fc, edgecolor=ec, linewidth=1.35, zorder=3
    )
    ax.add_patch(box)
    ax.text(
        x + w / 2, y + h - 0.020, title,
        ha="center", va="top", fontsize=fontsize_title, fontweight="bold",
        color=title_color, family="DejaVu Sans", zorder=4
    )
    ax.plot(
        [x + 0.012, x + w - 0.012], [y + h - 0.068, y + h - 0.068],
        color=ec, linewidth=0.75, alpha=0.55, zorder=4
    )
    ax.text(
        x + w / 2, y + h - 0.088, body,
        ha="center", va="top", fontsize=fontsize_body,
        color="#0F172A", family="DejaVu Sans", linespacing=1.30, zorder=4
    )


def draw_arrow(ax, x1, y1, x2, y2, color=NAVY, style="-|>", rad=0.0, ls="-", lw=1.5):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle=style, mutation_scale=11.5,
        connectionstyle=f"arc3,rad={rad}",
        color=color, linestyle=ls, linewidth=lw, zorder=5
    )
    ax.add_patch(arr)


def generate_fig1_architecture():
    fig, ax = plt.subplots(figsize=(9.2, 3.85))
    ax.set_xlim(0, 1.0)
    ax.set_ylim(0, 0.72)
    ax.axis("off")

    # Stage 1
    draw_box(
        ax, 0.010, 0.245, 0.192, 0.365,
        "1. Preprocessing",
        "Directive 2008/48/EC\n(77 clauses) +\nBPIC 2017 Log\n(31,509 cases)\n\nDECLARE Profile B(L):\nSupPrec/Resp/Ch, Pco, Unary",
        fc=LIGHT_GRAY, ec=SLATE, title_color=NAVY
    )

    # Stage 2
    draw_box(
        ax, 0.286, 0.245, 0.208, 0.365,
        "2. Deontic MDE",
        "BM25 + B(L) Priors\n↓\nLLM (T=0, JSON PIM)\n↓\nM2M Compiler:\nPerm. → Precedence\nAdvisory + Override",
        fc=LIGHT_BLUE, ec=BLUE, title_color=NAVY
    )

    # Stage 3
    draw_box(
        ax, 0.534, 0.245, 0.212, 0.365,
        "3. Probing & Logic",
        "Numeric Entity Guard\n↓\nCounterfactual Prober\n(τ+, τ−, Case C) +\nFormula-Blind Judge\n↓\nVacuity + Declare4Py",
        fc=LIGHT_TEAL, ec=TEAL, title_color=TEAL
    )

    # Stage 4
    draw_box(
        ax, 0.786, 0.245, 0.204, 0.365,
        "4. Guard Φ & XAI",
        "Epistemic Guard Φ\n(3-Valued Verdict):\n• ENTAILED\n• CONTRADICTED\n• BASELESS\n↓\nJustification Tree +\nGrounding Guard",
        fc=LIGHT_AMBER, ec=AMBER, title_color=AMBER
    )

    # Main forward arrows (Stage 1 -> 2 spacious 0.084 gap for explicit data-flow label!)
    draw_arrow(ax, 0.212, 0.427, 0.276, 0.427, color=NAVY)
    ax.text(
        0.244, 0.452, "Clauses\n+ B(L)",
        ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=NAVY, linespacing=1.10
    )
    draw_arrow(ax, 0.503, 0.427, 0.525, 0.427, color=NAVY)
    draw_arrow(ax, 0.755, 0.427, 0.777, 0.427, color=NAVY)

    # Feedback loop: Stage 3 -> Stage 2 (CEGIS-inspired repair — only on valid diagnostic/disagreement)
    draw_arrow(ax, 0.640, 0.623, 0.390, 0.623, color="#DC2626", rad=0.12, ls="--", lw=1.5)
    ax.text(
        0.515, 0.672, "CEGIS-Inspired Repair (valid diagnostic / judge disagreement, ≤ 5 rounds)",
        ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#B91C1C"
    )

    # Safe abstention paths (Stage 2 Zero-Retry & Stage 3 Trap/Max-Retry -> Stage 4 BASELESS)
    draw_arrow(ax, 0.390, 0.231, 0.888, 0.231, color=AMBER, rad=0.095, ls=":", lw=1.55)
    draw_arrow(ax, 0.640, 0.231, 0.880, 0.231, color="#B45309", rad=0.06, ls=":", lw=1.35)
    ax.text(
        0.635, 0.156, "Non-Conclusive Abstention (Exempt / Unsupported / Insuff. Evid. / Repair Unresolved) → BASELESS",
        ha="center", va="top", fontsize=7.9, style="italic", color=AMBER, fontweight="bold"
    )

    # Lifecycle-aligned BPIC 2017 operationalization strip (Article 8(1) R17)
    strip = FancyBboxPatch(
        (0.010, 0.012), 0.980, 0.104,
        boxstyle="round,pad=0.008,rounding_size=0.018",
        facecolor="#F1F5F9", edgecolor=NAVY, linewidth=1.0, zorder=3
    )
    ax.add_patch(strip)
    ax.text(
        0.50, 0.088,
        "Lifecycle-Aligned BPIC 2017 Operationalization — Article 8(1) Creditworthiness Proxy (R17):",
        ha="center", va="center", fontsize=8.4, fontweight="bold", color=NAVY, zorder=4
    )
    ax.text(
        0.50, 0.040,
        "PIM: [OBLIGATION, Prereq., O_Create Offer, A_Pending, CreditScore>0] → Precedence(O_Create Offer[CreditScore>0], A_Pending) → 4.2 ms/trace",
        ha="center", va="center", fontsize=7.3, color="#0F172A", zorder=4
    )

    plt.tight_layout(pad=0.12)
    fig.savefig(FIG_DIR / "fig1_architecture.pdf", bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig1_architecture.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved fig1_architecture.pdf and .png")


def generate_fig2_results():
    # Load verified JSON data directly from disk
    d120 = json.loads((PROJECT_ROOT / "results" / "rq1_rq2_rq3_evaluation_tables.json").read_text(encoding="utf-8"))
    d27 = json.loads((PROJECT_ROOT / "results" / "qwen3_8_27b_evaluation_tables.json").read_text(encoding="utf-8"))
    d20 = json.loads((PROJECT_ROOT / "results" / "gpt_oss_20b_evaluation_tables.json").read_text(encoding="utf-8"))
    dv12 = json.loads((PROJECT_ROOT / "results" / "public_v1_v2_benchmark.json").read_text(encoding="utf-8"))

    def get_heldout_f1(d, prefix):
        for k, v in d["table2_rq2_by_split"]["heldout_test"].items():
            if k.startswith(prefix):
                return float(v["Macro_F1"])
        raise KeyError(prefix)

    models = ["gpt-oss-20b\n(20B)", "qwen3.8-27b\n(27B)", "gpt-oss-120b\n(120B)"]
    b2_f1 = [
        get_heldout_f1(d20, "Baseline 2"),
        get_heldout_f1(d27, "Baseline 2"),
        get_heldout_f1(d120, "Baseline 2"),
    ]
    full_f1 = [
        get_heldout_f1(d20, "Full Neuro-Symbolic"),
        get_heldout_f1(d27, "Full Neuro-Symbolic"),
        get_heldout_f1(d120, "Full Neuro-Symbolic"),
    ]

    v2 = dv12["splits"]["V2"]
    v2_labels = [
        "van der Aa\n(CAiSE'19)",
        "Direct AST\n(120B)",
        "Direct AST\n+Perm Hint",
        "Fine-tuned\nGemma-7b*",
        "Deontic PIM\n(Zero-FT)",
    ]
    v2_acc = [
        v2["van_der_aa_2019_published"]["template_accuracy_pct"],
        v2["evaluated_systems"]["Direct AST One-Shot (openai/gpt-oss-120b)"]["template_accuracy_pct"],
        v2["evaluated_systems"]["Direct AST + Permission Hint (openai/gpt-oss-120b, Control)"]["template_accuracy_pct"],
        v2["park_dss_2026_finetuned_gemma7b"]["template_accuracy_pct"],
        v2["evaluated_systems"]["Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)"]["template_accuracy_pct"],
    ]
    v2_rev = [
        None,
        v2["evaluated_systems"]["Direct AST One-Shot (openai/gpt-oss-120b)"]["reversed_direction_pct"],
        v2["evaluated_systems"]["Direct AST + Permission Hint (openai/gpt-oss-120b, Control)"]["reversed_direction_pct"],
        v2["park_dss_2026_finetuned_gemma7b"]["reversed_direction_pct"],
        v2["evaluated_systems"]["Deontic PIM Compiler (openai/gpt-oss-120b, Zero-FT)"]["reversed_direction_pct"],
    ]

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.0})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 3.35), gridspec_kw={"width_ratios": [1.0, 1.25]})

    # Panel (a): BPIC 2017 HELDOUT_TEST Cross-Model Macro-F1
    x = np.arange(len(models))
    w = 0.34
    bars1 = ax1.bar(x - w / 2, b2_f1, width=w, label="Baseline 2 (One-Shot)", color="#94A3B8", edgecolor="#475569", linewidth=0.7)
    bars2 = ax1.bar(x + w / 2, full_f1, width=w, label="Full Proposed Pipeline", color=NAVY, edgecolor="#0F172A", linewidth=0.7)

    for b in bars1:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.015, f"{b.get_height():.3f}", ha="center", va="bottom", fontsize=7.2, color="#334155")
    for b, base_v in zip(bars2, b2_f1):
        gain = b.get_height() - base_v
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.015, f"{b.get_height():.3f}\n(+{gain:.2f})", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color=NAVY)

    ax1.set_xticks(x)
    ax1.set_xticklabels(models, fontsize=7.8)
    ax1.set_ylim(0.0, 1.04)
    ax1.set_ylabel("Macro-F1 on HELDOUT_TEST (150 items)", fontsize=8.0, fontweight="bold", color=NAVY)
    ax1.set_title("(a) BPIC 2017 Unseen Held-Out Generalization", fontsize=8.6, fontweight="bold", color=NAVY, pad=8)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.legend(loc="upper left", frameon=True, fontsize=7.3)

    # Panel (b): External V2 Confounder Separation Staircase
    x2 = np.arange(len(v2_labels))
    colors = ["#CBD5E1", "#94A3B8", "#60A5FA", "#F59E0B", TEAL]
    bars_v2 = ax2.bar(x2, v2_acc, width=0.56, color=colors, edgecolor="#1E293B", linewidth=0.75)

    for i, (b, acc, rev) in enumerate(zip(bars_v2, v2_acc, v2_rev)):
        rev_str = f"\nRev:{rev:.1f}%" if rev is not None else "\n(Rule NLP)"
        ax2.text(
            b.get_x() + b.get_width() / 2, acc + 1.2,
            f"{acc:.2f}%{rev_str}",
            ha="center", va="bottom",
            fontsize=6.9,
            fontweight="bold" if i in (2, 4) else "normal",
            color=TEAL if i == 4 else "#1E293B"
        )

    # Highlight pure architectural gain cleanly ABOVE bars 2 -> 4 (no bar overlap)
    ax2.annotate(
        "", xy=(4.0, 108.5), xytext=(2.0, 108.5),
        arrowprops=dict(arrowstyle="<->", color=TEAL, lw=1.2)
    )
    ax2.text(
        3.0, 111.0, "+6.67% Pure Architectural Gain (Response: 71.4% → 100%)",
        ha="center", va="bottom", fontsize=6.8, fontweight="bold", color=TEAL,
        bbox=dict(boxstyle="round,pad=0.22", facecolor=LIGHT_TEAL, edgecolor=TEAL, lw=0.8)
    )

    ax2.set_xticks(x2)
    ax2.set_xticklabels(v2_labels, fontsize=7.4)
    ax2.set_ylim(50.0, 121.0)
    ax2.set_ylabel("Template Accuracy (%)", fontsize=8.0, fontweight="bold", color=NAVY)
    ax2.set_title("(b) External Benchmark V2 (45 items): Prompt vs. Architecture", fontsize=8.6, fontweight="bold", color=NAVY, pad=8)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(pad=0.8)
    fig.savefig(FIG_DIR / "fig2_ablation_v2.pdf", bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig2_ablation_v2.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Saved fig2_ablation_v2.pdf and .png")


if __name__ == "__main__":
    generate_fig1_architecture()
    generate_fig2_results()
