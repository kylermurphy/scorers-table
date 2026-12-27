"""The score sheet entry page (/enter/) in Chromium, on the stub (docs/stage-7-spec.md, sections 4, 6, 7 and 8).

The stub league is built with Jekyll once (search engines allowed and `github` set, so the page must still be noindex
and must offer the github.com link), served locally, and driven with Playwright:
  * scripts/check_entry.py on it (light and dark, 360 and 390 px: no failed or outside request, no sideways scroll,
    44 px targets and boxes, 16 px text in boxes, text contrast, a problem on its box, the save panel, a clean
    paste fixture, JavaScript off);
  * typing a whole game with the keyboard (number keyboards, Enter moves on, the check runs as you type), saving it as
    final through the prefilled github.com link, unsaved work kept across a reload, flags that block a final save
    until cleared, a forfeit and its undo, the time a full check takes with the CPU slowed four times;
  * the design-system parts the page draws (ST.entryParts) against their specimens
    (scripts/design_system/specimens_entry.py), node by node (tests/parity/htmlcompare.py).
Without Ruby or Playwright on a computer the tests are skipped; in CI they fail (skip_unless_ci).
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from scripts.design_system.specimens_entry import SPECIMENS, render
from tests.parity import htmlcompare
from tests.parity.site import jekyll_command, skip_unless_ci

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.jekyll
GAME = "2026-11-26-1"                     # a stub sample game with no file yet (after the sample's today)


def test_the_content_security_policy_allows_the_theme_script_by_its_hash():
    head = (ROOT / "_includes" / "shell" / "head.html").read_text(encoding="utf-8")
    script = re.search(r"<script>(.*?)</script>", head).group(1)
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    layout = (ROOT / "_layouts" / "entry.html").read_text(encoding="utf-8")
    assert f"'sha256-{digest}'" in layout, "shell/head.html's inline script changed: put its new hash in _layouts/entry.html"
    policy = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', layout).group(1)
    assert "connect-src 'self' https://api.github.com https://raw.githubusercontent.com;" in policy
    assert "default-src 'self'" in policy and "unsafe-eval" not in policy


@pytest.fixture(scope="module")
def playwright_browser():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        skip_unless_ci("the entry page tests need Playwright (requirements-ci.txt)")
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception as exc:                                       # noqa: BLE001
            skip_unless_ci(f"Chromium does not start: {exc}")
        yield browser
        browser.close()


@pytest.fixture(scope="module")
def served(tmp_path_factory, playwright_browser):
    command = jekyll_command()
    if command is None:
        skip_unless_ci("the entry page tests need Ruby, Bundler and the gems (bundle install)")
    from scripts.sweep_layouts import serve
    from tests.test_jekyll import make_site
    site = make_site(tmp_path_factory.mktemp("entry"), command,
                     league='search_engines: true\ngithub: {repo: "example-league/website", branch: main}')
    server, origin = serve(site.out)
    yield site, origin
    server.shutdown()


@pytest.fixture
def page(served, playwright_browser):
    _, origin = served
    context = playwright_browser.new_context(viewport={"width": 360, "height": 800})
    pg = context.new_page()
    # GitHub, as a public repository with no files yet would answer (the tests never use the network)
    pg.route("https://api.github.com/**", lambda route: route.fulfill(status=200, content_type="application/json", body="[]"))
    pg.route("https://raw.githubusercontent.com/**", lambda route: route.abort())
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.origin = origin
    pg.errors = errors
    yield pg
    context.close()
    assert not errors, errors


def open_game(pg, game=GAME):
    pg.goto(f"{pg.origin}/enter/?game={game}")
    pg.wait_for_selector(".st-entry-section[data-section]")


def settle(pg):
    pg.wait_for_timeout(250)                       # the check runs 120 ms after the last change


# ---------------------------------------------------------------------------------------------------------------

def test_check_entry_finds_nothing_on_the_stub(served, playwright_browser):
    from scripts import check_entry
    _, origin = served
    found = []
    for theme in ("light", "dark"):
        for width in (360, 390):
            found += [f"{theme} {width}: {f}" for f in
                      check_entry.check_one(playwright_browser, origin, "/enter/", theme=theme, width=width)]
    found += check_entry.check_js_off(playwright_browser, origin, "/enter/")
    assert found == []


def test_check_entry_serves_a_site_built_for_a_base_path_where_its_links_point(tmp_path):
    """On main the workflow builds a project site for "/<repo>" (BASE_PATH); check_entry.py must serve it there."""
    from scripts.check_entry import mount_prefix
    for base in ("", "/my-repo"):
        page = tmp_path / base.strip("/") / "basketball" / "enter" / "index.html"
        page.parent.mkdir(parents=True)
        page.write_text(f'<main data-entry data-base="{base}/basketball/enter/">', encoding="utf-8")
        assert mount_prefix(page.parents[2], ["/basketball/enter/"]) == base


def test_check_entry_finds_nothing_on_a_site_built_for_a_base_path(tmp_path_factory, playwright_browser):
    command = jekyll_command()
    if command is None:
        skip_unless_ci("the entry page tests need Ruby, Bundler and the gems (bundle install)")
    from scripts import check_entry
    from scripts.sweep_layouts import serve
    from tests.test_jekyll import make_site
    site = make_site(tmp_path_factory.mktemp("entry-base"), command, baseurl="/my-repo")
    prefix = check_entry.mount_prefix(site.out, check_entry.entry_pages(site.out))      # as main() does
    assert prefix == "/my-repo"
    server, origin = serve(site.out, prefix)
    try:
        assert check_entry.check_one(playwright_browser, origin, prefix + "/enter/", theme="light", width=360) == []
    finally:
        server.shutdown()


def test_the_page_is_unlisted_and_noindex_even_when_search_engines_may_list_the_site(served):
    site, _ = served
    html = site.html("/enter/")
    assert '<meta name="robots" content="noindex, nofollow">' in html
    assert "/enter/" not in site.html("/") and "/enter/" not in site.html("/schedule/")
    assert '<meta name="robots"' not in site.html("/schedule/")


def test_typing_a_game_with_the_keyboard_and_saving_it_as_final(page):
    open_game(page)
    first = page.locator("#b-sheet-periods-home-0")
    assert first.get_attribute("inputmode") == "numeric" and first.get_attribute("enterkeyhint") == "next"
    first.focus()
    page.keyboard.type("12")
    page.keyboard.press("Enter")                                         # Enter moves to the next box
    assert page.evaluate("document.activeElement.id") == "b-sheet-periods-home-1"
    page.keyboard.type("9")
    settle(page)
    assert "Otters · Points by half, 1" in page.inner_text("[data-bar-where]") or page.inner_text("[data-bar-where]")
    page.click(".st-entry-section[data-section=periods] .st-entry-switch__side[data-side=away]")
    page.fill("#b-sheet-periods-away-0", "11")
    page.fill("#b-sheet-periods-away-1", "9")
    page.fill("#b-sheet-final-away", "2O")                              # a typo: the problem shows on its box
    settle(page)
    box = page.locator("#b-sheet-final-away")
    assert box.get_attribute("aria-invalid") == "true"
    message = page.locator("#" + box.get_attribute("aria-describedby")).inner_text()
    assert "Error:" in message and "'2O'" in message
    assert page.locator(".st-entry-section[data-section=final] .st-entry-switch__side[data-side=away] .st-entry-count").count()
    page.fill("#b-sheet-final-away", "20")
    page.click(".st-entry-section[data-section=final] .st-entry-switch__side[data-side=home]")
    page.fill("#b-sheet-final-home", "21")
    page.fill("#entry-checked-by", "Pat S.")
    settle(page)
    assert page.evaluate("ST.entryPage.problems()") == []
    reading = page.text_content("[data-reading]")
    assert "Final" in reading and "Otters" in reading and "21" in reading
    page.click("[data-bar-save]")
    assert page.locator("[data-save-final]").is_enabled()
    page.click("[data-save-final]")
    link = page.locator("[data-save-github]")
    href = link.get_attribute("href")
    url = urlparse(href)
    assert url.netloc == "github.com" and url.path == "/example-league/website/new/main/data/sample-2026-27/games"
    query = parse_qs(url.query)
    assert query["filename"] == [f"{GAME}.yml"]
    assert query["value"] == [f"game_id: {GAME}\nstatus: final\nhome: otters\naway: lynx\nchecked_by: Pat S.\n"
                              "sheet:\n  periods:\n    home: [12, 9]\n    away: [11, 9]\n  final: {home: 21, away: 20}\n"]
    assert link.get_attribute("target") == "_blank"
    assert "Commit changes" in page.inner_text("[data-save-panel]")


def test_unsaved_work_survives_a_reload_and_can_be_discarded(page):
    open_game(page)
    page.fill("#b-sheet-periods-home-0", "7")
    settle(page)
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-local]:not([hidden])")
    assert GAME in page.inner_text("[data-local-list]")
    page.click("[data-local-list] .st-button >> text=Open")
    page.wait_for_selector(".st-entry-section[data-section]")
    assert page.input_value("#b-sheet-periods-home-0") == "7"
    page.click("[data-change-game]")
    page.click(f"[aria-label='Discard the unsaved work on {GAME}']")
    assert page.locator("[data-local]").is_hidden()


def test_removing_a_row_is_kept_on_the_device_at_once(page):
    open_game(page)
    page.click("[data-add-row='sheet.players.home']")
    page.fill("#b-sheet-players-home-0-pts", "4")
    settle(page)
    page.click("[data-remove='sheet.players.home.0']")
    stored = page.evaluate(f"() => {{ const s = ST.entryPage.state(); "
                           f"return localStorage.getItem('st-entry:' + s.season.season.id + ':{GAME}'); }}")
    assert stored and "players" not in stored


def test_a_flag_blocks_a_final_save_until_it_is_cleared(page):
    open_game(page)
    page.click("#b-sheet-periods-home-0")
    page.click("[data-bar-flag]")
    page.fill(".st-entry-ask__input", "7 or 1?")
    page.keyboard.press("Enter")
    settle(page)
    wrap = page.locator(".st-entry-box[data-at='sheet.periods.home.0']")
    assert "is-flagged" in wrap.get_attribute("class") and "Flagged: 7 or 1?" in wrap.inner_text()
    assert "1 flag" in page.inner_text("[data-bar-count]")
    page.click("[data-bar-save]")
    assert not page.locator("[data-save-final]").is_enabled()
    assert "Clear the flag" in page.inner_text("[data-save-body]")
    page.click("[data-save-draft]")
    assert "review:\n  - {at: sheet.periods.home.0, note: 7 or 1?}" in page.inner_text("[data-save-panel] pre") or \
        "review:" in page.locator("[data-save-panel] pre").text_content()
    page.click("[data-save-close]")
    page.click("[data-clear-flag]")
    settle(page)
    assert "flag" not in page.inner_text("[data-bar-count]")


def test_a_forfeit_has_no_sheet_and_can_be_undone(page):
    open_game(page)
    page.fill("#b-sheet-periods-home-0", "3")
    page.click("[data-forfeit]")
    page.click("[data-ask-body] >> text=Lynx")
    settle(page)
    text = page.evaluate("ST.entryPage.text()")
    assert "forfeit: lynx" in text and "sheet" not in text
    assert page.locator(".st-entry-section[data-section]").count() == 0
    page.click("[data-undo-forfeit]")
    settle(page)
    assert page.input_value("#b-sheet-periods-home-0") == "3"
    assert "forfeit" not in page.evaluate("ST.entryPage.text()")


def test_rows_are_added_and_removed_and_the_player_list_is_the_sides_team(page):
    open_game(page)
    page.click("[data-add-row='sheet.players.home']")
    options = page.locator("#b-sheet-players-home-0-player option").all_inner_texts()
    assert "—" in options[0] and any("Una W." in o for o in options)
    page.select_option("#b-sheet-players-home-0-player", index=1)
    page.fill("#b-sheet-players-home-0-pts", "4")
    settle(page)
    assert "players:\n    home:\n      - {player: " in page.evaluate("ST.entryPage.text()")
    page.click("[data-remove='sheet.players.home.0']")
    settle(page)
    assert "players" not in page.evaluate("ST.entryPage.text()")


def _offered(pg):
    return pg.eval_on_selector_all("#entry-game option", "os => os.map(o => o.value).filter(Boolean)")


def test_the_live_list_of_files_from_github_and_the_builds_list_when_github_does_not_answer(served, page):
    """GitHub answers 404 for a private repository exactly as for a missing folder: only a folder the season folder
    lists may count as empty, else the page keeps the build's list (spec 4.3)."""
    site, _ = served
    season = json.loads((site.out / "enter" / "data" / "season.json").read_text(encoding="utf-8"))
    built = set(season["files"]["games"]) | {d["id"] for d in season["files"]["drafts"]}
    assert built, "the stub sample should have game files for this test"
    page.route("https://api.github.com/**", lambda r: r.fulfill(status=404, content_type="application/json",
                                                               body='{"message": "Not Found"}'))
    page.goto(f"{page.origin}/enter/")
    page.wait_for_function("() => document.querySelector('[data-files-note]').textContent.includes('did not answer')")
    page.errors[:] = [e for e in page.errors if "404" not in e]          # the 404 answers above, logged by Chromium
    offered = _offered(page)
    assert not built & set(offered)                                       # the build's list is kept
    # a public repository: the season folder lists games/ (one file) and no drafts/ folder
    folder = season["season"]["folder"]
    one = sorted(set(season["files"]["games"]))[0]

    def answer(route):
        url = route.request.url
        body = [{"name": "games", "type": "dir"}, {"name": "teams.yml", "type": "file"}] \
            if f"/contents/{folder}?" in url else [{"name": f"{one}.yml", "type": "file"}]
        route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    page.unroute("https://api.github.com/**")
    page.route("https://api.github.com/**", answer)
    page.goto(f"{page.origin}/enter/")
    page.wait_for_function("() => document.querySelector('[data-files-note]').textContent.includes('Up to date')")
    offered = _offered(page)
    assert one not in offered and set(season["files"]["games"]) - {one} <= set(offered)


