# CS 6120 Final Project - Group 7

**Evaluating Evidence-First LLM Prompting for Clinical Trial Eligibility Screening**

This repo holds the code and documentation for our pilot study comparing
direct prompting vs. evidence-first prompting on the
[MIMIC-IV-Ext-Apixaban-Trial-Criteria-Questions](https://physionet.org/content/mimic-iv-ext-apixaban-trial/1.0.0/)
dataset, plus the follow-up work building toward a taxonomy of clinical
prompting issues (per our professor's guidance on 11/13).

## Important: data access

This project uses restricted-access PhysioNet data (MIMIC-IV-Note and the
Apixaban trial criteria extension). **No patient data, note text, or model
responses derived from patient notes are stored in this repo.** Anyone
running these scripts needs their own PhysioNet credentialing, CITI
training, and signed Data Use Agreement, and must supply their own local
copy of `apixaban_dataset.csv`.

The annotation study in `annotation/` uses synthetic prompts paraphrased
from the dataset's question templates, with one-line synthetic note
summaries. It contains no patient data and can be rerun without PhysioNet
access.

## Repo structure

```
.
├── scripts/              # All pilot + follow-up experiment scripts
│   ├── prepare_pilot.py          # Builds the balanced 24-case pilot sample
│   ├── run_clean_pilot.py        # Original pilot run (Qwen 2.5 3B)
│   ├── run_baseline_ctx.py       # Rerun with explicit num_ctx (rules out truncation)
│   ├── run_v2_follow_question.py # v2/v3 runs (prompt fix + 7B model); also used for the Yes-check run
│   ├── add_yes_cases.py          # Samples 8 extra Yes-labeled cases to check No-bias
│   ├── check_default_context.py  # Diagnostic: compares default vs. explicit context window
│   ├── check_questions.py        # Checks which question templates state their answer rule
│   ├── score_results.py          # Scores a results file (correct / wrong / abstained)
│   ├── compare_runs.py           # Builds the cross-run comparison table
│   ├── agreement.py              # Inter-rater agreement (Cohen's kappa) for the taxonomy annotation study
│   └── error_analysis.py         # Qualitative error analysis: error-patterns table + 3 charts
├── docs/
│   ├── Pilot_exp_procedure_description.pdf  # Step-by-step setup + run log
│   ├── Pilot_results_summary.pdf            # Original pilot findings
│   ├── findings_summary.md                  # v2/v3 follow-up findings
│   ├── comparison_table.csv                 # Aggregate scores across all runs (no patient data)
│   └── taxonomy_codebook.pdf                # Taxonomy definitions, annotation rules, agreement protocol
├── annotation/           # Taxonomy annotation study (no patient data)
│   ├── README.md                     # Study overview, results, how to rerun
│   ├── annotation_sheet_template.xlsx
│   └── results/                      # Both annotators' labels, design key, agreement output
│       └── experiment_check/         # Annotators' check of the controlled-experiment prompt variations
├── results/
│   └── error_analysis/           # error_patterns.csv + 3 charts (aggregate counts only, no patient data)
├── .gitignore
└── README.md
```

## Pipeline, in order

1. **Setup**: Ollama (local inference) + the target model pulled locally.
   See `docs/Pilot_exp_procedure_description.pdf` for exact setup steps.
2. **`prepare_pilot.py`**: samples a balanced 24-case pilot from the full
   2,300-row dataset (8 yes/no, 8 numeric, 8 marked `not_specified`).
3. **Run an experiment script** (one of `run_clean_pilot.py`,
   `run_baseline_ctx.py`, or `run_v2_follow_question.py`, depending on which
   iteration you're reproducing — see "Run history" below).
4. **`score_results.py <results_file>.csv`**: scores one results file against
   the dataset's reference answers.
5. **`compare_runs.py`**: aggregates all scored runs into one comparison
   table (`comparison_table.csv`).
6. **`agreement.py`**: computes inter-rater agreement for the taxonomy
   annotation study (see `annotation/README.md`).
7. **`error_analysis.py`**: qualitative error analysis. Reads only
   `docs/comparison_table.csv` and `docs/experiment_summary.csv` (no patient
   data) and writes `results/error_analysis/`: an error-patterns table and
   three charts. Run from the repo root: `python3 scripts/error_analysis.py`
   (needs `matplotlib`).

## Run history (what changed each time, and why)

| Run | Script | Model | Change from previous | Key result |
|---|---|---|---|---|
| Original pilot | `run_clean_pilot.py` | Qwen 2.5 3B | — | Evidence-first abstained on all 24 cases; suspected context truncation |
| Baseline (ctx) | `run_baseline_ctx.py` | Qwen 2.5 3B | Explicit `num_ctx=8192` | Ruled out truncation as the cause (see `check_default_context.py`) |
| v2 | `run_v2_follow_question.py` | Qwen 2.5 3B | Removed the "INSUFFICIENT INFORMATION" instruction line | Fixed most yes/no abstentions (2/16 → 7/16 correct) |
| v3 | `run_v2_follow_question.py` | Qwen 2.5 7B | Same prompt as v2, bigger model | 13/16 direct, 10/16 evidence-first correct |
| v3 Yes-check | `run_v2_follow_question.py` | Qwen 2.5 7B | 8 new Yes-labeled cases (`add_yes_cases.py`) | Confirmed earlier scores were partly inflated by a No-heavy sample |

Full detail and interpretation: `docs/findings_summary.md`.

## Known issues / limitations (carried forward into the taxonomy work)

- **Evidence-first can anchor on a single value** on "highest/lowest" numeric
  questions, quoting one lab result and answering from it alone.
- **Two LVEF reference answers break the dataset's own stated rule**
  (should be capped at 55, but are recorded as 70 and 66).
- **Only 1 of 15 yes/no question templates explicitly states its answer
  rule** ("Answer No unless..."); the other 14 only imply it, which is a
  concrete example of the "prompt wording" taxonomy category.

## Taxonomy of clinical prompting issues (in progress)

Following professor feedback on 11/13, the project is extending beyond the
direct-vs-evidence-first comparison into a taxonomy of prompting issues.
Categories scorable against existing reference answers (owned by Aashna):
ambiguous terminology, leading/confirmatory language, requests for
unsupported decisions, inadequate-evidence instructions.

Categories requiring manual annotation (open, assigned 11/25): missing
context, missing timing, unclear task format, incorrect assumptions.

### Refined taxonomy and annotation study (added 11/27)

The draft categories above were refined into seven categories in two
dimensions, each defined by a single yes/no test. Full definitions and
annotation rules: `docs/taxonomy_codebook.pdf`.

| Code | Category | Dimension |
|---|---|---|
| A1 | Missing context (incl. time window) | Information provided |
| A2 | Unsupported premise | Information provided |
| B1 | Ambiguous request | Language & instructions |
| B2 | Leading framing | Language & instructions |
| B3 | Forced answer | Language & instructions |
| B4 | Unsatisfiable evidence demand | Language & instructions |
| B5 | Conflicting answer rule | Language & instructions |

Two annotators independently labeled 46 synthetic prompts with these
categories, after a 10-item calibration round. Mean Cohen's κ across
categories was 0.85 (B3–B5 = 1.00, B2 = 0.91, B1 = 0.80, A2 = 0.70,
A1 = 0.56). Disagreements clustered on two boundaries (A1 vs B1, A2 vs B4),
which were settled in adjudication and added to the codebook as explicit
rules. Details: `annotation/README.md`.

Both annotators also labeled one example of each prompt variation used in
the controlled experiments, to check that each variation tests its intended
category. B2, B4 and B5 matched; the B3 variation read mainly as B5, and B1
depended on the note's content. Details:
`annotation/results/experiment_check/README.md`.

## Qualitative error analysis (added 11/30)

`scripts/error_analysis.py` groups the errors from all runs and experiments
into 12 patterns. Each pattern has what was observed, the likely cause, a
taxonomy code, and an evidence label: **tested** (a controlled run changed
only that one thing), **observed** (a fact checked directly), or
**suspected** (everything else). The result is 7 tested, 2 observed and
3 suspected. Numbers come from the summary CSVs. Hand-checked facts are
marked with their source.

Main patterns:
- **B5 conflicting answer rule is the largest effect.** Adding the
  INSUFFICIENT INFORMATION line dropped 7B accuracy from 26/32 to 17/32
  (abstained 11/32 → 23/32). The whole drop came from answerable questions.
  It had little effect when the question states its rule (4/8 both ways).
- **B4: right answer, unsupported evidence.** When asked to quote the
  sentence that proves a No, the model kept the correct No in all 7 cases,
  but in 6/7 it quoted a sentence that doesn't support it.
- **Evidence-first anchors on one value.** On highest/lowest questions,
  7B numeric correct was 5/8 direct vs 2/8 evidence-first.
- **The model leans toward No.** On the 8 new Yes cases it scored 5/8
  direct and 6/8 evidence-first. It followed a "No, right?" cue in 2/9
  cases and a "Yes, right?" cue in 0/7.
- **Model size matters for numeric questions.** With the same prompt,
  3B got 0/8 direct and 7B got 5/8.
- **Dataset issue.** Two LVEF reference answers break the question's own
  capping rule.

Outputs in `results/error_analysis/`: `error_patterns.csv` (full table),
`b5_effect.png`, `runs_correct.png`, `changed_answers.png`.

## Contributors

Elizabeth Mutina, Aashna Mathur, Siddhi Nirmale, Rajvi Desai, Atharva
