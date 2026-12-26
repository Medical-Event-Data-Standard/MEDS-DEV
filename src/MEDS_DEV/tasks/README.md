# Task Criteria Files

This folder contains the dataset-agnostic criteria files for a collection of pre-defined tasks. These tasks
are nested, and the overall "task name" should reflect that nesting -- e.g., the file
`mortality/in_hospital/first_24h.yaml` is the configuration for the `mortality/in_hospital/first_24h` task.

Each directory in this structure should contain a `README.md` file that describes that sub-collection of
tasks.

All task criteria files are [ACES](https://github.com/justin13601/ACES) task-configuration `yaml` files. The
current version of ACES supported by these files can be seen in the `pyproject.toml` file in the root of this
repository. Currently, all tasks should be interpreted as _binary classification_ tasks. When run through the
ACES-CLI tool in `meds` format, the output files will be in the `meds` `label` schema, with the label for the
task appearing in the `boolean_label` column. For the current version of `meds` supported, see the
`pyproject.toml` file in the root of this repository.

Task criteria files should each contain a free-text `description` key describing the task.

## Task templates

A family of tasks that differ only in a few values, such as the codes of a disease, can be written as one template
instead of one file per task. The folder then holds two files (see
[`new_diagnosis/after_discharge/delphi_1y`](new_diagnosis/after_discharge/delphi_1y)):

- `template.yml`: a task file with placeholders. Quote a key or value that starts with one:

    ```yaml
    metadata:
      supported_datasets: '{{ supported_datasets }}'
      predicate_codes:
        icd10_{{ key }}: {icd10cm: '{{ icd10cm }}', icd9cm: '{{ icd9cm }}'}
    predicates:
      icd10_{{ key }}: ???
    ```

- `table.yml`: one row per task, and optionally `defaults` for columns that a row leaves out:

    ```yaml
    rows:
      - {key: b27, name: Infectious mononucleosis, icd10cm: [B27], icd9cm: ['075'],
          supported_datasets: [MIMIC-IV, INSPECT-OMOP]}
      - {key: a20, name: Plague, icd10cm: [A20], icd9cm: ['020'], status: NO_DATA}
    ```

Each row stands for the task `<folder>/<key>`. It is registered, extracted and submitted like a task with its own
file, whose content is the template with the row's values. A placeholder without a column, a column that the template
does not use, a repeated key or a key that is also a task file is an error. A row with a `status` is kept in the table but
is not a task; `meds-dev-task` still runs it by name, for example on local data. `TOO_FEW`, `ONE_DATASET` and
`NO_DATA` say why no dataset is listed. `VAGUE` marks a category that has enough data but is not one condition: the
row keeps its `supported_datasets`, and the line `activate: [VAGUE]` in the table turns all such rows into tasks. `meds-dev-expand-task-templates --output_dir DIR`
writes the tasks as ordinary files.

A part that only some tasks have, such as a restriction to one sex, goes under a key that is only a placeholder. Rows
where that column is `null` leave the part out:

```yaml
patient_demographics:
  '{{ sex }}':
    code: {regex: '^(GENDER|SEX)//({{ sex_codes }})$'}
```

ACES keeps only the patients who have every predicate under `patient_demographics`; no window has to name it.

The integration tests run one task per template and dataset, and the website and the task count show a template once.

### Codes instead of a predicate per dataset

A task may list the standard codes of a predicate in `metadata.predicate_codes`, by vocabulary. A dataset states once,
under `metadata.code_rules` in its `predicates.yaml`, how it writes the codes of each vocabulary:

```yaml
metadata:
  code_rules:
    icd10cm: {regex: '^DIAGNOSIS//ICD//10CM//({codes})', dots: false}
```

`meds-dev-task` then defines the predicate for that dataset. `{codes}` becomes the alternatives, `dots: false` drops
the dot of ICD codes, and the regex decides whether the codes below a code match too. A predicate that the
dataset's file (or your `dataset_predicates_path`) defines itself is used as it is.