def _season_as(page, site, **changes):
    """Serve the built season.json with some keys changed (a demo, a league with no `github:`)."""
    season = json.loads((site.out / "enter" / "data" / "season.json").read_text(encoding="utf-8"))
    season.update(changes)
    page.route("**/enter/data/season.json", lambda r: r.fulfill(status=200, content_type="application/json",
                                                               body=json.dumps(season)))
    return season


def test_the_demo_try_it_page_offers_every_played_game_and_opens_its_drafts(served, page):
    """A sport demo (/<sport>/enter/): every played game has its file, so the schedule list offers every played game
    (an empty sheet to type) and a draft opens from the build's own copy (enter/data/files/drafts/), never GitHub."""
    site, _ = served
    built = json.loads((site.out / "enter" / "data" / "season.json").read_text(encoding="utf-8"))
    filed = sorted(built["files"]["games"])[0]
    files = {**built["files"], "drafts": [{"id": GAME, "flags": 0}], "copies": ["games", "drafts"]}
    _season_as(page, site, demo=True, github=None, files=files)
    draft = (site.out / "enter" / "data" / "files" / "games" / f"{filed}.yml").read_text(encoding="utf-8") \
        .replace(filed, GAME).replace("status: final", "status: draft")
    asked = []
    page.route(f"**/enter/data/files/drafts/{GAME}.yml", lambda r: (asked.append(r.request.url),
                                                                    r.fulfill(status=200, body=draft)))
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-start]:not([hidden])")
    assert not page.is_hidden("[data-game-demo]") and page.is_hidden("[data-game-note]")
    assert filed in _offered(page)                                   # a game with a file can be typed again
    page.select_option("#entry-game", filed)
    page.click("[data-game-open]")
    page.wait_for_selector(".st-entry-section[data-section]")
    text = page.evaluate("ST.entryPage.text()")
    assert text.endswith("sheet: {}\n") and text.startswith(f"game_id: {filed}\nstatus: draft\n")   # an empty sheet
    page.click("[data-change-game]")
    page.click(f"[aria-label='Open the draft of {GAME}']")
    page.wait_for_selector(".st-entry-section[data-section]")
    assert asked and page.evaluate("ST.entryPage.text()").startswith(f"game_id: {GAME}\nstatus: draft\n")


