#!/usr/bin/env python3
"""The layout sweep: every sport in every layout, checked by machine and screenshotted (docs/stage-6-spec.md,
section 4). A tool for the end of a stage, not a CI step (CI only uses --built).

    python scripts/sweep_layouts.py                        # every sport x every layout, light+dark, 360+390
    python scripts/sweep_layouts.py --sports curling --layouts classic,scoreboard
    python scripts/sweep_layouts.py --extras               # also: league colour, logo, empty season, long name, JS off
    python scripts/sweep_layouts.py --built _site --checks overflow,requests --widths 360    # no building (CI)

For each site it writes a sport's demo root (scripts/preview_root.py), sets `layout:` (and the extra), runs
build.py and Jekyll in a temporary copy of the repository (the landing page overlay off), and serves the result
at the path its `baseurl` names (/<sport>-<layout>/). The repository's own _site/, _data/computed/ and stub
pages are never touched.

The report is docs/qa/layouts.md (only a full run writes it; a narrowed run writes <out>/layouts.md, or give
--report). Screenshots go to --out (default: a new temporary folder), contact sheets to <out>/sheets/.

Exit codes: 0 done (a full run exits 0 with findings: it is a report), 1 findings with --built or --strict,
2 usage, or a build that failed.
"""
from __future__ import annotations

import argparse
import atexit
import datetime
import functools
import html
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import preview_root                                  # noqa: E402
from scripts.check_contrast import layout_ids                     # noqa: E402
from scripts.core.sports import demo_sports                       # noqa: E402

LOGO = ROOT / "tests" / "fixtures" / "logo" / "logo.svg"
REPORT = ROOT / "docs" / "qa" / "layouts.md"
CHECKS = ("requests", "console", "overflow", "targets", "contrast", "fonts", "jsoff", "logo")
CHECK_NAMES = {"requests": "Failed requests", "console": "Console errors", "overflow": "Sideways scroll",
               "targets": "Touch targets under 44 px", "contrast": "Text contrast", "fonts": "Fonts not loaded",
               "jsoff": "JavaScript off", "logo": "League logo"}
THEMES = ("light", "dark")
WIDTHS = (360, 390)
VARIANTS = ("colour", "logo", "empty", "longname")
VARIANT_NAMES = {"colour": "League colour", "logo": "Logo", "empty": "Empty season", "longname": "Long name"}
SHOT_PAGES = ("home", "schedule", "stats", "game", "enter", "sheet")
PAGE_ORDER = ("home", "schedule", "stats", "teams", "archive", "game", "player", "team", "season", "enter", "sheet")
# The score sheet entry page (/enter/) is drawn by JavaScript: the sweep waits for what it draws, fails its GitHub
# calls on purpose (the check never depends on the network) and leaves it out of the JavaScript-off comparison
# (without JavaScript it says it needs it: scripts/check_entry.py checks that).
ENTRY_READY = {"enter": "[data-start]:not([hidden])", "sheet": ".st-entry-section[data-section]"}
GITHUB = ("https://api.github.com/", "https://raw.githubusercontent.com/")
LONG_NAME = "The Northern Lakeshore and District Masters Recreational Sports Association"
COLOUR, COLOUR_DARK = "#1D3A6E", "#3B63A8"
TODAY = "2026-11-20"                                              # the sample season's as_of: repeatable builds
NOT_COPIED = {".git", "_site", "data", "docs", "tests", "_games", "_players", "_teams", "_archive", "calendar",
              ".jekyll-cache", "__pycache__", "_config.landing.yml", "score-sheets", "vendor", ".pytest_cache", "node_modules"}


class BuildFailed(Exception):
    pass


# --- Building ----------------------------------------------------------------------------------------------

def site_key(sport: str, layout: str, variant: str | None = None) -> str:
    return f"{sport}-{layout}" + (f"-{variant}" if variant else "")


def league_text(sport: str, layout: str, variant: str | None = None) -> str:
    """The demo's league.yml with `layout:` set, and the extra's lines."""
    text = preview_root.league_text(sport)
    text, n = re.subn(r"(?m)^layout:.*$", f"layout: {layout}", text)
    assert n == 1
    if variant == "colour":
        text += f'colour: "{COLOUR}"\ncolour_dark: "{COLOUR_DARK}"\n'
    elif variant == "logo":
        text += "logo: assets/league/logo.svg\n"
    elif variant == "empty":
        text = re.sub(r"(?m)^sample_data:.*$", "sample_data: false", text)
    elif variant == "longname":
        text = re.sub(r"(?m)^name:.*$", lambda _: f"name: {json.dumps(LONG_NAME)}", text)
    return text


def demo_root(dest: Path, sport: str, layout: str, variant: str | None = None) -> Path:
    preview_root.write_root(sport, dest)
    (dest / "league.yml").write_text(league_text(sport, layout, variant), encoding="utf-8")
    if variant == "logo":
        (dest / "assets" / "league").mkdir(parents=True)
        shutil.copy(LOGO, dest / "assets" / "league" / "logo.svg")
    return dest


