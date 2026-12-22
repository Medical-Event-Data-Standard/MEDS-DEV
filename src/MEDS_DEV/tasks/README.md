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

## Leakage lint

`meds-dev-lint-tasks` checks task files for label leakage statically, without data: it places every window
and predicate read of a task on one time axis relative to the prediction time (`index_timestamp`), once per
supported dataset (with that dataset's `predicates.yaml`), and reports:

| Rule | Severity | Finding                                                                                                                                                                                     |
| ---- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| L0   | error    | The task cannot be loaded by the installed ACES, so it was not checked.                                                                                                                     |
| L1   | error    | The label can be settled positive by data strictly before the prediction time.                                                                                                              |
| L2   | error    | The label can be settled positive by an event at the prediction timestamp.                                                                                                                  |
| L3   | warning  | The label also reads data from before the prediction time (e.g. a look-back `within` with `max: 0`).                                                                                        |
| L4   | warning  | The cohort is chosen using data after the prediction time: a `has` constraint reading after it, a trigger that lies or reads after it, a window that needs a later event, or `_RECORD_END`. |
| L5   | error    | The trigger event itself satisfies the label inside the label window (shared codes alone are `info`).                                                                                       |
| L6   | error    | The prediction time is missing, or is placed by a later event or the end of the record.                                                                                                     |

A task declares findings it makes on purpose (e.g. a cohort that excludes deaths in a gap after the prediction
time) in its metadata; the lint then reports them as `info`:

```yaml
metadata:
  leakage_exceptions:
    - rule: L4
      reason: Deaths in the first day after the CTPA are excluded (INSPECT).
```

Tasks that use the ACES `within`/`during` predicates need the ACES extension to be checked; with es-aces 0.8.2
they are reported as `L0`. `tests/test_task_leakage.py` fails on any undeclared error-level finding.