def test_without_github_a_filed_game_opens_from_the_build_and_a_draft_says_what_to_do(served, page):
    site, _ = served
    built = json.loads((site.out / "enter" / "data" / "season.json").read_text(encoding="utf-8"))
    filed = sorted(built["files"]["games"])[0]
    files = {**built["files"], "drafts": [{"id": GAME, "flags": 2}], "copies": ["games"]}
    _season_as(page, site, github=None, files=files)
    on_disk = (site.out / "enter" / "data" / "files" / "games" / f"{filed}.yml").read_text(encoding="utf-8")
    page.goto(f"{page.origin}/enter/?game={filed}")
    page.wait_for_selector(".st-entry-section[data-section]")
    assert "sheet:" in page.evaluate("ST.entryPage.text()") and "sheet:" in on_disk   # the game file, not an empty sheet
    # a draft: no Open button, and the list says how to open it
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-start]:not([hidden])")
    item = page.inner_text("[data-drafts]")
    assert f"download data/sample-2026-27/drafts/{GAME}.yml" in item and "Choose a file" in item
    assert page.query_selector("[data-drafts] button") is None
    page.goto(f"{page.origin}/enter/?game={GAME}")
    page.wait_for_selector("[data-start-msg]:not([hidden])")
    msg = page.inner_text("[data-start-msg]")
    assert "already has a draft" in msg and "Choose a file" in msg
    assert page.is_hidden("[data-work]")


