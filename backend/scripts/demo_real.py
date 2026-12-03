"""Real-data demo (Feature 012): YOUR tradebook + market data fetched ONLINE (Yahoo adapter, cached) -> the 4 analyst questions.

Run from backend/:  python scripts/demo_real.py TRADEBOOK.csv [MORE.csv ...] [--as-of YYYY-MM-DD]
Network is used only here (tests stay offline). Bars are cached under backend/.cache/ (git-ignored); a re-run for the same
as-of day makes no network call. Writes docs/reports/demo-real-YYYY-MM-DD.md (aggregates only; the tradebook is never copied).
Config: backend/config/analysis_universe.toml (static universe flag) and corporate_actions_reviewed.toml (you fill in).
"""

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.analyst.llm import TemplateLLM  # noqa: E402
from app.analyst.service import ask  # noqa: E402
from app.api.analyst_wiring import apply_caveats, quant_tools_with_caveats  # noqa: E402
from app.api.display import render_fact  # noqa: E402
from app.domain.timezones import IST_OFFSET  # noqa: E402
from app.domain.instrument import Instrument  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.quant.regime_split.types import RegimeParameters  # noqa: E402
from app.repositories.trade_repository import TradeRepository  # noqa: E402
from app.repositories.user_repository import UserRepository  # noqa: E402
from app.services.analysis_toml import load_aliases, load_reviewed, load_universe, resolve_corporate_actions  # noqa: E402
from app.services.sector_map import build_alternatives, load_sector_map  # noqa: E402
from app.services.tradebook_merge import merge_tradebooks  # noqa: E402
from app.services.portfolio_analysis import HISTORY_DAYS, AnalysisConfig, PortfolioAnalysisService  # noqa: E402
from app.services.tradebook_import import TradebookImportService  # noqa: E402
from bar_cache import AliasingBars, CachingBars  # noqa: E402

USER = UUID(int=0xD1)
REPORTS = BACKEND.parent / "docs" / "reports"
REFERENCE = BACKEND / "data" / "reference"
QUESTIONS = ["Was my last buy skill or luck?", "What did my behaviour cost me?", "How did I do in each regime?",
             "What did the latest annual report say?"]


