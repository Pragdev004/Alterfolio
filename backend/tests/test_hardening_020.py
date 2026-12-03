"""Feature 020 step 6: DP-charge transparency in the auditor notes, and the scheduled refresh never commits anything."""

from dataclasses import replace
from pathlib import Path

from app.api.copilot_tools import auditor_caveats
from tests.test_copilot_auditor import CFG

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "update-reference-data.yml"


def test_the_auditor_says_when_the_dp_charge_is_not_included():
    notes = " ".join(auditor_caveats(CFG))
    assert ("DP charges are not included" in notes) == (not CFG.dp_included)


def test_the_auditor_says_when_the_dp_charge_is_included():
    if CFG.dp_included:
        assert "A DP charge is included" in " ".join(auditor_caveats(CFG))
    else:
        assert "DP charges are not included" in " ".join(auditor_caveats(CFG))


def test_the_refresh_workflow_uploads_artifacts_and_never_commits_or_pushes():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "upload-artifact" in text and "contents: read" in text
    for forbidden in ("git commit", "git push", "contents: write", "git add"):
        assert forbidden not in text
