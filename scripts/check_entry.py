#!/usr/bin/env python3
"""Check the score sheet entry page in Chromium (docs/stage-7-spec.md, section 8), on a site already built.

    python scripts/check_entry.py                       # every <sport>/enter/ (and enter/) under _site/
    python scripts/check_entry.py --site <folder> --paths /enter/
    python scripts/check_entry.py --themes light --widths 360

For each entry page that has a sheet (enter/data/sheet.json), in light and dark at 360 px (and 390 px):
  * it loads with no failed request, no console error, and no request to anywhere but the site itself (GitHub's
    two addresses are allowed, and answered with a failure here, so the check never depends on the network);
  * it carries the noindex tag, and with JavaScript off it says it needs JavaScript;
  * an empty game opens (the first schedule game with no file, by ?game=; in a demo, where every played game has its
    file, the first game the start screen's schedule list offers), its sections are drawn, a box takes the number keyboard,
    a wrong value ("x" in the first number box the rules check) shows a problem on that box (aria-invalid, the message tied to it) and in the list at the top;
  * no sideways page scroll, every button, link, box and list at least 44 px, text contrast (the sweep's checks);
  * the sport's clean paste fixture (sports/<id>/fixtures/paste/clean.txt) opens as a draft with no error (the page
    is given the fixture's own league, paste/context.yml, in place of season.json);
  * the save panel shows the file, Copy and Download, and a github.com link only where the league set `github`
    (never in a sport demo, which saves by Copy and Download only).
A page without a sheet (a sport whose sheet.yml is not written yet) is listed as skipped. Exit 1 on any finding.
CI runs it after the preview build, on the demos (scripts/build_preview.sh); tests/test_entry_page.py runs it on the
stub. Needs Playwright and Chromium (requirements-ci.txt).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.sweep_layouts import JS_CONTRAST, JS_OVERFLOW, JS_TARGETS, load, serve      # noqa: E402

JS_BOXES = r"""() => {
  const out = [];
  for (const el of document.querySelectorAll('input:not([type=file]):not(.st-visually-hidden), select, textarea')) {
    if (!el.checkVisibility()) continue;
    const r = el.getBoundingClientRect();
    if ((r.width < 43.9 || r.height < 43.9)) out.push(`${el.tagName.toLowerCase()}#${el.id} ${Math.round(r.width)}x${Math.round(r.height)}`);
    if (parseFloat(getComputedStyle(el).fontSize) < 16) out.push(`${el.tagName.toLowerCase()}#${el.id}: text under 16 px`);
  }
  return out;
}"""


def entry_pages(site: Path) -> list[str]:
    """The site paths of every entry page under `site` (/enter/, /<sport>/enter/)."""
    return sorted("/" + p.parent.relative_to(site).as_posix() + "/" for p in site.rglob("enter/index.html"))


def _clean_path(path: str) -> str:
    return "/" + "/".join(p for p in path.split("/") if p) + "/"


def check_one(browser, origin: str, path: str, *, theme: str, width: int, repo_root: Path = ROOT) -> list[str]:
    """Findings (one line each) for one entry page in one theme and width. [] when all is well."""
    found: list[str] = []
    path = _clean_path(path)
    url = origin + path
    context = browser.new_context(viewport={"width": width, "height": 800}, color_scheme=theme)
    page = context.new_page()
    outside: list[str] = []
    github = ("https://api.github.com/", "https://raw.githubusercontent.com/")     # allowed, never asked here
    page.route(lambda u: u.startswith(github), lambda route: route.abort())
    page.on("request", lambda r: None if r.url.startswith((origin, "data:", "blob:") + github) else outside.append(r.url))
    try:
        for f in load(page, url, ignore=github):
            found.append(f"{f['check']}: {f['sig']} {f['value']}")
        page.wait_for_function("() => document.querySelector('[data-entry-status]').hidden || "
                               "document.querySelector('[data-entry-status]').textContent.includes('not ready')")
        if not page.evaluate("() => !!document.querySelector('meta[name=robots][content*=noindex]')"):
            found.append("noindex: the page has no noindex tag")
        season = page.evaluate("() => fetch('data/season.json').then(r => r.json())")
        if not page.evaluate("() => fetch('data/sheet.json').then(r => r.ok)"):
            return ["skipped: no sheet.json (this sport's sheet.yml is not written yet)"]
        has_file = set(season["files"]["games"]) | {d["id"] for d in season["files"]["drafts"]}
        games = [r["game_id"] for r in season["schedule"] if r.get("teams_known", True)]
        game = next((g for g in games if g not in has_file), games[0])
        narrow = page.evaluate("""() => { const t = document.querySelector('[data-paste]');
          return t.offsetWidth < t.parentElement.clientWidth * 0.8 ? t.offsetWidth : 0; }""")
        if narrow:
            found.append(f"paste: the box to paste in is only {narrow} px wide")
        if season.get("demo"):
            # a demo's played games all have their file: a visitor starts one from the schedule list, empty
            page.goto(url)
            page.wait_for_selector("[data-start]:not([hidden])")
            offered = page.eval_on_selector_all("#entry-game option", "os => os.map(o => o.value).filter(Boolean)")
            if not offered:
                found.append("demo: the schedule list offers no game to try")
                return found
            game = offered[0]
            page.select_option("#entry-game", game)
            page.click("[data-game-open]")
        else:
            page.goto(url + "?game=" + game)
        page.wait_for_selector(".st-entry-section[data-section]")
        if not page.evaluate("ST.entryPage.text()").endswith("sheet: {}\n"):
            found.append(f"open: {game} did not open as an empty sheet")
        first = page.locator(".st-entry-sheet input[inputmode=numeric]").first
        if first.get_attribute("inputmode") != "numeric":
            found.append("keyboard: the first box does not ask for the number keyboard")
        # a wrong value in a box: the first visible number box that the rules check on this sheet must get the
        # problem on itself. Basketball checks nothing else before a roster row exists, so a row is added first when
        # no box of the empty sheet is checked.
        def wrong_value_lands() -> bool:
            boxes = page.locator(".st-entry-sheet input[inputmode=numeric]:visible")
            for i in range(min(boxes.count(), 8)):
                box = boxes.nth(i)
                box.fill("x")
                page.wait_for_timeout(200)
                if box.get_attribute("aria-invalid") == "true":
                    return True
                box.fill("")
            return False
        if not wrong_value_lands():
            add = page.locator(".st-entry-sheet [data-add-row]:visible")
            if add.count():
                add.first.click()
            if not wrong_value_lands():
                found.append("problems: no number box showed a problem on itself after typing 'x'")
        page.wait_for_selector("#entry-problems a")
        untied = page.evaluate("""() => [...document.querySelectorAll('.st-entry-sheet [aria-invalid=true]')].filter(i => {
          const m = document.getElementById(i.getAttribute('aria-describedby') || ''); return !m || !m.textContent; }).length""")
        if untied:
            found.append(f"problems: {untied} box(es) marked invalid without a message tied to them (aria-describedby)")
        if not page.locator("#entry-problems a").count():
            found.append("problems: the list at the top has no link")
        for name, js in (("overflow", JS_OVERFLOW),):
            o = page.evaluate(js)
            if o:
                found.append(f"overflow: page {o['sw']} px wide at {o['vw']} ({', '.join(o['names'])})")
        for t in page.evaluate(JS_TARGETS):
            found.append(f"targets: {t['sig']} {t['w']}x{t['h']} ({t['text']!r})")
        for t in page.evaluate(JS_BOXES):
            found.append(f"boxes: {t}")
        for t in page.evaluate(JS_CONTRAST)["fails"]:
            found.append(f"contrast: {t['sig']} {t['ratio']}:1 needs {t['need']}:1 ({t['text']!r})")
        # the save panel
        page.click("[data-bar-save]")
        page.click("[data-save-draft]")
        panel = page.locator("[data-save-panel] .st-entry-save")
        if not panel.count() or "game_id: " + game not in panel.locator("pre").text_content():
            found.append("save: the panel does not show the file")
        for what in ("[data-save-copy]", "[data-save-download]"):
            if not panel.locator(what).count():
                found.append(f"save: no {what} button")
        link = panel.locator("[data-save-github]")
        if season.get("demo") or not season.get("github"):
            if link.count():
                found.append("save: a github.com link without `github` in league.yml (or in a demo)")
        elif not link.count() or not link.get_attribute("href").startswith("https://github.com/"):
            found.append("save: no github.com link although league.yml sets `github`")
        page.click("[data-save-close]")
        # a clean chat answer
        paste = repo_root / "sports" / season["sport"]["id"] / "fixtures" / "paste" / "clean.txt"
        if paste.is_file():
            # the fixture's answer is about the fixture's league (paste/context.yml): the page is given that league
            ctx = yaml.safe_load((paste.parent / "context.yml").read_text(encoding="utf-8"))
            fake = dict(season, teams=ctx["teams"], options={**season["options"], **(ctx.get("options") or {})},
                        files={"games": [], "drafts": []},
                        players=[{"team": None, "number": None, "sub": False, "position": None, **p} for p in ctx["players"]],
                        schedule=[{"time": "19:00", "surface": "1", "venue": None, "round": None, "week": None,
                                   "status": "", "teams_known": True, **r, "date": str(r["date"])} for r in ctx["schedule"]])
            page.route("**/enter/data/season.json", lambda route: route.fulfill(
                status=200, content_type="application/json", body=json.dumps(fake)))
            page.goto(url)
            page.wait_for_selector("[data-start]:not([hidden])")
            page.fill("[data-paste]", paste.read_text(encoding="utf-8"))
            page.click("[data-paste-open]")
            try:
                page.wait_for_selector("[data-work]:not([hidden])", timeout=5000)
            except Exception:                                          # noqa: BLE001
                found.append("paste: the clean answer did not open: " + page.locator("[data-start-msg]").text_content())
            else:
                errors = page.evaluate("() => ST.entryPage.problems().filter(p => p.level === 'error').map(p => p.at)")
                if errors:
                    found.append(f"paste: the clean answer has errors at {', '.join(errors)}")
        if outside:
            found.append("requests: the page asked another site: " + ", ".join(sorted(set(outside))[:3]))
    finally:
        context.close()
    return found


def check_js_off(browser, origin: str, path: str) -> list[str]:
    context = browser.new_context(java_script_enabled=False, viewport={"width": 360, "height": 800})
    try:
        page = context.new_page()
        page.goto(origin + _clean_path(path))
        text = page.locator("noscript").first.text_content() or ""
        main = page.inner_text("main")
        found = [] if "needs JavaScript" in main or "needs JavaScript" in text else \
            ["javascript off: the page does not say it needs JavaScript"]
        if "Loading" in main:
            found.append("javascript off: the page says it is loading, which it never will")
        return found
    finally:
        context.close()


def mount_prefix(site: Path, paths: list[str]) -> str:
    """The base path the site was built for ("" or "/repo", the workflow's BASE_PATH), read from each entry page's
    own address (`data-base`), so the pages are served where their links point."""
    prefixes = set()
    for path in paths:
        page = site / _clean_path(path).strip("/") / "index.html"
        found = re.search(r'data-base="([^"]*)"', page.read_text(encoding="utf-8")) if page.is_file() else None
        if found and found.group(1).endswith(_clean_path(path)):
            prefixes.add(found.group(1)[:-len(_clean_path(path))])
    if len(prefixes) > 1:
        raise SystemExit(f"the entry pages in {site} are built for different base paths: {sorted(prefixes)}")
    return prefixes.pop() if prefixes else ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--site", type=Path, default=ROOT / "_site", help="the built site (default: _site)")
    parser.add_argument("--paths", default="", help="comma-separated site paths (default: every enter/ page)")
    parser.add_argument("--themes", default="light,dark")
    parser.add_argument("--widths", default="360,390")
    args = parser.parse_args(argv)
    from playwright.sync_api import sync_playwright
    paths = [p for p in args.paths.split(",") if p] or entry_pages(args.site)
    if not paths:
        print(f"No entry page under {args.site}.")
        return 0
    prefix = mount_prefix(args.site, paths)
    server, origin = serve(args.site, prefix)
    failures = 0
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for path in paths:
                lines: list[str] = []
                skipped = False
                for theme in args.themes.split(","):
                    for width in (int(w) for w in args.widths.split(",")):
                        found = check_one(browser, origin, prefix + path, theme=theme, width=width)
                        if found and found[0].startswith("skipped"):
                            skipped = True
                            break
                        lines += [f"{theme} {width}px: {f}" for f in found]
                    if skipped:
                        break
                if skipped:
                    print(f"{path}: skipped (no sheet.json: the sport's sheet.yml is not written yet)")
                    continue
                lines += check_js_off(browser, origin, prefix + path)
                failures += len(lines)
                print(f"{path}: " + ("ok" if not lines else f"{len(lines)} finding(s)"))
                for line in lines:
                    print("  " + line)
            browser.close()
    finally:
        server.shutdown()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
