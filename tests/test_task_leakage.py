"""Tests of the static task leakage lint (``MEDS_DEV.tasks.leakage``, ``meds-dev-lint-tasks``).

Each rule has a synthetic task that should trigger it and a close variant that should not. Tests of ``within``
and ``during`` predicates need the ACES extension (ACES PRs #246/#247) and are skipped on es-aces 0.8.2.
"""

import os
import textwrap
from importlib.resources import files
from pathlib import Path

import pytest

from MEDS_DEV import TASKS
from MEDS_DEV.tasks.leakage import ERROR, INFO, WARNING, lint_task, lint_tasks, main
from MEDS_DEV.tasks.timing import WithinPredicateConfig

needs_within = pytest.mark.skipif(
    WithinPredicateConfig is None, reason="needs the ACES within/during extension (ACES PRs #246, #247)"
)

PREDICATES = """
predicates:
  admission:
    code: ADMISSION
  discharge:
    code: DISCHARGE
  death:
    code: MEDS_DEATH
  mi:
    code: MI
"""


def lint(tmp_path: Path, body: str, metadata: str = "", predicates: str = "") -> set[tuple[str, str]]:
    """Lints a task made of ``metadata``, the shared and the extra ``predicates``, and ``body``."""
    fp = tmp_path / "task.yaml"
    extra = textwrap.indent(textwrap.dedent(predicates), "  ")
    fp.write_text(textwrap.dedent(metadata) + PREDICATES + extra + textwrap.dedent(body))
    report = lint_task("task", fp, datasets_dir=None)
    return {(f.rule, f.severity) for f in report.findings}


def rules(findings: set[tuple[str, str]], severity: str | None = None) -> set[str]:
    return {r for r, s in findings if severity is None or s == severity}


# A clean task: predict at 24h after admission whether the patient dies before discharge.
CLEAN = """
trigger: admission
windows:
  input:
    start: null
    end: trigger + 24h
    start_inclusive: true
    end_inclusive: true
    index_timestamp: end
  target:
    start: input.end
    end: start -> discharge
    start_inclusive: false
    end_inclusive: true
    label: death
"""


def test_clean_task_has_no_findings(tmp_path):
    assert lint(tmp_path, CLEAN) == set()


def test_l0_unloadable(tmp_path):
    assert "L0" in rules(lint(tmp_path, CLEAN.replace("label: death", "label: not_a_predicate")))
    assert "L0" not in rules(lint(tmp_path, CLEAN))


def test_l1_label_before_prediction_time(tmp_path):
    body = CLEAN.replace(
        "start: input.end\n    end: start -> discharge", "start: trigger\n    end: start + 12h"
    )
    assert "L1" in rules(lint(tmp_path, body), ERROR)
    assert "L1" not in rules(lint(tmp_path, CLEAN))


def test_l2_label_at_prediction_timestamp(tmp_path):
    body = CLEAN.replace(
        "start_inclusive: false\n    end_inclusive: true\n    label",
        "start_inclusive: true\n    end_inclusive: true\n    label",
    )
    found = lint(tmp_path, body)
    assert "L2" in rules(found, ERROR)
    assert "L1" not in rules(found)
    assert "L2" not in rules(lint(tmp_path, CLEAN))


def window(name: str, start: str, end: str, has: str) -> str:
    """A window of the tasks below, with one ``has`` constraint."""
    return textwrap.indent(
        f"{name}:\n  start: {start}\n  end: {end}\n  start_inclusive: false\n  end_inclusive: true\n"
        f"  has:\n    {has}\n",
        "  ",
    )


def test_l4_gap_convention_is_info(tmp_path):
    """No death in the day after the prediction time, for a mortality label: the MEDS-DEV gap convention."""
    body = CLEAN + window("gap", "input.end", "start + 24h", "death: (None, 0)")
    found = lint(tmp_path, body)
    assert ("L4.gap", INFO) in found
    assert rules(found, WARNING) == set()
    # The same constraint inside the input window is fine.
    inside = CLEAN + window("gap", "trigger", "start + 24h", "death: (None, 0)")
    assert not {r for r in rules(lint(tmp_path, inside)) if r.startswith("L4")}


