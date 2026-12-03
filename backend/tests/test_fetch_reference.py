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


# ---- Feature 020 step 2: corporate-action candidates (no network) -------------------------------------------------------------

def test_only_wanted_isins_are_selected_and_a_record_without_an_isin_is_dropped():
    records = [{"isin": "INE002A01018", "subject": "Bonus 1:1"}, {"isin": "INE999Z01010"}, {"subject": "Bonus 1:1"}, {"isin": " ine002a01018 "}]
    assert len(fetch_reference.select_records(records, {"INE002A01018"})) == 2


def test_target_isins_come_from_the_universe_the_nifty_file_and_the_arguments(tmp_path):
    cfg, ref = tmp_path / "cfg", tmp_path / "ref"
    cfg.mkdir(), ref.mkdir()
    (cfg / "analysis_universe.toml").write_text('[[instrument]]\nsymbol = "A"\nisin = "INE000A01010"\n', encoding="utf-8")
    (ref / "ind_nifty50list_2026-12-03.csv").write_text(GOOD.decode(), encoding="utf-8")
    assert fetch_reference.target_isins(cfg, ref, ["ine111b01020"]) == {"INE000A01010", "INE111B01020"}


def test_the_candidates_file_is_never_read_by_the_fold_loader():
    from pathlib import Path
    assert fetch_reference.CANDIDATES_FILE.name == "corporate_actions_candidates.toml"
    assert fetch_reference.CANDIDATES_FILE != Path(fetch_reference.CONFIG) / "ledger_corporate_actions.toml"


def test_a_failing_fetch_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(fetch_reference, "CANDIDATES_FILE", tmp_path / "c.toml")
    monkeypatch.setattr(fetch_reference, "CONFIG", tmp_path)
    (tmp_path / "analysis_universe.toml").write_text('[[instrument]]\nsymbol = "A"\nisin = "INE000A01010"\n', encoding="utf-8")
    monkeypatch.setattr(fetch_reference, "fetch_corporate_actions", lambda a, b: (_ for _ in ()).throw(RuntimeError("blocked")))
    args = fetch_reference.argparse.Namespace(out=tmp_path / "ref", isin=None, from_date=None, to_date=None)
    assert fetch_reference.write_candidates(args, fetch_reference.date(2026, 12, 3)) == 1
    assert not (tmp_path / "c.toml").exists()


def test_a_successful_fetch_writes_candidates_with_provenance(monkeypatch, tmp_path):
    import tomllib
    monkeypatch.setattr(fetch_reference, "CANDIDATES_FILE", tmp_path / "c.toml")
    monkeypatch.setattr(fetch_reference, "CONFIG", tmp_path)
    (tmp_path / "analysis_universe.toml").write_text('[[instrument]]\nsymbol = "RELIANCE"\nisin = "INE002A01018"\n', encoding="utf-8")
    sample = [{"symbol": "RELIANCE", "isin": "INE002A01018", "subject": "Bonus 1:1", "exDate": "28-Oct-2024"},
              {"symbol": "OTHER", "isin": "INE999Z01010", "subject": "Bonus 1:1", "exDate": "28-Oct-2024"}]
    monkeypatch.setattr(fetch_reference, "fetch_corporate_actions", lambda a, b: sample)
    args = fetch_reference.argparse.Namespace(out=tmp_path / "ref", isin=None, from_date=None, to_date=None)
    assert fetch_reference.write_candidates(args, fetch_reference.date(2026, 12, 3)) == 0
    data = tomllib.loads((tmp_path / "c.toml").read_text(encoding="utf-8"))
    assert [c["isin"] for c in data["candidate"]] == ["INE002A01018"] and data["candidate"][0]["fetched_at"] and "action" not in data
