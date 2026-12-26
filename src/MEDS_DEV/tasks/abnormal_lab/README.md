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

## Perioperative vital signs (`vital/*/*_first_surgery`)

These tasks predict an abnormal vital sign around the first surgery of a hospital stay, from the data up to the entry
to the operating room (`hypotension/during_first_surgery`: until the exit from it) or up to the exit from it
(`hypotension/within_24h_after_first_surgery`, `hypoxemia/within_24h_after_first_surgery`: in the next 24 hours, for
patients still in hospital then). Hypotension is a mean arterial pressure below 65 mmHg, hypoxemia an SpO2 below 90%.
ACES labels count events, so a single reading below the threshold makes a positive; the tasks cannot require a minimum
duration. Each dataset's `map` and `spo2` predicates say which readings count (for example, cuff and arterial-line
pressures, and which artefacts are left out). A stay gives no sample if a surgery, with or without operating-room
times, precedes the one the task predicts from (the dataset's `surgery` predicate).

## After discharge (`after_discharge/*`)

These tasks predict, at a hospital discharge, the first abnormal result of a lab more than 1 day and at most 365 days
later. `after_discharge/phenotype_library` holds the lab cohorts of the OHDSI PhenotypeLibrary (ALT and AST above 40
U/L, INR above 1.5), which share their framing and dataset notes with `new_diagnosis/after_discharge/phenotype_library`.

## Within the stay (`until_discharge_after_24h/*`)

`until_discharge_after_24h/phenotype_library` holds the same PhenotypeLibrary lab cohorts as
`after_discharge/phenotype_library`, framed within the stay: the first abnormal result after hour 24 of a hospital
admission and by its end, predicted at hour 24. Unlike the `*/until_discharge_after_24h` tasks of the panels above,
they exclude an abnormal result anywhere earlier in the record (not only in the first 24 hours) and require a
measurement of the lab between 24 hours before the admission and hour 24. Its README lists the differences.