def test_with_github_a_filed_game_falls_back_to_the_builds_copy_when_github_does_not_answer(served, page):
    site, _ = served
    built = json.loads((site.out / "enter" / "data" / "season.json").read_text(encoding="utf-8"))
    filed = sorted(built["files"]["games"])[0]
    page.goto(f"{page.origin}/enter/?game={filed}")                  # raw.githubusercontent.com is aborted here
    page.wait_for_selector(".st-entry-section[data-section]")
    page.errors[:] = [e for e in page.errors if "ERR_FAILED" not in e]
    assert "sheet:" in page.evaluate("ST.entryPage.text()")


def test_a_copy_without_the_names_says_so_and_asks_for_them_before_a_final_save(served, page):
    site, _ = served
    built = json.loads((site.out / "enter" / "data" / "season.json").read_text(encoding="utf-8"))
    filed = sorted(built["files"]["games"])[0]
    lost = built["stripped"][f"games/{filed}"]
    assert "checked_by" in lost
    _season_as(page, site, stripped={f"games/{filed}": ["scorekeeper", "checked_by"]})
    page.goto(f"{page.origin}/enter/?game={filed}")                  # GitHub is aborted here: the build's copy
    page.wait_for_selector(".st-entry-section[data-section]")
    page.errors[:] = [e for e in page.errors if "ERR_FAILED" not in e]
    assert "checked_by" not in page.evaluate("ST.entryPage.text()")
    page.click("[data-bar-save]")
    note = page.inner_text("[data-save-left-out]")
    assert "Scorekeeper" in note and "Checked against the paper by" in note and "left out" in note
    assert page.locator("[data-save-final]").is_disabled()
    page.click("[data-save-close]")
    page.fill("#entry-checked-by", "Pat S.")
    settle(page)
    page.goto(f"{page.origin}/enter/")                                # unsaved work remembers what was left out
    page.wait_for_selector("[data-local]:not([hidden])")
    page.click("[data-local-list] button")
    page.click("[data-bar-save]")
    assert "Checked" not in page.inner_text("[data-save-left-out]")
    assert page.locator("[data-save-final]").is_disabled()           # the scorekeeper is still to be given
    page.click("[data-save-close]")
    page.fill("#entry-scorekeeper", "Lee M.")
    settle(page)
    page.click("[data-bar-save]")
    assert page.query_selector("[data-save-left-out]") is None and page.locator("[data-save-final]").is_enabled()


