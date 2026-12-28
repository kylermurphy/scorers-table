"""The entry page with basketball, the pilot sport (docs/stage-7-spec.md, sections 4 and 6), in Chromium: the kinds the
stub does not draw (the running score with its quarter lines, free-throw circles, foul tally boxes, a written-in
name) typed box by box, saved as final through the github.com link, and the saved file accepted by the build
(`build.py --check`, the Python rules), so the page and the Python agree on a whole game. Without Ruby or
Playwright on a computer the tests are skipped; in CI they fail (skip_unless_ci).
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from tests.parity.site import jekyll_command, skip_unless_ci
from tests.test_entry_page import playwright_browser  # noqa: F401  (the module's Chromium)

pytestmark = pytest.mark.jekyll
GAME = "2026-11-19-1"                   # Herons (home) v Comets (away) in the basketball sample; its file is removed


def to_basketball(root: Path) -> None:
    from scripts import make_sample
    league = root / "league.yml"
    league.write_text(re.sub(r"(?m)^sport: .*$", "sport: basketball", league.read_text(encoding="utf-8")),
                      encoding="utf-8")
    for sample in (root / "data").glob("sample-*"):
        shutil.rmtree(sample)
    make_sample.write_all(root, make_sample.generate_all(root))
    (root / "data" / "sample-2026-27" / "games" / f"{GAME}.yml").unlink()


@pytest.fixture(scope="module")
def served(tmp_path_factory, playwright_browser):  # noqa: F811
    command = jekyll_command()
    if command is None:
        skip_unless_ci("the entry page tests need Ruby, Bundler and the gems (bundle install)")
    from scripts.sweep_layouts import serve
    from tests.test_jekyll import make_site
    site = make_site(tmp_path_factory.mktemp("entry-bb"), command,
                     league='github: {repo: "example-league/website", branch: main}', edit=to_basketball)
    server, origin = serve(site.out)
    yield site, origin
    server.shutdown()


@pytest.fixture
def page(served, playwright_browser):  # noqa: F811
    _, origin = served
    context = playwright_browser.new_context(viewport={"width": 390, "height": 844})
    pg = context.new_page()
    pg.route("https://api.github.com/**", lambda route: route.abort())          # "GitHub did not answer"
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errors.append(m.text))
    pg.origin = origin
    yield pg
    context.close()
    assert not errors, errors


def settle(pg):
    pg.wait_for_timeout(250)


def test_a_whole_basketball_game_typed_in_and_saved_is_what_the_build_accepts(served, page):
    site, _ = served
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-start]:not([hidden])")
    page.select_option("#entry-game", GAME)
    page.click("[data-game-open]")
    page.wait_for_selector(".st-entry-section[data-section=running]")
    rows = {"home": [("44", "jax-f", "MX", 2), ("72", "noa-a", "", 0)], "away": [("1", "amy-p", "", 1)]}
    for side, players in rows.items():
        page.click(f".st-entry-section[data-section=players] .st-entry-switch__side[data-side={side}]")
        for i, (num, player, ft, fouls) in enumerate(players):
            page.click(f"[data-add-row='sheet.players.{side}']")
            base = f"#b-sheet-players-{side}-{i}"
            page.fill(base + "-num", num)
            page.select_option(base + "-player", player)
            page.check(base + "-here")
            for k, ch in enumerate(ft):
                page.click(f"{base}-ft [data-i='{k}']")
                if ch == "X":
                    page.click(f"{base}-ft [data-i='{k}']")
            for k in range(fouls):
                page.click(f"{base}-fouls [data-i='{k}']")
    # a box scrolled to (here by Playwright, as by a problem's link) is clear of the fixed Player column, not under it
    page.evaluate("document.querySelector('[data-section=players] [data-side-panel=away] .st-table-wrap').scrollLeft = 1e4")
    page.locator("#b-sheet-players-away-0-num").scroll_into_view_if_needed()
    hidden = page.evaluate("""() => { const el = document.querySelector('#b-sheet-players-away-0-num');
      const r = el.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + 4, r.top + r.height / 2);
      return !(hit === el || el.contains(hit)); }""")
    assert not hidden, "the # box is under the fixed Player column"
    # a sub not in players.yml, written in by name (a draft only)
    page.click("[data-add-row='sheet.players.away']")
    page.fill("#b-sheet-players-away-1-num", "8")
    page.select_option("#b-sheet-players-away-1-player", "__other")
    page.fill("[data-write-in='sheet.players.away.1.name']", "Sam Q.")
    page.check("#b-sheet-players-away-1-here")
    # circles: five drawn, the next five once the fifth is filled
    page.click(".st-entry-section[data-section=players] .st-entry-switch__side[data-side=home]")
    circles = page.locator("#b-sheet-players-home-1-ft .st-entry-mark")
    assert circles.count() == 5
    for _ in range(5):
        page.click(f"#b-sheet-players-home-1-ft [data-i='{circles.count() - 1}']")
    assert page.locator("#b-sheet-players-home-1-ft .st-entry-mark").count() == 10
    for k in range(4, -1, -1):                                   # empty them again: tap twice each, last first
        page.click(f"#b-sheet-players-home-1-ft [data-i='{k}']")
        page.click(f"#b-sheet-players-home-1-ft [data-i='{k}']")
    assert page.locator("#b-sheet-players-home-1-ft .st-entry-mark").count() == 5
    # the running score, the quarter lines, the score boxes
    sheet = {"home": ({2: "44", 4: "72", 5: "44"}, [2, 4, 4, 5], {"q1": 2, "q2": 4, "q3": 4, "q4": 5, "final": 5}),
             "away": ({2: "1", 4: "8"}, [0, 2, 4, 4], {"q1": 0, "q2": 2, "q3": 4, "q4": 4, "final": 4})}
    for side, (running, lines, boxes) in sheet.items():
        page.click(f".st-entry-section[data-section=running] .st-entry-switch__side[data-side={side}]")
        for total, num in running.items():
            page.fill(f"#b-sheet-running-{side}-{total}", num)
        for q, total in enumerate(lines):
            page.fill(f"#b-sheet-lines-{side}-{q}", str(total))
        for key, total in boxes.items():
            page.fill(f"#b-sheet-boxes-{side}-{key}", str(total))
    # the switch shows that team in every section
    page.click(".st-entry-section[data-section=boxes] .st-entry-switch__side[data-side=home]")
    page.fill("#b-sheet-boxes-home-q2", "5")                    # a slip: shown on its box, then put right
    settle(page)
    assert page.get_attribute("#b-sheet-boxes-home-q2", "aria-invalid") == "true"
    page.fill("#b-sheet-boxes-home-q2", "4")
    page.fill("#entry-checked-by", "Lee M.")
    settle(page)
    page.click("[data-bar-save]")
    blockers = page.inner_text("[data-save-body]")
    assert "Sam Q." in page.evaluate("ST.entryPage.text()")
    assert not page.locator("[data-save-final]").is_enabled(), "a written-in name cannot be saved as final"
    assert "Comets, row 2, Player: Sam Q. isn't matched to a player id yet" in blockers
    page.click("[data-save-close]")
    # the sub turns out to be on the list after all
    page.click(".st-entry-section[data-section=players] .st-entry-switch__side[data-side=away]")
    page.select_option("#b-sheet-players-away-1-player", "eli-f")
    settle(page)
    page.click("[data-bar-save]")
    assert page.locator("[data-save-final]").is_enabled(), page.inner_text("[data-save-body]")
    page.click("[data-save-final]")
    href = page.get_attribute("[data-save-github]", "href")
    url = urlparse(href)
    assert url.netloc == "github.com" and url.path == "/example-league/website/new/main/data/sample-2026-27/games"
    query = parse_qs(url.query)
    assert query["filename"] == [f"{GAME}.yml"]
    text = query["value"][0]
    assert text.startswith(f"game_id: {GAME}\nstatus: final\nhome: herons\naway: comets\nchecked_by: Lee M.\nsheet:\n")
    assert "{player: jax-f, num: 44, here: true, ft: MX, fouls: 2}" in text and "Sam Q." not in text
    # the build takes it as it is
    from scripts import build
    (site.root / "data" / "sample-2026-27" / "games" / f"{GAME}.yml").write_text(text, encoding="utf-8")
    assert build.main(["--root", str(site.root), "--out", str(site.root), "--today", "2026-11-20", "--check"]) == 0


def test_a_check_of_a_full_basketball_game_is_fast_on_a_slow_phone(served, page):
    site, _ = served
    full = sorted((site.root / "data" / "sample-2026-27" / "games").glob("*.yml"))[-1]
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-start]:not([hidden])")
    page.fill("[data-paste]", full.read_text(encoding="utf-8"))
    page.click("[data-paste-open]")
    page.wait_for_selector(".st-entry-section[data-section=running]")
    cdp = page.context.new_cdp_session(page)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    times = sorted(page.evaluate("ST.entryPage.timeCheck()") for _ in range(7))
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
    assert times[3] < 50, f"a full check took {times[3]:.1f} ms (median of 7, CPU slowed 4x)"


def test_the_reading_shows_overtime(page):
    from tests.test_entry_sports import open_fixture, score_table
    open_fixture(page, "basketball", "flagrant-in-overtime")
    table = score_table(page)
    assert table[0] == ["Team", "Q1", "Q2", "Q3", "Q4", "OT", "Final"]
    assert [row[5:] for row in table[1:]] == [["3", "25"], ["2", "24"]]
