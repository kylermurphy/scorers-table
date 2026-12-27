#!/usr/bin/env python3
"""The visual check of the printed sheets (docs/score-sheets-spec.md, 5.2): a stage-end tool, not CI.

For each sport (default: every sport with a demo), builds its made-up demo league the way the golden files do, makes
its sheets, and renders the blank and the first game day's first game on Letter and A4 to PNG, plus a contact sheet:

    python scripts/render_sheets.py                         # every demo sport, into a new folder under /tmp
    python scripts/render_sheets.py hockey --out /tmp/ho --dpi 100

Renders with pdftoppm (poppler) when it is installed, else pypdfium2; the contact sheet needs pillow (reportlab
brings it). Read the pages at full size against the sport's README ("The boxes") and the entry page. The PNGs an
earlier run left in --out are removed first.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TODAY = "2026-11-20"


def demo_sports() -> list[str]:
    from scripts.core.sports import SPORTS_ROOT, discover_sports, load_sport
    out = []
    for sport_id in discover_sports(SPORTS_ROOT):
        sport, _ = load_sport(sport_id, SPORTS_ROOT, with_sample=True)
        if sport is not None and sport.spec.get("demo", True) and (sport.folder / "sample.py").is_file():
            out.append(sport_id)
    return out


def render(pdf: Path, stem: Path, dpi: int, pages: int) -> list[Path]:
    if shutil.which("pdftoppm"):
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-f", "1", "-l", str(pages), str(pdf), str(stem)],
                       check=True)
        return sorted(stem.parent.glob(stem.name + "-*.png"))
    import pypdfium2 as pdfium                                   # noqa: PLC0415 - only when there is no poppler
    doc = pdfium.PdfDocument(str(pdf))
    out = []
    for i in range(min(pages, len(doc))):
        path = stem.parent / f"{stem.name}-{i + 1}.png"
        doc[i].render(scale=dpi / 72).to_pil().save(path)
        out.append(path)
    return out


def clear(out: Path) -> None:
    """Remove the PNGs an earlier run left in `out` (a page that is no longer made must not look current)."""
    for old in out.glob("*.png"):
        old.unlink()


def contact(images: list[Path], path: Path) -> None:
    from PIL import Image
    thumbs = []
    for image in images:
        with Image.open(image) as im:
            im.thumbnail((400, 400))
            thumbs.append(im.copy())
    cols = 4
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 410, rows * 410), "white")
    for i, im in enumerate(thumbs):
        sheet.paste(im, ((i % cols) * 410 + 5, (i // cols) * 410 + 5))
    sheet.save(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="render_sheets.py", description="Render the printed sheets to PNG.")
    parser.add_argument("sports", nargs="*", help="sport ids (default: every sport with a demo)")
    parser.add_argument("--out", type=Path, help="where the PNGs go (default: a new folder under /tmp)")
    parser.add_argument("--dpi", type=int, default=150)
    args = parser.parse_args(argv)
    from scripts import build, make_sheets
    from tests.test_golden import sample_root
    out = (args.out or Path(tempfile.mkdtemp(prefix="sheets-"))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    clear(out)
    images: list[Path] = []
    with tempfile.TemporaryDirectory() as tmp:
        for sport_id in args.sports or demo_sports():
            root = sample_root(Path(tmp) / "roots", sport_id)
            site = Path(tmp) / f"{sport_id}-site"
            if build.main(["--root", str(root), "--sample", "--today", TODAY, "--out", str(site)]) != 0:
                return 1
            plan_file = site / "_data" / "computed" / "print.json"
            plan = json.loads(plan_file.read_text(encoding="utf-8"))
            pages = plan["sheet"]["print"]["pages"] + 2                 # and any page too many, to see it
            for paper in ("letter", "a4"):
                one = Path(tmp) / f"{sport_id}-{paper}.json"
                one.write_text(json.dumps({**plan, "paper": paper, "days": plan["days"][:1]}), encoding="utf-8")
                folder = Path(tmp) / f"{sport_id}-{paper}"
                if make_sheets.main(["--root", str(site), "--plan", str(one), "--out", str(folder)]) != 0:
                    return 1
                images += render(folder / "blank.pdf", out / f"{sport_id}-{paper}-blank", args.dpi, pages)
                if plan["days"]:
                    day = plan["days"][0]
                    images += render(folder / day["file"], out / f"{sport_id}-{paper}-game", args.dpi, pages)
    contact(images, out / "contact-sheet.png")
    print(f"{len(images)} pages in {out} (contact sheet: {out / 'contact-sheet.png'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