def copy_source(dest: Path) -> Path:
    """A copy of the repository to build in, without the data, tests and generated files."""
    def ignore(folder: str, names: list[str]) -> list[str]:
        skip = [n for n in names if n in NOT_COPIED and (Path(folder) == ROOT or n == "__pycache__")]
        if Path(folder) == ROOT / "_data":
            skip.append("computed")
        return skip
    shutil.copytree(ROOT, dest, ignore=ignore)
    return dest


def _run(cmd: list[str], **kw) -> None:
    done = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if done.returncode != 0:
        raise BuildFailed(f"{' '.join(cmd)}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")


def build_site(source: Path, out: Path, sport: str, layout: str, variant: str | None = None) -> Path:
    """Build one demo into out/<key>/ with baseurl /<key>. `source` is a copy from copy_source (rewritten)."""
    key = site_key(sport, layout, variant)
    with tempfile.TemporaryDirectory(prefix="sweep-root-") as tmp:
        root = demo_root(Path(tmp) / "root", sport, layout, variant)
        if variant == "logo":                                     # the file Jekyll publishes
            shutil.copytree(root / "assets" / "league", source / "assets" / "league", dirs_exist_ok=True)
        cmd = [sys.executable, str(ROOT / "scripts" / "build.py"), "--root", str(root), "--out", str(source),
               "--today", TODAY]
        if variant != "empty":                                    # --sport-preview forces the sample season
            cmd += ["--sport-preview", sport]
        _run(cmd)
        # the printable score sheets (their links on the Schedule page); it wipes the last site's first
        _run([sys.executable, str(ROOT / "scripts" / "make_sheets.py"), "--root", str(source)])
        overlay = Path(tmp) / "overlay.yml"
        overlay.write_text(f'url: ""\nbaseurl: "/{key}"\nlive_baseurl: ""\nlive_landing: true\n', encoding="utf-8")
        _run(["bundle", "exec", "jekyll", "build", "--config", f"_config.yml,{overlay}",
              "--destination", str(out / key)], cwd=source,
             env={**os.environ, "JEKYLL_ENV": "production", "BUNDLE_GEMFILE": str(ROOT / "Gemfile")})
    return out / key


# --- Serving -----------------------------------------------------------------------------------------------

class _Handler(http.server.SimpleHTTPRequestHandler):
    prefix = ""                       # the path the folder is mounted at ("" or "/repo")

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if self.prefix:
            if not (clean == self.prefix or clean.startswith(self.prefix + "/")):
                return str(Path(self.directory) / "__not_mounted__")
            clean = clean[len(self.prefix):] or "/"
        return super().translate_path(clean)

    def log_message(self, *args) -> None:
        pass


def serve(folder: Path, prefix: str = "") -> tuple[http.server.ThreadingHTTPServer, str]:
    """Serve `folder` under `prefix` on a free local port. Returns (server, origin); call server.shutdown()."""
    handler = type("Handler", (_Handler,), {"prefix": prefix.rstrip("/")})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(folder)))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


# --- The checks --------------------------------------------------------------------------------------------

_JS_COMMON = r"""
const sig = el => {
  const own = e => [...e.classList].filter(c => c.startsWith('st-'));
  const name = e => { const c = own(e); return e.tagName.toLowerCase() + (c.length ? '.' + c.slice(0, 2).join('.') : ''); };
  if (own(el).length) return name(el);
  for (let p = el.parentElement; p && p !== document.body; p = p.parentElement)
    if (own(p).length) return name(p) + ' ' + el.tagName.toLowerCase();
  return el.tagName.toLowerCase();
};
const shown = el => el.checkVisibility({visibilityProperty: true, opacityProperty: true});
const offPage = r => r.width <= 1 || r.height <= 1 || r.right + scrollX <= 0 || r.bottom + scrollY <= 0;
"""

JS_OVERFLOW = "() => {" + _JS_COMMON + r"""
  const vw = document.documentElement.clientWidth, sw = document.documentElement.scrollWidth;
  if (sw <= vw + 1) return null;
  const boxed = el => { for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement;
    p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') return true; return false; };
  const wide = [...document.body.querySelectorAll('*')].filter(e => shown(e) && e.getBoundingClientRect().right > vw + 1 && !boxed(e));
  const deepest = wide.filter(e => !wide.some(o => o !== e && e.contains(o)));
  deepest.sort((a, b) => b.getBoundingClientRect().right - a.getBoundingClientRect().right);
  return {sw, vw, names: [...new Set(deepest.map(sig))].slice(0, 3)};
}"""

