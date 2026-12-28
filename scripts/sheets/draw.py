"""reportlab: draws what layout.py placed, and nothing else (docs/score-sheets-spec.md, 2.2).

    draw(layouts, path, paper, title) -> None        one PDF: each layout's pages in turn (a game day, or the blank)

The sheet area is centred on the paper (Letter or A4), so both papers have the same layout. The file is the same
bytes on every run: reportlab's invariant mode (no creation date, a fixed document id), the fonts embedded as subsets,
and the first font of every page set to an embedded one (reportlab would otherwise name Helvetica on each page).
"""
from __future__ import annotations

from pathlib import Path

from reportlab.pdfgen import canvas

from scripts.sheets import style as S
from scripts.sheets.layout import Layout, register_fonts

CREATOR = "scorers-table (scripts/make_sheets.py)"


def paper_size(paper: str, orient: str) -> tuple[float, float]:
    w, h = S.PAPERS[paper]
    return (w, h) if orient == "portrait" else (h, w)


def draw(layouts: list[Layout], path: Path, paper: str, title: str) -> None:
    register_fonts()
    first = layouts[0]
    pw, ph = paper_size(paper, first.orient)
    c = canvas.Canvas(str(path), pagesize=(pw, ph), invariant=1, pageCompression=1,
                      initialFontName="Body", initialFontSize=9)
    c.setTitle(title)
    c.setAuthor("")
    c.setCreator(CREATOR)
    c.setProducer(CREATOR)
    c.setSubject("")
    for lay in layouts:
        pw, ph = paper_size(paper, lay.orient)
        c.setPageSize((pw, ph))
        ox, oy = (pw - lay.size[0]) / 2, (ph - lay.size[1]) / 2
        for page in lay.pages:
            _page(c, page.items, ox, oy, ph)
            c.showPage()
    c.save()


def _page(c: canvas.Canvas, items: list[dict], ox: float, oy: float, ph: float) -> None:
    def X(x: float) -> float:
        return ox + x

    def Y(y: float) -> float:
        return ph - (oy + y)

    c.setStrokeGray(S.INK)
    for item in items:
        t = item["t"]
        if t == "rect":
            x, y, w, h = item["r"]
            fill = item.get("fill")
            if fill is not None:
                c.setFillGray(fill)
            c.setLineWidth(item["lw"])
            c.rect(X(x), Y(y + h), w, h, stroke=1 if item.get("stroke", True) else 0, fill=1 if fill is not None else 0)
        elif t == "square":
            x, y, w, h = item["r"]
            c.setFillGray(S.INK)
            c.rect(X(x), Y(y + h), w, h, stroke=0, fill=1)
        elif t == "line":
            x1, y1, x2, y2 = item["p"]
            c.setLineWidth(item["lw"])
            c.line(X(x1), Y(y1), X(x2), Y(y2))
        elif t == "circle":
            cx, cy, r = item["c"]
            c.setLineWidth(item["lw"])
            c.circle(X(cx), Y(cy), r, stroke=1, fill=0)
        elif t == "text":
            c.setFont(item["font"], item["size"])
            c.setFillGray(item["grey"])
            x, y, s = X(item["x"]), Y(item["y"]), item["s"]
            if item["anchor"] == "c":
                c.drawCentredString(x, y, s)
            elif item["anchor"] == "r":
                c.drawRightString(x, y, s)
            else:
                c.drawString(x, y, s)
        else:
            raise ValueError(f"no drawing for {t!r}")