def _engine():
    engine = create_engine("sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _on(conn, _):
        conn.isolation_level = None
        conn.execute("PRAGMA foreign_keys=ON")

    @event.listens_for(engine, "begin")
    def _begin(conn):
        conn.exec_driver_sql("BEGIN")

    Base.metadata.create_all(engine)
    return engine


def coverage_summary(facts: list[dict], prov: dict) -> dict:
    """Coverage exactly as the AnalysisFacts state it (luck coverage facts + provenance); nothing recomputed."""
    by = {f["name"]: f["value"] for f in facts}
    reviewed = {tuple(x.rsplit(".", 1)) for x in prov.get("corporate_action_reviewed") or []}
    unreviewed = sorted(f"{s}.{e}" for s, e, _ in prov["universe"] if (s, e) not in reviewed)
    return {"trips_analysed": by.get("luck.coverage.trips_analysed", "Unavailable"),
            "trips_total": by.get("luck.coverage.trips_total", "Unavailable"),
            "excluded_listings": by.get("luck.coverage.excluded_listing_count", "Unavailable"),
            "unreviewed_universe": unreviewed}


def summary_line(cov: dict) -> str:
    return (f"trips analysed {cov['trips_analysed']} of {cov['trips_total']}; excluded listings {cov['excluded_listings']}; "
            f"unreviewed universe listings {len(cov['unreviewed_universe'])}")


def run(tradebooks: list[tuple[str, bytes]], provider, as_of: date, now: datetime, out_path: Path, *,
        config_dir: Path | None = None, reference_dir: Path | None = None, luck_portfolios: int = 500, replicates: int = 10_000) -> dict:
    """Import, analyse, answer the questions, write the report. `provider` is any HistoricalBarProvider (cached or fake)."""
    cfg_dir = config_dir or BACKEND / "config"
    universe = load_universe(cfg_dir / "analysis_universe.toml")
    windows = load_reviewed(cfg_dir / "corporate_actions_reviewed.toml")
    aliases = load_aliases(cfg_dir / "symbol_aliases.toml") if (cfg_dir / "symbol_aliases.toml").exists() else {}
    if aliases:
        provider = AliasingBars(provider, aliases)  # market-data lookup only; ledger and reports keep the original symbol
    ids = iter(range(1, 1_000_000))
    with Session(_engine()) as session:
        UserRepository(session).ensure(USER)
        session.commit()
        imp = TradebookImportService.for_session(session, clock=lambda: now, id_factory=lambda: UUID(int=next(ids) + 0x7000))
        # ONE import over the merged files: separate imports are order-dependent (a sell imported before its buy is rejected).
        merged = merge_tradebooks([content for _, content in tradebooks])
        result = imp.import_tradebook(user_id=USER, file_name="merged-tradebooks", content=merged)
        imported, duplicates, rejected = result.imported, result.duplicates, result.rejected_total
        merged_lines = merged.decode("utf-8").splitlines()
        rejected_rows = [(r.line, merged_lines[r.line - 1].split(",")[0] if 0 < r.line <= len(merged_lines) else "?", r.code, r.message)
                         for r in result.rejected]
        trades = TradeRepository(session).list_effective(user_id=USER)
        traded = {Instrument(t.symbol, t.exchange) for t in trades}
        sector_map = load_sector_map(reference_dir or REFERENCE)  # None: no sector files, the static universe is used
        sector_candidates = set()
        if sector_map is not None:
            from app.services.sector_map import candidate_for
            sector_candidates = {candidate_for(e).instrument for e in sector_map.entries.values()}
        listings = traded | {c.instrument for c in universe.candidates} | sector_candidates
        first = min((t.trade_timestamp.date() for t in trades), default=as_of)
        start = first - timedelta(days=HISTORY_DAYS)
        isin_of = {Instrument(t.symbol, t.exchange): t.isin for t in trades if t.isin}
        isin_of.update({c.instrument: c.isin for c in universe.candidates})
        reviewed, known = resolve_corporate_actions(windows, listings, start, as_of, isin_of)
        alternatives = build_alternatives(sector_map, universe.candidates, reviewed, {t.isin for t in trades if t.isin})
        from app.services.sector_map import nifty50_membership
        nifty50, nifty50_note = nifty50_membership(sector_map, start)
        config = AnalysisConfig(
            nifty50=nifty50, nifty50_note=nifty50_note, alternatives=alternatives, reference_provenance=tuple(p.to_dict() for p in (sector_map.provenance if sector_map else ())),
            universe=universe.candidates, universe_static=universe.static, universe_note=universe.note,
            corporate_action_listings=known, corporate_action_reviewed=reviewed, luck_portfolio_count=luck_portfolios,
            luck_bootstrap_replicates=replicates, regime_parameters=RegimeParameters())
        service = PortfolioAnalysisService(repo=TradeRepository(session), provider=provider, clock=lambda: now, config=config)
        sections = []
        for q in QUESTIONS:
            tools, caveats = quant_tools_with_caveats(service.analyse)
            answer = apply_caveats(ask(USER, q, as_of, llm=TemplateLLM(render_fact), tools=tools, retriever=None, render=render_fact), caveats())
            sections.append((q, answer))
        facts_all = service.analyse(USER, as_of)
        prov = facts_all.provenance
    cov = coverage_summary([f.to_dict() for f in facts_all.facts], prov)
    unreviewed = cov["unreviewed_universe"]
    lines = [f"# Real-data demo ({now.date().isoformat()})", "",
             f"As-of D = {as_of}; provider Yahoo via cache; TemplateLLM (no model). Tradebooks merged and imported once: {len(tradebooks)}. "
             f"Rows imported {imported}, skipped as duplicates {duplicates}, rejected {rejected}. "
             f"Trades used: {prov['user_trade_count']}.", "",
             f"Universe: {len(universe.candidates)} listings. **{universe.note}.** Corporate-action register: "
             f"{len(windows)} reviewed window(s); reviewed {len(reviewed)} of {len(listings)} listings; known-action listings {len(known)}.",
             "Rejected rows (row of the merged file, symbol, reason): "
             + ("; ".join(f"{n} {sym} {code} ({msg})" for n, sym, code, msg in rejected_rows) or "none") + ".",
             f"Market-data symbol aliases (lookup only): {', '.join(f'{k}->{v}' for k, v in aliases.items()) or 'none'}.",
             f"Not reviewed (universe listings; their luck/regime results are Unavailable): {', '.join(unreviewed) or 'none'}.",
             f"Coverage: {summary_line(cov)}. Seeds: {prov['seeds']}. Nifty 50 membership is not configured, so the NIFTY baseline is Unavailable.",
             "Alternatives per trip: " + ("; ".join(f"{sym} {label}" for _, sym, label in prov["luck_alternatives"]["per_trip"]) or "none")
             + f". Reference files: {', '.join(r['file_name'] + ' sha256 ' + r['sha256'][:12] for r in prov['reference_data']) or 'none'}.", ""]
    for n, (q, a) in enumerate(sections, 1):
        lines += [f"## Q{n}. {q}", "", f"verified: **{a.verified}** (attempts {a.attempts})", "", "```", a.text, "```", "",
                  f"Citations: {', '.join(f'{c.kind}:{c.ref}' for c in a.citations) or 'none'}", ""]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"answers": [(q, a) for q, a in sections], "unavailable": [list(u) for u in facts_all.unavailable],
            "facts": [f.to_dict() for f in facts_all.facts], "provenance": prov, "imported": imported, "duplicates": duplicates, "rejected": rejected, "verified": sum(1 for _, a in sections if a.verified), "total": len(sections), "unreviewed": unreviewed, "coverage": cov}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tradebooks", type=Path, nargs="+")
    ap.add_argument("--as-of", type=date.fromisoformat, default=None)
    args = ap.parse_args(argv)
    from app.providers.market.yahoo import YahooProvider  # network adapter: this script only
    now = datetime.now(timezone.utc)
    as_of = args.as_of or ((now + IST_OFFSET).date() - timedelta(days=1))
    cache = CachingBars(YahooProvider(timeout_seconds=10, total_budget_seconds=60), BACKEND / ".cache")
    out = REPORTS / f"demo-real-{date.today().isoformat()}.md"
    summary = run([(p.name, p.read_bytes()) for p in args.tradebooks], cache, as_of, now, out)
    print(f"wrote {out}; {summary['verified']}/{summary['total']} verified; rows {summary['imported']} imported, {summary['duplicates']} duplicate, {summary['rejected']} rejected; cache hits {cache.hits}, misses {cache.misses}; "
          f"{summary_line(summary['coverage'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
