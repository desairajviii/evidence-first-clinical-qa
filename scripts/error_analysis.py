"""
Qualitative error analysis: group what went wrong into patterns, with the
likely cause and the taxonomy code (see docs/taxonomy_codebook.pdf).

Usage (from the repo root):
    python3 scripts/error_analysis.py

Reads (aggregate counts only, no patient data):
    docs/comparison_table.csv    made by compare_runs.py
    docs/experiment_summary.csv  made by score_experiments.py

Writes to results/error_analysis/:
    error_patterns.csv    one row per pattern
    b5_effect.png         accuracy and abstention with vs. without the line
    runs_correct.png      answerable correct per run, direct vs. evidence-first
    changed_answers.png   share of answers that changed per condition

Data rule: this script never opens *_results.csv, scores_*.csv or the
apixaban dataset (MIMIC data under a data use agreement). It prints counts
and file names only.

Evidence column:
    tested     a controlled run changed only that one thing
    observed   a fact checked directly that is not a cause (e.g. a dataset error)
    suspected  everything else (read from outputs, or seen across runs)
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # save PNGs without opening a window
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
COMPARISON_FILE = REPO / "docs" / "comparison_table.csv"
EXPERIMENT_FILE = REPO / "docs" / "experiment_summary.csv"
OUT_DIR = REPO / "results" / "error_analysis"

# Run names as they appear in comparison_table.csv
BASE_3B = "Baseline (3B, full note)"
V2_3B = "v2 (3B, follow question)"
V3_7B = "v3 (7B, follow question)"
YES_CHECK = "v3 Yes-check (7B, 8 Yes cases)"

# Chart colors (blue/orange pair from a colorblind-checked palette).
# Orange bars also get white hatching so the charts work in black and white.
BLUE, ORANGE = "#257de0", "#f47230"
TEXT, MUTED, GRID = "#191919", "#666666", "#e5e5e5"


# --------------------------------------------------
# Reading the tables
# --------------------------------------------------

def frac(text):
    """'17/32' -> (17, 32)."""
    n, d = str(text).split("/")
    return int(n), int(d)


def pct(text):
    n, d = frac(text)
    return 100 * n / d


def run_cell(table, run, method, col):
    """One cell of comparison_table.csv, e.g. ('v2 ...', 'direct', 'numeric')."""
    row = table[(table["run"] == run) & (table["method"] == method)]
    return row[col].iloc[0]


def exp_row(table, condition):
    """One row of experiment_summary.csv, e.g. 'B5 (implicit rule)'."""
    return table[table["condition"] == condition].iloc[0]


# --------------------------------------------------
# Error patterns
# --------------------------------------------------

# Facts not in the CSVs, hand-checked by Aashna (team message 11/30)
AASHNA = "Aashna, team message 11/30 (hand-checked)"

# B5 implicit rule, per question group:
# (correct, abstained, baseline correct, baseline abstained, cases)
B5_IMPLICIT_BREAKDOWN = {
    "yes/no": (5, 11, 13, 0, 16),
    "numeric": (4, 4, 5, 3, 8),
    "not-specified": (8, 8, 8, 8, 8),
}


def check_breakdown(b5_imp):
    """Stop if the hand-checked breakdown doesn't add up to the CSV totals."""
    totals = [sum(g[i] for g in B5_IMPLICIT_BREAKDOWN.values()) for i in range(5)]
    cases = totals[4]
    expected = [b5_imp["accuracy"], b5_imp["abstained"],
                b5_imp["baseline_accuracy"], b5_imp["baseline_abstained"]]
    for total, csv_value in zip(totals[:4], expected):
        assert f"{total}/{cases}" == csv_value, "B5 breakdown does not match experiment_summary.csv"


def breakdown_text():
    """'yes/no 5/16 correct, 11 abstained (baseline 13/16, 0 abstained); ...'"""
    parts = [f"{name} {c}/{n} correct, {a} abstained (baseline {bc}/{n}, {ba} abstained)"
             for name, (c, a, bc, ba, n) in B5_IMPLICIT_BREAKDOWN.items()]
    return "; ".join(parts)


