"""The printable score sheets on the built site (docs/score-sheets-spec.md, 4): the league.yml setting, and the
Schedule page's links, which exist only for files that do (no dead link). The build and the PDFs themselves are
tested in test_sheets_plan.py and test_sheets_pdf.py."""
import os
import re

import pytest

from scripts import make_sheets
from scripts.core.config import build_league
from tests.test_jekyll import Page, jekyll, make_site, not_github  # noqa: F401  (fixtures)

BASE = "/club"
PDF_RE = re.compile(r"/score-sheets/[^/]*\.pdf$")


def league(value):
    return build_league({"name": "A League", "sport": "stub", "timezone": "UTC", "score_sheets": value})


@pytest.mark.parametrize("value", ["letter", "a4", False])
def test_the_setting_is_read(value):
    built, problems = league(value)
    assert built is not None and built.score_sheets == value, problems


def test_the_setting_is_letter_when_left_out():
    built, _ = build_league({"name": "A League", "sport": "stub", "timezone": "UTC"})
    assert built.score_sheets == "letter"


@pytest.mark.parametrize("value", ["legal", "A4 paper", True, 4, None])
def test_a_wrong_value_names_the_line_and_the_choices(value):
    built, problems = league(value)
    assert built is None
    [problem] = [p for p in problems if p.at == "score_sheets"]
    assert "letter" in problem.message and "a4" in problem.message and "false" in problem.message


def pdf_links(site) -> list[str]:
    return [h for h in Page(site.html("/schedule/")).hrefs if PDF_RE.search(h)]


def test_the_schedule_links_the_sheets_that_exist_and_no_others(tmp_path_factory, jekyll):
    if not os.environ.get("CI"):
        pytest.importorskip("reportlab")
    made: dict = {}

    def sheets(root):
        assert make_sheets.main(["--root", str(root)]) == 0
        days = sorted(p.name for p in (root / "score-sheets").glob("2*.pdf"))
        assert len(days) > 1
        (root / "score-sheets" / days[0]).unlink()             # planned but not there: not linked
        made["days"] = days[1:]

    site = make_site(tmp_path_factory.mktemp("sheets"), jekyll, baseurl=BASE, after=sheets)
    expected = [f"{BASE}/score-sheets/{name}" for name in [*made["days"], "blank.pdf"]]
    assert sorted(pdf_links(site)) == sorted(expected)
    assert all((site.out / h[len(BASE) + 1:]).is_file() for h in expected)
    html = site.html("/schedule/")
    assert "Print a score sheet" in html and "Score sheets (PDF)" in html


def test_score_sheets_false_makes_no_files_and_no_links(tmp_path_factory, jekyll):
    def sheets(root):
        assert not (root / "_data" / "computed" / "print.json").exists()
        assert make_sheets.main(["--root", str(root)]) == 0
        assert not (root / "score-sheets").exists()

    site = make_site(tmp_path_factory.mktemp("nosheets"), jekyll, league="score_sheets: false", after=sheets)
    assert pdf_links(site) == []
    assert "score sheet" not in site.html("/schedule/").lower()
