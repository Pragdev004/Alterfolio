"""Feature 019 step 2: the non-advisory guard (predictions, price targets, valuation calls)."""

import pytest

from app.analyst.advice_guard import MESSAGE, prediction_errors
from app.analyst.llm import FakeLLM
from app.analyst.service import ask
from app.analyst.types import Claim, Draft
from tests.analyst_support import D, USER, FakeTools, fact

Q = "What is my bias cost?"

BLOCKED = [
    "The price target is clear.", "Our target price for this share is high.", "This stock is undervalued.",
    "It looks overvalued today.", "A good buy at this level.", "This one is a strong buy.", "Worth buying on dips.",
    "The share will rise next month.", "It is going to go up soon.", "The price could fall sharply.",
    "Returns are expected to climb.", "Shares are likely to recover.", "A multibagger in the making.",
    "Future returns will be high.", "Here is my forecast for the stock.", "The projected move is large.",
    "My prediction is a rally.", "The outlook is strong.",
]
BENIGN = [
    "The share fell last month.", "Your bias cost was higher than average.", "This does not predict future returns.",
    "Nothing here is a forecast.", "No projection is made.", "The results describe past trades only.",
    "The share price rose after you bought.", "The cost increased because you traded more often.",
    "It cannot predict what happens next.", "Luck cannot be ruled out with so few trips.",
]


@pytest.mark.parametrize("text", BLOCKED)
def test_predictions_targets_and_valuation_calls_are_blocked(text):
    assert prediction_errors(text) == [MESSAGE]


@pytest.mark.parametrize("text", BENIGN)
def test_observations_and_disclaimers_are_not_blocked(text):
    assert prediction_errors(text) == []


def test_one_bad_sentence_blocks_a_longer_text():
    assert prediction_errors("The cost was low. The share will rise. Thanks.") == [MESSAGE]


def test_case_and_line_breaks_do_not_hide_it():
    assert prediction_errors("fine.\nTHE SHARE WILL RISE") == [MESSAGE]


def _good():
    return Draft("Bias cost is 1234.50 INR.", (Claim("1234.50", "bias_cost.cost_inr"),))


def test_a_predicting_draft_is_redrafted_and_the_clean_one_passes():
    bad = Draft("Bias cost is 1234.50 INR and the share will rise.", (Claim("1234.50", "bias_cost.cost_inr"),))
    llm = FakeLLM([bad, _good()])
    ans = ask(USER, Q, D, llm=llm, tools=FakeTools({"bias_cost": [fact()]}))
    assert ans.verified is True and ans.attempts == 2 and "will rise" not in ans.text
    assert MESSAGE in llm.seen_errors[1]  # the model is told why, in fixed words


def test_a_model_that_keeps_predicting_gets_only_the_raw_facts():
    bad = Draft("Bias cost is 1234.50 INR and the share will rise.", (Claim("1234.50", "bias_cost.cost_inr"),))
    ans = ask(USER, Q, D, llm=FakeLLM([bad, bad]), tools=FakeTools({"bias_cost": [fact()]}))
    assert ans.verified is False and "will rise" not in ans.text and "1234.50" in ans.text