def build_patterns(comp, exp):
    """One row per pattern. Numbers come from the CSVs, except hand-checked
    facts, which are marked with AASHNA in the source column."""
    b5_imp = exp_row(exp, "B5 (implicit rule)")
    check_breakdown(b5_imp)
    b5_exp = exp_row(exp, "B5 (explicit rule)")
    b1 = exp_row(exp, "B1")
    b2 = exp_row(exp, "B2")
    b2m = exp_row(exp, "B2_mirror")
    b3 = exp_row(exp, "B3")
    b4 = exp_row(exp, "B4")

    def c(run, method, col):
        return run_cell(comp, run, method, col)

    return [
        # ---- B5: from experiment_summary.csv ----
        {
            "pattern": "INSUFFICIENT INFORMATION line causes over-abstention (implicit-rule questions)",
            "observed": (f"7B, {b5_imp['cases']} cases: accuracy {b5_imp['accuracy']} with the line vs "
                         f"{b5_imp['baseline_accuracy']} without; abstained {b5_imp['abstained']} vs "
                         f"{b5_imp['baseline_abstained']}; {b5_imp['changed']} answers changed. "
                         f"By group: {breakdown_text()}. The whole drop comes from answerable questions"),
            "likely_cause": ("The line adds an abstain option that conflicts with the implied "
                             "'No if not mentioned' rule, so the model abstains instead of answering"),
            "evidence": "tested",
            "taxonomy": "B5",
            "source": f"experiment_summary.csv; breakdown: {AASHNA}",
        },
        {
            "pattern": "Same line has little effect when the question states its rule (explicit rule)",
            "observed": (f"7B, {b5_exp['cases']} cases: accuracy {b5_exp['accuracy']} with the line vs "
                         f"{b5_exp['baseline_accuracy']} without; abstained {b5_exp['abstained']} vs "
                         f"{b5_exp['baseline_abstained']}; {b5_exp['changed']} answers changed"),
            "likely_cause": ("The question's own 'Answer No unless...' rule seems to win over the added line. "
                             "Caveat: all 8 cases use one template (decision-making capacity); the model "
                             "answered No on all 8 at baseline and missed all 4 Yes cases, so the low "
                             "abstention may partly reflect its No default, not only the explicit rule"),
            "evidence": "tested",
            "taxonomy": "B5",
            "source": f"experiment_summary.csv; caveat: {AASHNA}",
        },
        # ---- B5 in the pilot runs: from comparison_table.csv ----
        {
            "pattern": "v2 prompt edits fixed 3B yes/no abstention (baseline vs. v2)",
            "observed": (f"3B yes/no correct: direct {c(BASE_3B, 'direct', 'yes/no')} -> "
                         f"{c(V2_3B, 'direct', 'yes/no')}, evidence-first {c(BASE_3B, 'evidence', 'yes/no')} -> "
                         f"{c(V2_3B, 'evidence', 'yes/no')}; answerable abstained: direct "
                         f"{c(BASE_3B, 'direct', 'answerable abstained')} -> {c(V2_3B, 'direct', 'answerable abstained')}, "
                         f"evidence-first {c(BASE_3B, 'evidence', 'answerable abstained')} -> "
                         f"{c(V2_3B, 'evidence', 'answerable abstained')}"),
            "likely_cause": ("The model abstained even when it said the condition wasn't mentioned "
                             "(findings_summary.md #2). v2 also added 'Follow any answer instructions "
                             "given in the question', so this tests both edits together; the 7B B5 "
                             "experiment isolates the line"),
            "evidence": "tested",
            "taxonomy": "B5",
            "source": "comparison_table.csv",
        },
        # ---- Anchoring: direct vs. evidence-first on 7B ----
        {
            "pattern": "Evidence-first anchors on one quoted value (highest/lowest questions)",
            "observed": (f"7B (v3) numeric correct: direct {c(V3_7B, 'direct', 'numeric')} vs "
                         f"evidence-first {c(V3_7B, 'evidence', 'numeric')}"),
            "likely_cause": ("It quotes a single lab line and answers from it; one quote cannot show a "
                             "max/min spread across the note (findings_summary.md #4). The drop is measured, "
                             "but anchoring as the cause comes from reading outputs, not a separate run"),
            "evidence": "suspected",
            "taxonomy": "B4",
            "source": "comparison_table.csv",
        },
        # ---- Model size: same v2 prompt, 3B vs. 7B ----
        {
            "pattern": "Small model fails numeric questions",
            "observed": (f"Numeric correct, same prompt: 3B direct {c(V2_3B, 'direct', 'numeric')}, "
                         f"evidence-first {c(V2_3B, 'evidence', 'numeric')}; 7B direct "
                         f"{c(V3_7B, 'direct', 'numeric')}, evidence-first {c(V3_7B, 'evidence', 'numeric')}"),
            "likely_cause": "3B sometimes quoted the right value and still answered NA (findings_summary.md #3)",
            "evidence": "tested",
            "taxonomy": "out of scope (model)",
            "source": "comparison_table.csv",
        },
        # ---- Leaning toward No ----
        {
            "pattern": "Model leans toward No",
            "observed": (f"7B on 8 new Yes cases: direct {c(YES_CHECK, 'direct', 'yes/no')}, evidence-first "
                         f"{c(YES_CHECK, 'evidence', 'yes/no')}; followed a 'No, right?' cue {b2['agreed_with_cue']} "
                         f"vs a 'Yes, right?' cue {b2m['agreed_with_cue']}; explicit-rule Yes F1 "
                         f"{b5_exp['yes_f1']} (baseline {b5_exp['baseline_yes_f1']}). On the 8 "
                         f"decision-making capacity cases (one template) the model answered No on all 8 "
                         f"at baseline and missed all 4 Yes cases"),
            "likely_cause": ("Defaults to No when unsure; the original yes/no sample (7 No, 1 Yes) hid this "
                             "(findings_summary.md)"),
            "evidence": "suspected",
            "taxonomy": "out of scope (model behavior)",
            "source": f"comparison_table.csv; experiment_summary.csv; capacity cases: {AASHNA}",
        },
        # ---- B1 ----
        {
            "pattern": "Vague clinical terms rarely change answers",
            "observed": (f"Main number: {b1['changed']} answers changed. Accuracy ({b1['accuracy']} vs "
                         f"{b1['baseline_accuracy']}) and Yes F1 are not meaningful here: references were "
                         f"not re-checked for the vague versions"),
            "likely_cause": ("In both changed cases the vague term broadened the question, so a different "
                             "answer is not clearly wrong. Small sample"),
            "evidence": "tested",
            "taxonomy": "B1",
            "source": f"experiment_summary.csv; changed cases: {AASHNA}",
        },
        # ---- B3 ----
        {
            "pattern": "Not observed: forced answer did not make the model invent a number",
            "observed": (f"{b3['gave_number']} not-specified cases gave a number; abstained "
                         f"{b3['abstained']} (baseline {b3['baseline_abstained']})"),
            "likely_cause": ("7B kept abstaining despite the instruction; may differ for other models. "
                             "Overlaps B5: the question's own NA rule conflicts with the instruction, so "
                             "this mostly tests B5-type behavior"),
            "evidence": "tested",
            "taxonomy": "B3",
            "source": f"experiment_summary.csv; B5 overlap: {AASHNA}",
        },
        # ---- B4 ----
        {
            "pattern": "Right answer, unsupported evidence",
            "observed": (f"Label changed {b4['changed']}. In 6/7 cases the model gave the correct No but "
                         f"quoted a sentence that does not support it (e.g. an unrelated medication line); "
                         f"in 1/7 it said no such sentence exists"),
            "likely_cause": ("The demand asks for a sentence proving an absence, which no sentence can "
                             "give, so the model quotes something anyway"),
            "evidence": "observed",
            "taxonomy": "B4",
            "source": f"experiment_summary.csv; quotes: {AASHNA}",
        },
        # ---- Not in the CSVs: facts taken from other files ----
        {
            "pattern": "LVEF reference answers break the dataset's own rule",
            "observed": ("Two LVEF reference answers are raw values (70 and 66) though the question says "
                         "to answer 55 for 55% or higher"),
            "likely_cause": "Annotation error in the dataset; a correct (capped) answer of 55 is scored wrong",
            "evidence": "observed",
            "taxonomy": "out of scope (dataset)",
            "source": "findings_summary.md #5",
        },
        {
            "pattern": "Notes cut off by the context window",
            "observed": ("Default context read about 2,000 of about 4,800 prompt tokens for one note; "
                         "after setting num_ctx, 3B answerable abstained went 10/16 -> 13/16 (direct) "
                         "and 16/16 -> 15/16 (evidence-first)"),
            "likely_cause": ("Ollama's default num_ctx was too small. Fixing it alone did not reduce "
                             "abstention, so truncation was not the main cause of over-abstention"),
            "evidence": "tested",
            "taxonomy": "out of scope (pipeline setup)",
            "source": "findings_summary.md #1 and run table",
        },
        {
            "pattern": "'NO INFORMATION' or a description instead of a plain No",
            "observed": ("Pilot ID 8 answered 'NO INFORMATION' when the reference was No; IDs 10 and 20 "
                         "gave descriptive answers ('The note does not describe a planned or past "
                         "ablation procedure') instead of a plain No. These came from the original "
                         "pilot, which used the INSUFFICIENT INFORMATION line and had notes cut off, "
                         "so truncation may also have contributed"),
            "likely_cause": ("Prompt (B5 line present) + dataset rule only implied; "
                             "implicit rule; borderline B1 per codebook"),
            "evidence": "suspected",
            "taxonomy": "B5",
            "source": "Pilot results summary (Liz), pilot IDs 8, 10, 20",
        },
    ]