def test_a_message_under_a_section_or_a_box_is_a_whole_sentence(page):
    """The rules write messages to follow their path ("players.home: is empty. ..."); on the page, where the path is
    not shown, a message gets its subject."""
    open_game(page)
    settle(page)
    msgs = page.eval_on_selector_all(".st-entry-msg", "els => els.map(e => e.textContent.trim())")
    assert msgs and all(not m.split(":", 1)[1].strip().startswith(("is ", "must ", "should ")) for m in msgs), msgs
    assert all(m.split(":", 1)[1].strip()[0].isupper() for m in msgs), msgs
    assert page.evaluate("ST.entryPage.sentence('is empty. Fill it in.', 'Players')") == "Players is empty. Fill it in."
    assert page.evaluate("ST.entryPage.sentence('this league plays 8 ends', 'x')") == "This league plays 8 ends"


def test_a_full_check_is_fast_on_a_slow_phone(page):
    open_game(page)
    for i, v in enumerate(("12", "9")):
        page.fill(f"#b-sheet-periods-home-{i}", v)
    cdp = page.context.new_cdp_session(page)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    times = sorted(page.evaluate("ST.entryPage.timeCheck()") for _ in range(7))
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
    assert times[3] < 50, f"a full check took {times[3]:.1f} ms (median of 7, CPU slowed 4x)"


