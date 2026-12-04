# Abnormal Lab

This folder contains tasks for predicting abnormal lab results. Such tasks can be useful for:

1. Identifying patients who are at risk of developing a disease by using lab results as digital biomarkers.
2. Eliminating the need to perform costly or invasive tests by using predicted lab results based on less
    expensive or risky tests as a proxy.

## Next result (`*/next_result_*`)

These tasks come from EHRSHOT's "anticipating lab results" tasks (Wornow et al., 2023). Every result of a lab with a
numeric value, anywhere in the record, is a prediction time, and the prediction is made one minute before the result
is recorded. EHRSHOT grades each result as normal, mild, moderate or severe. MEDS-DEV tasks are binary, so each
lab has one task per severity threshold:

- `next_result_mild_or_worse`: the result is at least mildly abnormal;
- `next_result_moderate_or_worse`: the result is at least moderately abnormal;
- `next_result_severe`: the result is severely abnormal.

| Lab                            | Trigger      | Mild           | Moderate | Severe |
| ------------------------------ | ------------ | -------------- | -------- | ------ |
| `cbc/thrombocytopenia`         | `platelets`  | < 150 x 10^9/L | < 100    | < 50   |
| `cbc/anemia`                   | `hemoglobin` | < 120 g/L      | < 110    | < 70   |
| `blood_chemistry/hyperkalemia` | `potassium`  | > 5.5 mmol/L   | > 6      | > 7    |
| `blood_chemistry/hypoglycemia` | `glucose`    | ≤ 3.9 mmol/L   | < 3.5    | < 3    |
| `blood_chemistry/hyponatremia` | `sodium`     | ≤ 135 mmol/L   | < 130    | < 125  |

The trigger predicate should match only results that have a numeric value. Each dataset sets the thresholds in its
`lab_<condition>_<severity>` predicates (e.g. `lab_anemia_moderate_or_worse`), in its own units.