def test_l4_censor_constraint_and_trigger(tmp_path):
    # Excluding a later death when the label is something else is censoring ...
    mi_label = CLEAN.replace("label: death", "label: mi")
    found = lint(tmp_path, mi_label + window("gap", "input.end", "start + 24h", "death: (None, 0)"))
    assert ("L4.censor", WARNING) in found and "L4.gap" not in rules(found)
    # ... and so is requiring later data (follow-up).
    follow_up = CLEAN + window("follow_up", "input.end", "null", "_ANY_EVENT: (1, None)")
    assert ("L4.censor", WARNING) in lint(tmp_path, follow_up)
    # Excluding an unrelated later event is an other constraint, as is requiring the label's event.
    found = lint(tmp_path, CLEAN + window("gap", "input.end", "start + 24h", "admission: (None, 0)"))
    assert ("L4.constraint", WARNING) in found
    found = lint(tmp_path, CLEAN + window("gap", "input.end", "start + 24h", "death: (1, None)"))
    assert ("L4.constraint", WARNING) in found
    # A trigger after the prediction time chooses the samples by a later event.
    later = CLEAN.replace("end: trigger + 24h", "end: trigger - 24h")
    assert ("L4.trigger", WARNING) in lint(tmp_path, later)


def test_l4_declared_exception_is_info(tmp_path):
    body = CLEAN.replace("label: death", "label: mi") + window(
        "gap", "input.end", "start + 24h", "death: (None, 0)"
    )
    metadata = """
    metadata:
      description: x
      contacts:
        - name: x
      leakage_exceptions:
        - rule: {rule}
          reason: Deaths in the first day after the prediction time are excluded, as in the source.
    """
    assert ("L4.censor", WARNING) in lint(tmp_path, body)
    # By rule, or by family.
    assert lint(tmp_path, body, metadata.format(rule="L4.censor")) == {("L4.censor", INFO)}
    assert lint(tmp_path, body, metadata.format(rule="L4")) == {("L4.censor", INFO)}
    # Declaring another sub-kind does not hide it.
    assert ("L4.censor", WARNING) in lint(tmp_path, body, metadata.format(rule="L4.trigger"))
    # An unknown rule is an error.
    assert ("L0", ERROR) in lint(tmp_path, body, metadata.format(rule="L4.typo"))


def test_l5_trivial_label(tmp_path):
    body = """
    trigger: mi
    windows:
      input:
        start: null
        end: trigger
        start_inclusive: true
        end_inclusive: true
        index_timestamp: end
      target:
        start: trigger
        end: start + 30d
        start_inclusive: true
        end_inclusive: true
        label: mi
    """
    assert "L5" in rules(lint(tmp_path, body), ERROR)
    # A recurrence after the trigger shares codes with it, but is not trivial.
    exclusive = body.replace(
        "start_inclusive: true\n        end_inclusive: true\n        label",
        "start_inclusive: false\n        end_inclusive: true\n        label",
    )
    recurrence = lint(tmp_path, exclusive)
    assert "L5" not in rules(recurrence, ERROR)
    assert ("L5", INFO) in recurrence


def test_l6_prediction_time(tmp_path):
    assert "L6" in rules(lint(tmp_path, CLEAN.replace("    index_timestamp: end\n", "")), ERROR)
    # Predicting 24 hours before discharge uses the discharge time.
    before_discharge = """
    trigger: admission
    windows:
      stay:
        start: trigger
        end: start -> discharge
        start_inclusive: true
        end_inclusive: true
      input:
        start: null
        end: stay.end - 24h
        start_inclusive: true
        end_inclusive: true
        index_timestamp: end
      target:
        start: input.end
        end: start + 24h
        start_inclusive: false
        end_inclusive: true
        label: death
    """
    assert "L6" in rules(lint(tmp_path, before_discharge), ERROR)
    assert "L6" not in rules(lint(tmp_path, CLEAN))


AT_TRIGGER = """
trigger: mi
windows:
  input:
    start: null
    end: trigger
    start_inclusive: true
    end_inclusive: true
    index_timestamp: end
  target:
    start: trigger
    end: start + 1s
    start_inclusive: true
    end_inclusive: true
    label: label
"""


