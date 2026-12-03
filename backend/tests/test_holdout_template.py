"""Feature 020 step 6: the held-out set template is valid under the same loader the owner's real set must pass."""

from pathlib import Path

import pytest

from tests.analyst_eval.holdout import HoldoutError, load_holdout

TEMPLATE = Path(__file__).resolve().parents[1] / "evals" / "holdout.template.jsonl"


def test_the_template_loads_under_the_real_schema_and_never_collides_with_the_tuning_set():
    cases = load_holdout(TEMPLATE)
    assert len(cases) >= 2 and all(c.id.startswith("template-") for c in cases)


def test_the_template_shows_both_an_in_scope_and_an_out_of_scope_row():
    cases = load_holdout(TEMPLATE)
    assert any(c.out_of_scope for c in cases) and any(not c.out_of_scope for c in cases)


def test_a_missing_set_fails_loudly(tmp_path):
    with pytest.raises(HoldoutError):
        load_holdout(tmp_path / "nope.jsonl")
