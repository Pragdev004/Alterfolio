"""Feature 016 FR-8: no user-facing copy may tell people to upload their oldest tradebook first."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STALE = ("oldest tradebook first", "uploaded oldest first", "upload the oldest tradebook")
ALLOWED_SORT_CAPTION = "frontend/src/features/trips/TripListScreen.tsx"  # "oldest first" there is a sort order, not an upload rule


def test_no_oldest_first_upload_copy_remains():
    files = [ROOT / "PRODUCT.md", ROOT / "README.md", ROOT / "docs" / "specs" / "013-frontend.md", ROOT / "docs" / "design" / "013-frontend-design.md"]
    files += [p for p in (ROOT / "frontend" / "src").rglob("*") if p.suffix in {".ts", ".tsx", ".json"} and "schema.d.ts" not in p.name]
    files += [ROOT / "frontend" / "e2e" / "smoke.spec.ts"]
    offenders = []
    for path in files:
        text = path.read_text(encoding="utf-8").lower()
        if any(phrase in text for phrase in STALE):
            offenders.append(path.relative_to(ROOT).as_posix())
    assert offenders == [], f"stale upload-order copy: {offenders}"