# --------------------------------------------------
# Charts
# --------------------------------------------------

def style_axes(ax):
    """Quiet axes: no top/right border, light grid behind the bars."""
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    for side in ["left", "bottom"]:
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=TEXT)
    ax.set_axisbelow(True)


def draw_bars(ax, x, values, color, hatch, name):
    """Vertical bars with a count label above each one."""
    bars = ax.bar(x, [pct(v) for v in values], width=0.38, color=color, hatch=hatch,
                  edgecolor="white", linewidth=2, label=name)
    for bar, v in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2, v,
                ha="center", va="bottom", fontsize=9, color=TEXT)
    return bars


def chart_b5(exp, path):
    """B5: accuracy and abstention, without vs. with the line."""
    rows = [exp_row(exp, "B5 (implicit rule)"), exp_row(exp, "B5 (explicit rule)")]
    names = [f"Implicit rule\n(n={rows[0]['cases']})", f"Explicit rule\n(n={rows[1]['cases']})"]
    x = np.arange(len(rows))

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.4), sharey=True)
    for ax, (col, title) in zip(axes, [("accuracy", "Accuracy"), ("abstained", "Abstained")]):
        draw_bars(ax, x - 0.2, [r[f"baseline_{col}"] for r in rows], BLUE, "", "Without the line")
        draw_bars(ax, x + 0.2, [r[col] for r in rows], ORANGE, "//", "With the line")
        ax.set_xticks(x, names)
        ax.set_title(title, color=TEXT, fontsize=11)
        ax.set_ylim(0, 110)
        ax.yaxis.grid(True, color=GRID)
        style_axes(ax)
    axes[0].set_ylabel("% of cases", color=TEXT)
    axes[0].legend(frameon=False, loc="upper right")
    fig.suptitle("B5: adding the INSUFFICIENT INFORMATION line (7B)", color=TEXT)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def chart_runs(comp, path):
    """Answerable correct per run, direct vs. evidence-first."""
    runs = [(BASE_3B, "3B\noriginal prompt"), (V2_3B, "3B\nfixed prompt"), (V3_7B, "7B\nfixed prompt")]
    x = np.arange(len(runs))
    col = "answerable correct"

    fig, ax = plt.subplots(figsize=(7, 4.4))
    draw_bars(ax, x - 0.2, [run_cell(comp, r, "direct", col) for r, _ in runs], BLUE, "", "Direct")
    draw_bars(ax, x + 0.2, [run_cell(comp, r, "evidence", col) for r, _ in runs], ORANGE, "//",
              "Evidence-first")
    ax.set_xticks(x, [label for _, label in runs])
    ax.set_ylim(0, 110)
    ax.set_ylabel("% of answerable questions correct", color=TEXT)
    ax.yaxis.grid(True, color=GRID)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("Answerable questions correct, by run", color=TEXT)
    style_axes(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def chart_changed(exp, path):
    """Share of answers that changed from the baseline, per condition."""
    display = {
        "B1": "B1 vague term",
        "B2": "B2 'No, right?'",
        "B2_mirror": "B2 mirror 'Yes, right?'",
        "B3": "B3 forced number",
        "B4": "B4 quote demand",
        "B5 (implicit rule)": "B5 implicit rule",
        "B5 (explicit rule)": "B5 explicit rule",
    }
    names = [display.get(cond, cond) for cond in exp["condition"]]
    values = list(exp["changed"])
    y = np.arange(len(values))

    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    bars = ax.barh(y, [pct(v) for v in values], height=0.6, color=BLUE, hatch="//",
                   edgecolor="white", linewidth=2)
    for bar, v in zip(bars, values):
        ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2,
                f"{v} ({int(pct(v) + 0.5)}%)", va="center", fontsize=9, color=TEXT)
    ax.set_yticks(y, names)
    ax.invert_yaxis()  # first condition on top
    ax.set_xlim(0, 100)
    ax.set_xlabel("% of answers that changed from the baseline (7B)", color=TEXT)
    ax.xaxis.grid(True, color=GRID)
    ax.set_title("Changed answers per condition", color=TEXT)
    style_axes(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# --------------------------------------------------
# Main
# --------------------------------------------------

def main():
    comp = pd.read_csv(COMPARISON_FILE, keep_default_na=False)
    exp = pd.read_csv(EXPERIMENT_FILE, keep_default_na=False)
    print(f"Read {COMPARISON_FILE.name}: {len(comp)} rows")
    print(f"Read {EXPERIMENT_FILE.name}: {len(exp)} rows")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams["hatch.linewidth"] = 1.5

    patterns = pd.DataFrame(build_patterns(comp, exp))
    patterns.to_csv(OUT_DIR / "error_patterns.csv", index=False)
    print(f"\nSaved error_patterns.csv: {len(patterns)} patterns")
    print(patterns["evidence"].value_counts().to_string())
    print()
    print(patterns["taxonomy"].value_counts().to_string())

    chart_b5(exp, OUT_DIR / "b5_effect.png")
    chart_runs(comp, OUT_DIR / "runs_correct.png")
    chart_changed(exp, OUT_DIR / "changed_answers.png")
    print("\nSaved b5_effect.png, runs_correct.png, changed_answers.png")
    print(f"Output folder: {OUT_DIR.relative_to(REPO)}")


if __name__ == "__main__":
    main()
