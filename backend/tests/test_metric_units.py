"""Feature 014 step 5: declared units for behaviour archetype metrics."""

import pytest

from app.domain.display import format_metric
from app.quant.bias_cost.errors import BiasInputError
from app.quant.bias_cost.profile import METRIC_UNITS
from app.quant.bias_cost.types import BehaviourProfile

METRICS = (("a_count", "3"), ("b_diff", "0.125"))


@pytest.mark.parametrize("value, unit, shown", [
    ("12", "count", "12"), ("10.000", "count", "10"),
    ("0.125", "percentage_points", "+12.50 pp"), ("-0.032", "percentage_points", "−3.20 pp"),
    ("0", "percentage_points", "0.00 pp"), ("-0.00001", "percentage_points", "0.00 pp"),
    ("unavailable", "percentage_points", "Unavailable"), ("unavailable", "count", "Unavailable"),
    ("hello", "unitless", "hello"),
])
def test_format_metric(value, unit, shown):
    assert format_metric(value, unit) == shown


def test_profile_accepts_declared_units_and_defaults_to_none():
    p = BehaviourProfile("X", "v1", METRICS, "fp", (("a_count", "count"), ("b_diff", "percentage_points")))
    assert dict(p.metric_units) == {"a_count": "count", "b_diff": "percentage_points"}
    assert BehaviourProfile("X", "v1", METRICS, "fp").metric_units == ()


@pytest.mark.parametrize("units", [(("nope", "count"),), (("a_count", "furlongs"),), (("a_count", "count"), ("a_count", "count")),
                                   (("a_count",),)])
def test_profile_rejects_bad_units(units):
    with pytest.raises(BiasInputError):
        BehaviourProfile("X", "v1", METRICS, "fp", units)


def test_the_rules_declare_a_unit_for_every_metric_they_emit():
    from app.quant.bias_cost.profile import classify_behaviour
    assert {n for n, _ in METRIC_UNITS} == {"chase_buys", "closed_round_trips", "eligible_buys", "pgr_minus_plr", "short_term_round_trips"}