JS_TARGETS = "() => {" + _JS_COMMON + r"""
  const inSentence = el => {          // WCAG 2.5.8's inline exception: a link among the words of a sentence
    if (el.tagName !== 'A' || getComputedStyle(el).display !== 'inline') return false;
    let block = el.parentElement;
    while (block && getComputedStyle(block).display === 'inline') block = block.parentElement;
    if (!block) return false;
    const rest = block.cloneNode(true);
    rest.querySelectorAll('a, button, summary').forEach(n => n.remove());
    return (rest.textContent.match(/\p{L}{2,}/gu) || []).length >= 2;
  };
  const out = [];
  for (const el of document.querySelectorAll('a[href], button, summary')) {
    if (!shown(el)) continue;
    const r = el.getBoundingClientRect();
    if (offPage(r)) continue;                         // e.g. the skip link until it has focus
    let w = r.width, h = r.height;
    for (const p of ['::before', '::after']) {        // a stretched link: the pseudo-element is the target too
      const s = getComputedStyle(el, p);
      if (s.content !== 'none' && s.position === 'absolute') {
        w = Math.max(w, parseFloat(s.width) || 0); h = Math.max(h, parseFloat(s.height) || 0);
      }
    }
    if ((w < 43.9 || h < 43.9) && !inSentence(el))
      out.push({sig: sig(el), w: Math.round(w), h: Math.round(h), text: el.textContent.trim().slice(0, 30)});
  }
  return out;
}"""

# Colours are read by painting them on a canvas: Chromium reports color-mix() results as oklab(...), which a
# parser of rgb() strings would skip (and then fall back to white: false failures).
JS_CONTRAST = "() => {" + _JS_COMMON + r"""
  const ctx = Object.assign(document.createElement('canvas'), {width: 1, height: 1})
    .getContext('2d', {willReadFrequently: true});
  const paint = (colour, alpha) => {
    ctx.fillStyle = '#010203'; ctx.fillStyle = colour;
    if (ctx.fillStyle === '#010203' && colour !== 'rgb(1, 2, 3)') return false;
    ctx.globalAlpha = alpha; ctx.fillRect(0, 0, 1, 1); ctx.globalAlpha = 1; return true;
  };
  const pixel = () => [...ctx.getImageData(0, 0, 1, 1).data].slice(0, 3);
  const alphaOf = colour => { ctx.clearRect(0, 0, 1, 1); if (!paint(colour, 1)) return null;
    return ctx.getImageData(0, 0, 1, 1).data[3] / 255; };
  const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const fails = [], unmeasured = new Set();
  for (const el of document.body.querySelectorAll('*')) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'OPTION'].includes(el.tagName)) continue;
    const text = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
    if (!text || !shown(el) || offPage(el.getBoundingClientRect())) continue;
    const s = getComputedStyle(el);
    const layers = [];
    let opacity = 1, image = false, opaque = false, unread = false;
    for (let p = el; p; p = p.parentElement) {
      const ps = getComputedStyle(p);
      opacity *= parseFloat(ps.opacity);
      if (opaque) continue;
      if (ps.backgroundImage !== 'none') { image = true; break; }
      const a = alphaOf(ps.backgroundColor);
      if (a === null) { unread = true; break; }
      if (a > 0) layers.push(ps.backgroundColor);
      opaque = a >= 0.999;
    }
    if (image || unread) { unmeasured.add(sig(el)); continue; }
    ctx.clearRect(0, 0, 1, 1); paint('#ffffff', 1);
    layers.reverse().forEach(c => paint(c, 1));
    const bg = pixel();
    if (!paint(el instanceof SVGElement ? s.fill : s.color, opacity)) { unmeasured.add(sig(el)); continue; }
    const fg = pixel();
    const [a, b] = [lum(fg), lum(bg)].sort((x, y) => y - x);
    const ratio = (a + 0.05) / (b + 0.05);
    const size = parseFloat(s.fontSize), large = size >= 24 || (size >= 18.66 && parseInt(s.fontWeight) >= 700);
    if (ratio < (large ? 3 : 4.5))
      fails.push({sig: sig(el), ratio: Math.round(ratio * 100) / 100, need: large ? 3 : 4.5,
                  fg: 'rgb(' + fg + ')', bg: 'rgb(' + bg + ')', text: text.slice(0, 30)});
  }
  return {fails, unmeasured: [...unmeasured]};
}"""

JS_FONTS = r"""() => {
  const faces = [...document.fonts], name = f => f.family.replace(/["']/g, '');
  const bad = faces.filter(f => f.status === 'error').map(f => name(f) + ' ' + f.weight);
  for (const el of [document.body, document.querySelector('h1, h2')]) {
    if (!el) continue;
    const family = getComputedStyle(el).fontFamily.split(',')[0].trim().replace(/["']/g, '');
    const own = faces.filter(f => name(f) === family);
    if (own.length && !own.some(f => f.status === 'loaded')) bad.push(family);
  }
  return [...new Set(bad)];
}"""

JS_TEXT = r"""() => {
  const t = document.querySelector('.st-theme-toggle');
  const toggle = !!t && t.checkVisibility({visibilityProperty: true});
  if (t) t.style.display = 'none';
  const text = document.body.innerText.replace(/\s+/g, ' ').trim();
  if (t) t.style.display = '';
  return {text, toggle};
}"""

