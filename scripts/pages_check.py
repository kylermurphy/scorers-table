#!/usr/bin/env python3
"""Is GitHub Pages switched on for this repository? (.github/workflows/build.yml, before "Set up Pages")

A fresh copy of the template runs its first build before anyone could switch Pages on; "Set up Pages" would fail it
and mail the owner. This asks GitHub first (GITHUB_REPOSITORY, GITHUB_TOKEN with `pages: read`).

    python scripts/pages_check.py [--quiet]

Writes `enabled=true|false` and `url=...` to $GITHUB_OUTPUT. When Pages is off it also prints a notice and writes
the next step to the run's summary; the exit code is 0 either way. An answer that cannot be read counts as on, so
"Set up Pages" reports the problem as usual.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

NEXT = ("Step 1 of 5 done: your copy exists. Next: Settings > Pages > Source: GitHub Actions, then Actions > Build and "
        "deploy > Run workflow.")


def ask(repo: str, token: str, api: str = "https://api.github.com", opener=urllib.request.urlopen) -> tuple[bool, str]:
    """(is Pages on for GitHub Actions, the site's address or "")."""
    request = urllib.request.Request(f"{api}/repos/{repo}/pages",
                                     headers={"Accept": "application/vnd.github+json",
                                              **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with opener(request, timeout=30) as response:
            found = json.load(response)
    except urllib.error.HTTPError as exc:
        return exc.code != 404, ""
    except (OSError, ValueError):
        return True, ""
    if not isinstance(found, dict):
        return True, ""
    return found.get("build_type") != "legacy", str(found.get("html_url") or "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Is GitHub Pages on?")
    parser.add_argument("--quiet", action="store_true", help="outputs only: no notice, no summary")
    args = parser.parse_args(argv)
    on, url = ask(os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_TOKEN", ""),
                  os.environ.get("GITHUB_API_URL") or "https://api.github.com")
    print(f"enabled={'true' if on else 'false'}\nurl={url}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"enabled={'true' if on else 'false'}\nurl={url}\n")
    if not on and not args.quiet:
        print(f"::notice title=GitHub Pages is not on yet::{NEXT}")
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                f.write(f"## Not published yet\n\n{NEXT}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