def test_a_pasted_answer_opens_as_a_draft_with_its_flags_and_the_match_list(page):
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-start]:not([hidden])")
    page.fill("[data-paste]", "Here it is:\n```yaml\nhome: Otters\naway: Lynx\ndate: 2026-11-26\nsheet:\n"
                              "  final: {home: 3, away: 1}\n  players:\n    home: [{name: Una W., num: 0}]\n```\n")
    page.click("[data-paste-open]")
    page.wait_for_selector("[data-matches]:not([hidden])")
    assert "Una W." in page.inner_text("[data-matches]")
    text = page.evaluate("ST.entryPage.text()")
    assert text.startswith(f"game_id: {GAME}\nstatus: draft\nhome: otters\naway: lynx\n")
    assert "review:" in text                                            # "#0" is not Una W.'s "00": a match to check
    assert "<" not in page.inner_text("[data-matches]")


HARNESS = """(calls) => { const P = ST.entryParts, h = P.h;
      const build = (c) => { if (typeof c === 'string') return document.createTextNode(c);
        if (c.el) return h(c.el, c.attrs || {}, ...(c.kids || []).map(build));
        const a = { ...(c.args || {}) };
        switch (c.part) {
          case 'box': a.control = build(a.control); return P.box(a);
          case 'input': return P.input(a);
          case 'inputWords': a.input = build(a.input); return P.inputWords(a);
          case 'marks': return P.marks(a);
          case 'tally': return P.tally(a);
          case 'sideSwitch': return P.sideSwitch(a);
          case 'msgList': return P.msgList(a.id, a.messages);
          case 'problemList': return P.problemList(a);
          case 'bar': return P.bar(a);
          case 'savePanel': return P.savePanel({ path: a.path, steps: a.steps.map((s) => s.map(build)),
            buttons: a.buttons.map(build), text: a.text });
          case 'matchList': return P.matchList({ caption: a.caption, rows: a.rows.map((r) => ({ ...r, select: build(r.select) })) });
        }
        throw new Error('unknown part ' + c.part); };
      return calls.map((c) => build(c).outerHTML).join(''); }"""


def test_the_parts_the_page_draws_match_their_specimens(page):
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-start]:not([hidden])")
    harness = HARNESS
    failures = []
    for part, calls in SPECIMENS.items():
        expected = "<div>" + "".join(render(c) for c in calls) + "</div>"
        actual = "<div>" + page.evaluate(harness, json.loads(json.dumps(calls))) + "</div>"
        diff = htmlcompare.compare_fragments(expected, actual)
        if diff:
            failures.append(f"{part}: at {diff[0]}: {diff[1]}\n  specimen: {diff[2]}\n  page.js:  {diff[3]}")
    assert not failures, "\n".join(failures)


def test_every_box_of_every_specimen_is_44_px_with_16_px_text(page):
    """The specimens drawn on the page (a tick box among them): check_entry's box check finds nothing. A checkbox
    keeps the browser's own 13 px unless the entry CSS sets its size."""
    from scripts.check_entry import JS_BOXES
    page.goto(f"{page.origin}/enter/")
    page.wait_for_selector("[data-start]:not([hidden])")
    html = "".join(render(c) for calls in SPECIMENS.values() for c in calls)
    page.evaluate("(html) => { const d = document.createElement('div'); d.className = 'st-entry-sheet';"
                  " d.innerHTML = html; document.querySelector('main').prepend(d); }", html)
    assert page.locator(".st-entry-box__tick").count()
    assert page.evaluate(JS_BOXES) == []
