"""The PDFs (scripts/make_sheets.py, docs/score-sheets-spec.md 5.1): one per game day plus the blank and geometry.json;
page count, paper size, only the two embedded font families, the text where expected, and the same bytes on every run.
Needs reportlab (requirements.txt) and pypdf (requirements-ci.txt): skipped without them on a computer, failed in CI."""
import json
import shutil

import pytest

from scripts import make_sheets
from tests.parity.site import skip_unless_ci
from tests.test_build import make_repo, run

try:
    import pypdf
    import reportlab  # noqa: F401
except ImportError:                                 # pragma: no cover - CI always has them
    pypdf = None

FONTS = {"Barlow-Regular", "Barlow-SemiBold", "BarlowCondensed-SemiBold", "BarlowCondensed-Bold"}
LETTER, A4 = (612.0, 792.0), (595.28, 841.89)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    if pypdf is None:
        skip_unless_ci("reportlab and pypdf are not installed (pip install -r requirements-ci.txt); CI always runs this")
    base = tmp_path_factory.mktemp("sheets")
    root, out = make_repo(base), base / "out"
    assert run(root, out)[0] == 0
    assert make_sheets.main(["--root", str(out)]) == 0
    plan = json.loads((out / "_data" / "computed" / "print.json").read_text(encoding="utf-8"))
    return out, plan


def read(path):
    return pypdf.PdfReader(str(path))


def fonts(reader):
    names = set()
    for page in reader.pages:
        for font in (page["/Resources"].get("/Font") or {}).values():
            names.add(str(font.get_object()["/BaseFont"]).lstrip("/").split("+")[-1])
    return names


def test_a_pdf_per_game_day_the_blank_and_the_geometry(made):
    out, plan = made
    folder = out / "score-sheets"
    assert sorted(p.name for p in folder.iterdir()) == sorted([d["file"] for d in plan["days"]] +
                                                              ["blank.pdf", "geometry.json"])
    pages = plan["sheet"]["print"]["pages"]
    assert len(read(folder / "blank.pdf").pages) == pages
    for day in plan["days"]:
        reader = read(folder / day["file"])
        assert len(reader.pages) == pages * len(day["games"])
        for page in reader.pages:
            assert (float(page.mediabox.width), float(page.mediabox.height)) == LETTER
        assert fonts(reader) == FONTS
        text = "\n".join(page.extract_text() for page in reader.pages)
        for game in day["games"]:
            for word in (game["home"]["name"], game["away"]["name"], game["date_label"], game["game_id"]):
                assert word in text
        assert plan["form"]["code"] in text and plan["fingerprint"] in text and plan["league"]["name"] in text


def test_the_blank_has_no_game_but_the_same_frame(made):
    out, plan = made
    reader = read(out / "score-sheets" / "blank.pdf")
    text = reader.pages[0].extract_text()
    assert "Visitors" in text and "Home" in text and "blank sheet" in text and plan["form"]["code"] in text
    assert fonts(reader) == FONTS
    assert reader.metadata["/CreationDate"] == "D:20000101000000+00'00'"     # invariant: no date in the file


def test_the_geometry_is_keyed_by_the_fingerprint(made):
    from scripts.sheets.layout import layout
    out, plan = made
    geo = json.loads((out / "score-sheets" / "geometry.json").read_text(encoding="utf-8"))
    assert geo["format"] == 1 and list(geo["sheets"]) == [plan["fingerprint"]]
    sheet = geo["sheets"][plan["fingerprint"]]
    assert sheet["form"] == plan["form"]["code"] and sheet["pages"] == plan["sheet"]["print"]["pages"]
    assert sheet["papers"]["letter"]["size"] == list(LETTER) and sheet["papers"]["a4"]["size"] == list(A4)
    assert len(sheet["corners"]) == 4 and {h["key"] for h in sheet["header"]} >= {
        "date", "time", "game_id", "venue", "type", "home", "away", "scorekeeper", "checked_by"}
    assert sheet["boxes"] == [b.as_json() for b in layout(plan).boxes]
    assert {b["path"] for b in sheet["boxes"]} >= {"periods.home.0", "final.away", "players.home.11.pts"}


def test_every_run_writes_the_same_bytes_and_a4_is_the_same_layout(made, tmp_path):
    out, plan = made
    again = tmp_path / "again"
    assert make_sheets.main(["--root", str(out), "--out", str(again)]) == 0
    for p in (out / "score-sheets").iterdir():
        assert (again / p.name).read_bytes() == p.read_bytes(), p.name
    a4_plan = tmp_path / "print.json"
    a4_plan.write_text(json.dumps({**plan, "paper": "a4"}), encoding="utf-8")
    a4 = tmp_path / "a4"
    assert make_sheets.main(["--root", str(out), "--plan", str(a4_plan), "--out", str(a4)]) == 0
    page = read(a4 / "blank.pdf").pages[0]
    assert (round(float(page.mediabox.width), 2), round(float(page.mediabox.height), 2)) == A4
    assert (a4 / "geometry.json").read_bytes() == (out / "score-sheets" / "geometry.json").read_bytes()


def test_no_game_day_left_makes_only_the_blank_and_no_plan_makes_nothing(made, tmp_path):
    out, plan = made
    empty = tmp_path / "print.json"
    empty.write_text(json.dumps({**plan, "days": []}), encoding="utf-8")
    folder = tmp_path / "sheets"
    assert make_sheets.main(["--root", str(out), "--plan", str(empty), "--out", str(folder)]) == 0
    assert sorted(p.name for p in folder.iterdir()) == ["blank.pdf", "geometry.json"]
    assert make_sheets.main(["--root", str(out), "--plan", str(tmp_path / "none.json"), "--out", str(folder)]) == 0
    assert not folder.exists()


@pytest.mark.parametrize("sport_id", ["basketball", "curling", "hockey", "slopitch"])
def test_every_sport_makes_its_sheets(sport_id, tmp_path):
    """Each sport's demo league, as the golden files build it, makes a blank and a game day that open."""
    if pypdf is None:
        skip_unless_ci("reportlab and pypdf are not installed (pip install -r requirements-ci.txt); CI always runs this")
    from scripts import build
    from tests.test_golden import TODAY, sample_root
    root = sample_root(tmp_path / "root", sport_id)
    out = tmp_path / "out"
    assert build.main(["--root", str(root), "--sample", "--today", TODAY, "--out", str(out)]) == 0
    assert make_sheets.main(["--root", str(out)]) == 0
    plan = json.loads((out / "_data" / "computed" / "print.json").read_text(encoding="utf-8"))
    day = plan["days"][0]
    reader = read(out / "score-sheets" / day["file"])
    assert len(reader.pages) % len(day["games"]) == 0 and fonts(reader) == FONTS
    shutil.rmtree(out / "score-sheets")