JS_LOGO = "() => {" + _JS_COMMON + r"""
  const out = [], badges = [...document.querySelectorAll('.st-brand__badge')].filter(shown);   // some looks hide the footer's
  if (!badges.some(b => b.closest('.st-header'))) out.push('no badge showing in the header');
  for (const b of badges) {
    const i = b.querySelector('img'), B = b.getBoundingClientRect();
    if (!i) { out.push('no image in the badge'); continue; }
    if (!i.complete || !i.naturalWidth) { out.push('the logo did not load'); continue; }
    const r = i.getBoundingClientRect();
    if (r.width < 8 || r.left < B.left - 1 || r.right > B.right + 1 || r.top < B.top - 1 || r.bottom > B.bottom + 1)
      out.push(`logo ${Math.round(r.width)}x${Math.round(r.height)} does not fit the badge ${Math.round(B.width)}x${Math.round(B.height)}`);
    else if (B.right > document.documentElement.clientWidth + 1) out.push('the badge is off the page');
  }
  return out;
}"""


def load(page, url: str, ignore: tuple[str, ...] = ()) -> list[dict]:
    """Open `url`, wait for its fonts. Returns the requests and console findings; a finding with `broken` set
    means the page is missing a file or its CSS, so nothing else measured on it would mean anything. Requests to
    an address starting with one of `ignore` are not findings (the entry page's GitHub calls, failed on purpose)."""
    requests, console, ignored = [], [], []

    def on_console(msg):
        if msg.type == "error":
            console.append(msg.text)

    handlers = {
        "console": on_console,
        "pageerror": lambda e: console.append(str(e)),
        "requestfailed": lambda r: (ignored if r.url.startswith(ignore or "\0") else requests).append(
            (r.url, r.failure or "failed", r.resource_type)),
        "response": lambda r: r.status >= 400 and (ignored if r.url.startswith(ignore or "\0") else requests).append(
            (r.url, f"HTTP {r.status}", r.request.resource_type)),
    }
    for event, handler in handlers.items():
        page.on(event, handler)
    try:
        page.goto(url, wait_until="load")
        page.evaluate("() => document.fonts.ready.then(() => true)")
        unstyled = page.evaluate("() => [...document.querySelectorAll('link[rel=stylesheet]')]"
                                 ".filter(l => !l.sheet).map(l => l.href)")
    finally:
        for event, handler in handlers.items():
            page.remove_listener(event, handler)
    path = lambda u: re.sub(r"^https?://[^/]+", "", u)
    broken = bool(unstyled) or any(kind in ("stylesheet", "document") for _, _, kind in requests)
    failures = {u: "stylesheet did not load" for u in unstyled}
    failures.update({u: why for u, why, _ in requests})           # one finding for each address
    found = [{"check": "requests", "sig": path(u), "value": why, "broken": broken} for u, why in failures.items()]
    if requests or ignored:  # Chromium also logs each failed request to the console: one finding is enough
        console = [c for c in console if not c.startswith("Failed to load resource")]
    found += [{"check": "console", "sig": c[:120], "value": "error", "broken": broken} for c in console]
    return found


def check_page(page, url: str, checks: tuple[str, ...] = CHECKS[:-1], ready: str | None = None
               ) -> tuple[list[dict], list[str]]:
    """(findings, signatures of text whose contrast could not be measured) for one loaded page. `ready` (an entry
    page): a selector the page's script draws; GitHub's addresses are failed and not counted."""
    if ready:
        page.route(lambda u: u.startswith(GITHUB), lambda route: route.abort())
    found = load(page, url, ignore=GITHUB if ready else ())
    if ready and not any(f["broken"] for f in found):
        try:
            page.wait_for_selector(ready, timeout=15000)
        except Exception:                                             # noqa: BLE001
            found.append({"check": "console", "sig": "entry page", "value": f"never drew {ready}", "broken": True})
    if any(f["broken"] for f in found):
        for f in found:
            if f["check"] == "requests":
                f["value"] += " (the page is missing files: no other check was run)"
        return found, []            # reported whatever --checks says: a broken page must never pass
    found = [f for f in found if f["check"] in checks]
    unmeasured: list[str] = []
    if "overflow" in checks:
        o = page.evaluate(JS_OVERFLOW)
        if o:
            found.append({"check": "overflow", "sig": ", ".join(o["names"]) or "(unknown element)",
                          "value": f"page {o['sw']} px wide at {o['vw']}", "worst": -o["sw"]})
    if "targets" in checks:
        for t in page.evaluate(JS_TARGETS):
            found.append({"check": "targets", "sig": t["sig"], "value": f"{t['w']} × {t['h']} px (“{t['text']}”)",
                          "worst": min(t["w"], 44) * min(t["h"], 44)})
    if "contrast" in checks:
        c = page.evaluate(JS_CONTRAST)
        unmeasured = c["unmeasured"]
        for t in c["fails"]:
            found.append({"check": "contrast", "sig": t["sig"], "worst": t["ratio"],
                          "value": f"{t['ratio']}:1 (needs {t['need']}:1), {t['fg']} on {t['bg']} (“{t['text']}”)"})
    if "fonts" in checks:
        for f in page.evaluate(JS_FONTS):
            found.append({"check": "fonts", "sig": f, "value": "did not load"})
    if "logo" in checks:
        for message in page.evaluate(JS_LOGO):
            found.append({"check": "logo", "sig": ".st-brand__badge", "value": message})
    return found, unmeasured