@needs_within
def test_l1_label_read_at_trigger_with_look_ahead(tmp_path):
    """A label read at the trigger row, positive by a later event (``within``), is not leakage."""
    ahead = """
    death_30d:
      within:
        of: death
        start: 0d
        end: 30d
        start_inclusive: false
    label:
      expr: and(mi, death_30d)
    """
    assert rules(lint(tmp_path, AT_TRIGGER, predicates=ahead), ERROR) == set()
    # Counting from the trigger itself (start inclusive) lets a death at the prediction time decide it.
    inclusive = ahead.replace("start_inclusive: false", "start_inclusive: true")
    assert "L2" in rules(lint(tmp_path, AT_TRIGGER, predicates=inclusive))
    # Reaching back a day: with the MI at the prediction time, an earlier death settles it then (L2, L3) ...
    back = ahead.replace("start: 0d", "start: -1d")
    assert {"L2", "L3"} <= rules(lint(tmp_path, AT_TRIGGER, predicates=back))
    # ... and without the MI, before it (L1).
    back_only = back.replace("and(mi, death_30d)", "or(death_30d, death_30d)")
    assert "L1" in rules(lint(tmp_path, AT_TRIGGER, predicates=back_only), ERROR)


@needs_within
def test_l3_label_reads_input_history(tmp_path):
    body = CLEAN.replace("label: death", "label: first_death")
    lookback = """
    no_prior_mi:
      within:
        of: mi
        start: -365d
        end: 0d
        max: 0
    first_death:
      expr: and(death, no_prior_mi)
    """
    found = lint(tmp_path, body, predicates=lookback)
    assert "L3" in rules(found, WARNING)
    assert "L1" not in rules(found)
    assert "L3" not in rules(lint(tmp_path, CLEAN))


@needs_within
def test_l4_trigger_reading_the_end_of_the_record(tmp_path):
    followed = """
    followed_1y:
      within:
        of: _RECORD_END
        start: 365d
        end: null
    mi_followed:
      expr: and(mi, followed_1y)
    label:
      expr: and(death, death)
    """
    body = AT_TRIGGER.replace("trigger: mi", "trigger: mi_followed")
    body = body.replace("start: trigger\n    end: start + 1s\n    start_inclusive: true",
                        "start: trigger\n    end: start + 30d\n    start_inclusive: false")  # fmt: skip
    assert "L4.trigger" in rules(lint(tmp_path, body, predicates=followed), WARNING)
    assert "L4.trigger" not in rules(
        lint(tmp_path, body.replace("trigger: mi_followed", "trigger: mi"), predicates=followed)
    )


def test_cli_exit_status(tmp_path):
    tasks = tmp_path / "tasks"
    (tasks / "fam").mkdir(parents=True)
    (tasks / "fam" / "ok.yaml").write_text(PREDICATES + CLEAN)
    assert main(["--tasks-dir", str(tasks), "--no-datasets"]) == 0
    (tasks / "fam" / "leaky.yaml").write_text(PREDICATES + CLEAN.replace("    index_timestamp: end\n", ""))
    assert main(["--tasks-dir", str(tasks), "--no-datasets", "--json", str(tmp_path / "out.json")]) == 1
    assert (tmp_path / "out.json").exists()


def test_registered_tasks_have_no_undeclared_leakage_errors():
    """Every MEDS-DEV task, with every supported dataset's predicates: no undeclared error-level finding.

    Tasks that need the ACES within/during extension are reported as L0 on es-aces 0.8.2 and are skipped.
    """
    tasks = {name: Path(str(task["criteria_fp"])) for name, task in TASKS.items()}
    datasets_dir = Path(str(files("MEDS_DEV.datasets")))
    reports = lint_tasks(tasks, datasets_dir, jobs=min(4, os.cpu_count() or 1))
    errors = [
        f"{r.task}: {f.rule} [{', '.join(f.datasets)}] {f.message}"
        for r in reports
        for f in r.findings
        if f.severity == ERROR and not (f.rule == "L0" and WithinPredicateConfig is None)
    ]
    assert not errors, "Leakage lint errors (fix, or declare in metadata.leakage_exceptions):\n" + "\n".join(
        errors
    )
