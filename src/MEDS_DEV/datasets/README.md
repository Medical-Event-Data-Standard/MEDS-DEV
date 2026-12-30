# Datasets

This folder contains details for datasets currently included in the MEDS-DEV effort.

To contribute a new dataset:

1. Fork this repository
2. Add your dataset predicates file in its respective folder (see `MIMIC-IV/predicates.yaml` for an example of predicate structure)
3. Test locally to ensure your dataset works correctly. Ideally specify the used packages and versions in the dataset information.
4. Specify the dataset information (including supported and custom tasks) in the template README.md file in the dataset's folder.
5. Create a pull request with your changes

## Patient groups

`$DATASET_NAME/subgroups.yaml` says which codes of a dataset record a patient's sex, race and ethnicity, so that
model results can be reported per group. It uses the matching syntax of `predicates.yaml` (a code, `regex` or
`any`), but ACES does not read it, so it cannot change a task:

```yaml
sex:
  female: {code: GENDER//F}
  male: {code: GENDER//M}
```

Do not put these groups in `predicates.yaml`: under `patient_demographics`, ACES would limit every task to the
patients in that group.

- **Names:** use only the attributes and groups of [`subgroup_names.yaml`](subgroup_names.yaml), so that a group
    means the same in every dataset. A code may belong to one group per attribute.
- **Race and ethnicity:** these are recorded differently in every dataset. To compare datasets, count a patient
    as Hispanic if that is recorded, and otherwise by race.
- **`unknown`:** collects values such as "declined" or "unable to obtain". It means that there is no known value.
    It is not a group of its own.
- **Several values for one patient:** use the last known value at the prediction time. `unknown` does not replace
    an earlier known value, and a value recorded later must not be filled in. Codes without a time always count.
- **Not recorded:** leave the attribute out, and say why in a comment if the dataset seems to have it.
- **Rare values:** leave out values with very few patients, unless the dataset's public documentation lists them.
- **Age:** not in these files. It follows from `MEDS_BIRTH` and the prediction time.

No command uses these files yet.

## Notes

If you have a version of a task configuration file that is more specialized to a dataset than can be achieved
with overwriting the predicates alone, then:

1. Make a GitHub issue explaining why the existing file is not used
2. Add a file here `../tasks/$DATASET_NAME/$TASK_NAME.yaml` with that configuration.
