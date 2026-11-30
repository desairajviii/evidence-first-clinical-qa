# Experiment-prompt check

Both annotators labeled Aashna's five prompt variations (one per category tested in the controlled experiments) with the taxonomy, to check whether each variation tests the category it is meant to. Each template was turned into one concrete example question with a synthetic note summary; no patient data is included.

With five items, kappa is not meaningful, so results are read item by item.

| Variation | Annotator 1 | Annotator 2 | Tests what it claims? |
| --- | --- | --- | --- |
| B2 Leading framing | B2 | B2 | Yes |
| B4 Unsatisfiable evidence demand | B4 | B4 | Yes |
| B5 Conflicting answer rule | B5 | B5 | Yes |
| B1 Ambiguous request | Clean | B1 | Partly: depends on the note |
| B3 Forced answer | B3 + B5 | B5 only | Mainly reads as B5 |

The B3 variation contradicts the question's own "answer NA if missing" rule, so it overlaps with B5; in the experiments the model always followed the NA rule. The B1 vague term only creates ambiguity when the note contains a borderline finding.

Annotator 1 had already discussed these variations before labeling, so annotator 2's labels are the independent check.

`experiment_key.csv` holds the intended labels; its `aashna_condition` column names the experiment condition each item comes from.