# --- One site ----------------------------------------------------------------------------------------------

def discover(site: Path) -> dict[str, str]:
    """{page type: path under the site}, for the pages this site has. One game, player, team and past season:
    the biggest game and player pages (the fullest ones), a team with a forfeit if any (long notes)."""
    pages = {"home": ""}
    for name in ("schedule", "stats", "teams", "archive"):
        if (site / name / "index.html").is_file():
            pages[name] = f"{name}/"
    for kind, folder in (("game", "games"), ("player", "players"), ("team", "teams"), ("season", "archive")):
        files = sorted((site / folder).glob("*/index.html"))
        if not files:
            continue
        if kind in ("game", "player"):
            files.sort(key=lambda p: (-p.stat().st_size, str(p)))
        elif kind == "team":
            files.sort(key=lambda p: ("Forfeit" not in p.read_text(encoding="utf-8"), str(p)))
        pages[kind] = f"{folder}/{files[0].parent.name}/"
    if (site / "enter" / "index.html").is_file():
        data = site / "enter" / "data"
        if (data / "sheet.json").is_file():               # a sport with no sheet.yml draws nothing to check
            pages["enter"] = "enter/"
            season = json.loads((data / "season.json").read_text(encoding="utf-8"))
            used = set(season["files"]["games"]) | {d["id"] for d in season["files"]["drafts"]}
            games = [r["game_id"] for r in season["schedule"]
                     if r.get("teams_known", True) and r.get("status") != "cancelled"]
            if games:                                     # an empty sheet where there is one, else the first game
                pages["sheet"] = "enter/?game=" + next((g for g in games if g not in used), games[0])
    return pages


def check_site(browser, origin: str, base: str, job: dict, opts: dict) -> dict:
    """Every page of one site at every width and theme. `base` is the path the site is served at."""
    pages = discover(Path(job["dir"]))
    shots = Path(opts["out"]) / "shots"
    findings, unmeasured, loads = [], set(), 0
    key, variant = job["key"], job["variant"]
    checks = tuple(c for c in opts["checks"] if c != "logo" or variant == "logo")
    texts: dict[str, str] = {}

    def record(found, name, theme, width, shot):
        for f in found:
            findings.append({**f, "page": name, "theme": theme, "width": width, "shot": shot,
                             "sport": job["sport"], "layout": job["layout"], "variant": variant})

    def context(width, theme, js=True):
        ctx = browser.new_context(viewport={"width": width, "height": 844}, color_scheme=theme,
                                  reduced_motion="reduce", java_script_enabled=js)
        if js:
            ctx.add_init_script(f"try{{localStorage.setItem('st-theme','{theme}')}}catch(e){{}}")
        return ctx

    for width in opts["widths"]:
        for theme in opts["themes"]:
            ctx = context(width, theme)
            page = ctx.new_page()
            for name, path in pages.items():
                found, skipped = check_page(page, f"{origin}{base}/{path}", checks, ENTRY_READY.get(name))
                loads += 1
                unmeasured.update(skipped)
                if "jsoff" in opts["checks"] and opts["jsoff"] and name not in texts and name not in ENTRY_READY:
                    texts[name] = page.evaluate(JS_TEXT)["text"]
                shot = f"{key}-{name}-{theme}-{width}.png"
                planned = width == 390 and name in SHOT_PAGES
                wide = width == 360 and any(f["check"] == "overflow" for f in found)
                if opts["shots"] and (planned or wide or found):
                    page.screenshot(path=str(shots / shot), full_page=True)
                record(found, name, theme, width, shot if opts["shots"] else "")
            ctx.close()
    if texts:
        width, theme = max(opts["widths"]), opts["themes"][0]
        ctx = context(width, theme, js=False)
        page = ctx.new_page()
        for name, path in pages.items():
            if name in ENTRY_READY:
                continue
            load(page, f"{origin}{base}/{path}")
            loads += 1
            off = page.evaluate(JS_TEXT)
            found = []
            if off["toggle"]:
                found.append({"check": "jsoff", "sig": "button.st-theme-toggle", "value": "shows without JavaScript"})
            if off["text"] != texts[name]:
                a, b = texts[name], off["text"]
                at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                found.append({"check": "jsoff", "sig": "page text", "value":
                              f"differs: with JS “{a[at:at + 40]}”, without “{b[at:at + 40]}”"})
            record(found, name, theme, width, "")
        ctx.close()
    return {"key": key, "findings": findings, "unmeasured": sorted(unmeasured), "loads": loads,
            "pages": list(pages)}


# --- Workers (one process each: its own repository copy, server and browser) --------------------------------

_worker: dict = {}


def _start_worker(opts: dict) -> None:
    from playwright.sync_api import sync_playwright
    _worker["opts"] = opts
    pw = sync_playwright().start()
    _worker["browser"] = pw.chromium.launch()
    _worker["server"], _worker["origin"] = serve(Path(opts["serve_dir"]), opts["prefix"])
    atexit.register(pw.stop)


