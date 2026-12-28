"""The printable score sheets (docs/score-sheets-spec.md): a PDF per sport, drawn from its `sheet.yml`.

    plan.py     what to print (no reportlab): the `_data/computed/print.json` that build.py writes, and the fingerprint
    style.py    the one style table: sizes in points, the greys, the fonts
    layout.py   the engine: a planned sheet + one game -> pages of placed boxes and drawing items (the geometry)
    draw.py     reportlab: draws what layout.py placed, and nothing else

`scripts/make_sheets.py` is the command. Only layout.py (for text widths) and draw.py import reportlab, so the build
(plan.py) runs without it. The engine never tests the sport id: sports supply data (`print:` keys), not code.
"""
