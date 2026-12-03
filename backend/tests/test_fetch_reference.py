"""Feature 014 step 2: the fetch script's validator (no network)."""

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("fetch_reference", Path(__file__).resolve().parents[1] / "scripts" / "fetch_reference.py")
fetch_reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fetch_reference)

GOOD = b"Company Name,Industry,Symbol,Series,ISIN Code\nA Ltd,Fin,A,EQ,INE000A01010\n"


def test_valid_download_is_accepted():
    fetch_reference.validate(GOOD, "nifty50")


@pytest.mark.parametrize("raw", [b"", b"Company Name,Industry,Symbol,Series,ISIN Code\n", b"x,y\n1,2\n", b"<html>blocked</html>"])
def test_bad_download_is_rejected(raw):
    with pytest.raises(ValueError):
        fetch_reference.validate(raw, "nifty50")


def test_output_name_matches_the_loader_pattern():
    from app.services.reference_files import _DATE_SUFFIX
    assert _DATE_SUFFIX.search("ind_nifty50list_2026-12-03.csv")