def _do_job(job: dict) -> dict:
    opts = _worker["opts"]
    if job["build"]:
        source = Path(opts["work"]) / f"src-{os.getpid()}"
        if not source.exists():
            copy_source(source)
        if (source / "assets" / "league").exists():
            shutil.rmtree(source / "assets" / "league")
        build_site(source, Path(opts["serve_dir"]), job["sport"], job["layout"], job["variant"])
    return check_site(_worker["browser"], _worker["origin"], job["base"], job, opts)


# --- The report --------------------------------------------------------------------------------------------

def _cells(found: list[dict]) -> str:
    """'basketball, curling × classic (light/dark, 360/390)', one part for each distinct group."""
    where: dict[tuple, set] = {}
    for f in found:
        where.setdefault((f["sport"], f["layout"], f["variant"] or ""), set()).add((f["theme"], f["width"]))
    by_shape: dict[tuple, dict[str, set]] = {}
    for (sport, layout, variant), seen in where.items():
        shape = (tuple(t for t in THEMES if any(x == t for x, _ in seen)),
                 tuple(sorted({w for _, w in seen})), variant)
        by_shape.setdefault(shape, {}).setdefault(sport, set()).add(layout)
    parts = []
    for (themes, widths, variant), sports in sorted(by_shape.items()):
        grouped: dict[tuple, list[str]] = {}
        for sport, layouts in sorted(sports.items()):
            grouped.setdefault(tuple(sorted(layouts)), []).append(sport)
        for layouts, names in grouped.items():
            extra = f", {VARIANT_NAMES[variant].lower()}" if variant else ""
            parts.append(f"{', '.join(names)} × {', '.join(layouts)} "
                         f"({'/'.join(themes)}, {'/'.join(map(str, widths))}{extra})")
    return "; ".join(parts)


