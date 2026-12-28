"""The printed sheet's one style table (docs/score-sheets-spec.md, 2.1 and 2.4): every size in points, the greys and
the fonts. layout.py and draw.py read only this; a test checks the handwriting minimums against it.

Black only: lines in black at two weights, labels in dark grey (80 % black), headings on a light grey (10 %). These
few print colours live here, not in page CSS (the PDF has no CSS).
"""
from __future__ import annotations

from pathlib import Path

MM = 72 / 25.4

# ---- paper: the layout is drawn once inside the area Letter and A4 share, and centred on the paper chosen
PAPERS = {"letter": (612.0, 792.0), "a4": (round(210 * MM, 2), round(297 * MM, 2))}
SHEET = (round(210 * MM, 2), round(279 * MM, 2))         # the area both papers share (portrait)
MARGIN = round(12 * MM, 2)                                # from the sheet area's edge to the content
CORNER = 12.0                                             # the black corner squares (for a later photo reader)
CORNER_INSET = 16.0                                       # from the sheet area's edge

# ---- grey levels (0 black, 1 white)
INK = 0.0                    # lines, numbers
LABEL = 0.2                  # labels (#333, 80 % black)
FILL = 0.9                   # heading bars (10 %)
FAINT = 0.55                 # printed hints inside a box (the colon of a time)

# ---- line weights
HEAVY = 0.9                  # a table's outline, a box's outline
LIGHT = 0.4                  # lines inside a table

# ---- fonts: name -> file (scripts/sheets/fonts/, SIL OFL 1.1)
FONT_DIR = Path(__file__).resolve().parent / "fonts"
FONTS = {
    "Body": "Barlow-Regular.ttf",                   # text
    "BodySemi": "Barlow-SemiBold.ttf",              # printed names
    "CondSemi": "BarlowCondensed-SemiBold.ttf",     # labels, column headings
    "Cond": "BarlowCondensed-Bold.ttf",             # the league name, section headings, numbers
}

# ---- type sizes
NAME_SIZE = 17.0             # the league name in the header ...
NAME_MIN = 9.0               # ... shrunk to no less than this for a long one
TITLE_SIZE = 9.5             # the form title under it
BADGE = 34.0                 # the code badge's ring (diameter)
HEADING_SIZE = 8.5           # a section's heading
COLHEAD_SIZE = 7.0           # a column heading
COLHEAD_MIN = 5.0
SMALL = 6.0                  # the tiny label in a header box, the footer
VALUE_SIZE = 9.0             # a printed value (date, team, a pre-printed name)
VALUE_MIN = 6.0
HOWTO_SIZE = 7.0
TOTAL_SIZE = 6.5             # the printed totals of a running score
WRITE_SIZE = 12.0            # the size handwriting is sized for: a box holds `size` characters at this size

# ---- sizes of the things a pen goes in (the handwriting minimums: a test holds these)
ROW_H = 15.0                 # a table row (at least 15 pt, about 5 mm)
MIN_ROW_H = 15.0
MIN_DIGIT_W = 11.0           # a box for one digit at least this wide
TICK = 9.5                   # a tick box
MIN_TICK = 9.0
CELL = 9.5                   # a tally square, a free-throw circle
CELL_GAP = 2.0
PAD = 3.0                    # inside a cell, each side
TEXT_SIZE_DEFAULT = 12       # a name or text box with no `size`

# ---- spacing
HEAD_H = 12.0                # a section's heading bar
COLHEAD_H = 11.0             # a table's row of column headings
GAP = 7.0                    # between sections in a column
COL_GAP = 12.0               # between the left and right areas, and between two teams' tables side by side
TEAM_COL = 104.0             # the team column of a record or a run of boxes
NUM_COL = 16.0               # the row numbers before a numbered table (print.numbered)
FIELD_GAP = 14.0             # between fields on one line
HEADER_GAP = 8.0             # under the header
FOOTER_H = 10.0              # the footer line at the bottom
HOWTO_LINE = 9.0             # a how-to line's height
NOTE_LINE = 22.0             # a ruled line of print.notes

# ---- longest texts the fit test prints (what the checks allow)
LONGEST_TEAM = 30
LONGEST_LEAGUE = 40
LONGEST_VENUE = 40
LONGEST_PLAYER = 14          # "First L." with a long first name