def group_findings(findings: list[dict]) -> list[tuple[tuple[str, str], list[dict]]]:
    """[((check, signature), its findings)]: one cause is one line, numbered in this order."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for f in findings:
        groups.setdefault((f["check"], f["sig"]), []).append(f)
    return sorted(groups.items(), key=lambda g: (CHECKS.index(g[0][0]), -len(g[1]), g[0][1]))


def _md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def report_text(findings: list[dict], jobs: list[dict], opts: dict, unmeasured: set[str], stats: dict) -> str:
    groups = group_findings(findings)
    number = {key: i for i, (key, _) in enumerate(groups, 1)}

    def verdict(match) -> str:
        nums = sorted({number[(f["check"], f["sig"])] for f in findings if match(f)})
        return ", ".join(map(str, nums)) or "pass"

    matrix = [j for j in jobs if not j["variant"]]
    extras = [j for j in jobs if j["variant"]]
    columns = [(t, w) for t in opts["themes"] for w in opts["widths"]]
    total = len(matrix) * len(columns)
    passed = sum(verdict(lambda f: (f["sport"], f["layout"], f["variant"], f["theme"], f["width"])
                         == (j["sport"], j["layout"], None, t, w)) == "pass" for j in matrix for t, w in columns)
    lines = [
        "# Layout sweep",
        "",
        "Generated by `scripts/sweep_layouts.py` (docs/stage-6-spec.md, section 4). Don't edit it by hand, except to",
        "add notes under “Seen by eye” at the end. Running the sweep again replaces the file.",
        "",
        f"- Date: {stats['date']} (UTC). Commit: `{stats['commit']}`.",
        f"- Command: `{stats['command']}`",
        f"- {len(jobs)} sites, {stats['loads']} page loads, {stats['minutes']:.1f} minutes.",
        f"- Matrix: **{passed} of {total} cells pass.** {len(groups)} problem(s).",
        "- Screenshot names are files in the run's `--out` folder, under `shots/`; contact sheets are in `sheets/`.",
        "",
        "## Matrix",
        "",
        "A cell is `pass` or the numbers of its problems (below)." +
        (" The JavaScript-off check is counted in the first theme's widest column." if opts["jsoff"] else ""),
        "",
        "| Sport × layout | " + " | ".join(f"{t} {w}" for t, w in columns) + " |",
        "|---|" + "---|" * len(columns),
    ]
    for j in matrix:
        row = [verdict(lambda f: (f["sport"], f["layout"], f["variant"], f["theme"], f["width"])
                       == (j["sport"], j["layout"], None, t, w)) for t, w in columns]
        lines.append(f"| {j['sport']} × {j['layout']} | " + " | ".join(row) + " |")
    if extras:
        variants = [v for v in VARIANTS if any(j["variant"] == v for j in extras)]
        lines += ["", f"## Extras ({extras[0]['sport']})", "",
                  f"League colour `{COLOUR}` / `{COLOUR_DARK}`; a made-up logo (tests/fixtures/logo/); the real season "
                  "with nothing in it; a long league name.", "",
                  "| Layout | " + " | ".join(VARIANT_NAMES[v] for v in variants) + " |",
                  "|---|" + "---|" * len(variants)]
        for layout in dict.fromkeys(j["layout"] for j in extras):
            row = [verdict(lambda f: f["layout"] == layout and f["variant"] == v) for v in variants]
            lines.append(f"| {layout} | " + " | ".join(row) + " |")
    lines += ["", "## Problems", ""]
    if not groups:
        lines += ["None found.", ""]
    for (check, sig), found in groups:
        worst = min(found, key=lambda f: f.get("worst", 0))
        pages = [p for p in PAGE_ORDER if any(f["page"] == p for f in found)]
        lines += [f"### {number[(check, sig)]}. {CHECK_NAMES[check]}: `{_md(sig)}`", "",
                  f"- Measured (worst): {_md(worst['value'])}",
                  f"- Pages: {', '.join(pages)}",
                  f"- Cells: {_cells(found)}"]
        if worst["shot"]:
            lines.append(f"- Screenshot: `{worst['shot']}`")
        lines.append("")
    lines += ["## Contrast not measured", "",
              "Text over a background image or gradient; look at these by eye.", "",
              (", ".join(f"`{s}`" for s in sorted(unmeasured)) if unmeasured else "None."), "",
              "## Seen by eye", "",
              "_Not filled in yet. Open each sheet in `sheets/`, compare each column with the layout's section of",
              "docs/design.md “Parts by layout”, and list anything broken or unlike it: sport, layout, theme, page,",
              "screenshot file._", ""]
    return "\n".join(lines)


def contact_sheets(out: Path, jobs: list[dict], themes: list[str]) -> list[Path]:
    """One picture per page type and theme: sports (or extras) down, layouts across. The top of each page."""
    from playwright.sync_api import sync_playwright
    folder = out / "sheets"
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 400, "height": 300})
        for group, subset in (("", [j for j in jobs if not j["variant"]]), ("extras-", [j for j in jobs if j["variant"]])):
            rows = list(dict.fromkeys(j["variant"] or j["sport"] for j in subset))
            layouts = list(dict.fromkeys(j["layout"] for j in subset))
            by_cell = {(j["variant"] or j["sport"], j["layout"]): j["key"] for j in subset}
            for name in SHOT_PAGES:
                for theme in themes:
                    cells, any_shot = [], False
                    for row in rows:
                        for layout in layouts:
                            shot = out / "shots" / f"{by_cell.get((row, layout))}-{name}-{theme}-390.png"
                            any_shot |= shot.is_file()
                            image = f'<img src="{shot.as_uri()}">' if shot.is_file() else "<div>no page</div>"
                            cells.append(f"<figure><figcaption>{html.escape(row)} × {html.escape(layout)}"
                                         f"</figcaption><div class=c>{image}</div></figure>")
                    if not any_shot:
                        continue
                    source = folder / "_sheet.html"
                    source.write_text(
                        "<!doctype html><meta charset=utf-8><style>body{margin:8px;font:14px sans-serif;background:#888;"
                        f"display:grid;gap:8px;grid-template-columns:repeat({len(layouts)},260px);width:max-content}}"
                        "figure{margin:0}figcaption{background:#fff;padding:2px}.c{height:680px;overflow:hidden}"
                        "img{width:260px;display:block}</style>" + "".join(cells), encoding="utf-8")
                    page.goto(source.as_uri(), wait_until="load")
                    target = folder / f"{group}{name}-{theme}.png"
                    page.screenshot(path=str(target), full_page=True)
                    source.unlink()
                    made.append(target)
        browser.close()
    return made


# --- The run -----------------------------------------------------------------------------------------------

def built_jobs(folder: Path) -> tuple[list[dict], str]:
    """The demo sites already in `folder` (the deploy's _site/), and the path the folder is mounted at."""
    jobs, prefixes = [], set()
    for child in sorted(p for p in folder.iterdir() if (p / "index.html").is_file()):
        text = (child / "index.html").read_text(encoding="utf-8")
        href = re.search(r'href="([^"]*)/assets/css/tokens\.css"', text)
        layout = re.search(r'data-layout="([\w-]+)"', text)
        if not (child.name in (*demo_sports(ROOT / "sports"), "preview") and href and layout):
            continue
        if not href.group(1).endswith("/" + child.name):
            raise BuildFailed(f"{child}: its stylesheet is at {href.group(1)!r}, which does not end in /{child.name}")
        prefixes.add(href.group(1)[:-len(child.name) - 1])
        jobs.append({"key": child.name, "sport": child.name, "layout": layout.group(1), "variant": None,
                     "build": False, "dir": str(child), "base": href.group(1)})
    if not jobs:
        return [], ""
    if len(prefixes) != 1:
        raise BuildFailed(f"the sites in {folder} are built for different base paths: {sorted(prefixes)}")
    return jobs, prefixes.pop()


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    every_sport, every_layout = demo_sports(ROOT / "sports"), layout_ids()

    def among(choices, cast=str):
        def read(value: str):
            picked = [cast(v.strip()) for v in value.split(",") if v.strip()]
            unknown = [p for p in picked if p not in choices]
            if unknown or not picked:
                raise argparse.ArgumentTypeError(f"choose from {', '.join(map(str, choices))}")
            return list(dict.fromkeys(picked))
        return read

    p = argparse.ArgumentParser(prog="sweep_layouts.py", description="Check every sport in every layout.")
    p.add_argument("--sports", type=among(every_sport), default=every_sport)
    p.add_argument("--layouts", type=among(every_layout), default=every_layout)
    p.add_argument("--themes", type=among(THEMES), default=list(THEMES))
    p.add_argument("--widths", type=among(WIDTHS, int), default=list(WIDTHS))
    p.add_argument("--checks", type=among(CHECKS), default=list(CHECKS))
    p.add_argument("--extras", action="store_true", help="also: league colour, logo, empty season, long name, JS off")
    p.add_argument("--extras-sport", choices=every_sport, default="basketball", help="the sport the extras use")
    p.add_argument("--built", type=Path, metavar="DIR", help="check the demos already built in DIR (no building)")
    p.add_argument("--out", type=Path, help="screenshots and contact sheets (default: a new temporary folder)")
    p.add_argument("--report", type=Path, help="where to write the report")
    p.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1), help="sites in parallel")
    p.add_argument("--strict", action="store_true", help="exit 1 if anything is found")
    args = p.parse_args(argv)
    args.full = (not args.built and args.sports == every_sport and args.layouts == every_layout
                 and args.themes == list(THEMES) and args.widths == list(WIDTHS) and args.checks == list(CHECKS))
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="sweep-work-") as work:
        try:
            if args.built:
                serve_dir = args.built.resolve()
                jobs, prefix = built_jobs(serve_dir)
                if not jobs:                          # a league with sport_previews and preview off
                    print(f"sweep_layouts.py: no demo sites in {serve_dir}; nothing to check.")
                    return 0
            else:
                serve_dir, prefix = Path(work) / "sites", ""
                serve_dir.mkdir()
                cells = [(s, l, None) for s in args.sports for l in args.layouts]
                if args.extras:
                    cells += [(args.extras_sport, l, v) for v in VARIANTS for l in args.layouts]
                jobs = [{"key": site_key(*c), "sport": c[0], "layout": c[1], "variant": c[2], "build": True,
                         "dir": str(serve_dir / site_key(*c)), "base": "/" + site_key(*c)} for c in cells]
        except BuildFailed as exc:
            print(f"sweep_layouts.py: {exc}", file=sys.stderr)
            return 2
        shots = not args.built
        out = (args.out or Path(tempfile.mkdtemp(prefix="sweep-"))).resolve()
        (out / "shots").mkdir(parents=True, exist_ok=True)
        checks = args.checks
        opts = {"widths": args.widths, "themes": args.themes, "checks": checks, "out": str(out), "shots": shots,
                "work": work, "serve_dir": str(serve_dir), "prefix": prefix,
                "jsoff": args.extras and "jsoff" in checks}
        results, errors = {}, []
        with ProcessPoolExecutor(max(1, args.jobs), initializer=_start_worker, initargs=(opts,)) as pool:
            futures = {pool.submit(_do_job, j): j for j in jobs}
            for n, future in enumerate(as_completed(futures), 1):
                key = futures[future]["key"]
                try:
                    results[key] = future.result()
                    print(f"[{n}/{len(jobs)}] {key}: {len(results[key]['findings'])} finding(s)", flush=True)
                except Exception as exc:                          # one site failing must not lose the rest
                    errors.append(f"{key}: {exc}")
                    print(f"[{n}/{len(jobs)}] {key}: FAILED\n{exc}", file=sys.stderr, flush=True)
    if errors:
        print(f"sweep_layouts.py: {len(errors)} site(s) could not be checked; no report written.", file=sys.stderr)
        return 2
    findings = [f for j in jobs for f in results[j["key"]]["findings"]]
    unmeasured = {s for r in results.values() for s in r["unmeasured"]}
    loads = sum(r["loads"] for r in results.values())
    if shots:
        contact_sheets(out, jobs, args.themes)
    groups = group_findings(findings)
    for (check, sig), found in groups:
        print(f"{CHECK_NAMES[check]}: {sig}: {found[0]['value']} [{_cells(found)}]")
    report = args.report or (None if args.built else REPORT if args.full else out / "layouts.md")
    if report:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True).stdout.strip() or "unknown"
        given = " ".join(sys.argv[1:] if argv is None else argv)
        given = re.sub(r"(--(?:out|report|built)[= ])\S+", r"\1<path>", given)      # no local paths in a committed file
        command = f"python scripts/sweep_layouts.py {given}"
        stats = {"date": datetime.datetime.now(datetime.timezone.utc).date().isoformat(), "commit": commit,
                 "command": command.strip(), "loads": loads, "minutes": (time.monotonic() - started) / 60}
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(report_text(findings, jobs, opts, unmeasured, stats), encoding="utf-8")
        print(f"Report: {report}")
    print(f"{len(jobs)} sites, {loads} page loads, {len(groups)} problem(s), "
          f"{(time.monotonic() - started) / 60:.1f} minutes." + (f" Screenshots: {out}" if shots else ""))
    return 1 if findings and (args.built or args.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
