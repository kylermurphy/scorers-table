"""The top of a game file (everything but `sheet:`), checked by one pure function (docs/stage-7-spec.md, 3.1).

    check_envelope(raw, stem=..., folder="games", rows=..., rejected=(), photo_exists=None) -> (Envelope, problems)

The loader checks every `games/<id>.yml` with it; the entry page runs the same checks in JavaScript
(`assets/js/entry/core.js`, `checkEnvelope`), and both are held to the shared fixtures in `tests/fixtures/envelope/`.
It reads no file: the schedule rows come in as `rows` ({game id: row}, each row with game_id, home, away, type,
`cancelled` and `teams_known`), and `photo_exists(path)` says whether a photo is in the season folder (None: do not
look, as on the entry page, which knows no photos).

`folder` is where the file sits: `games` (finished: `status: final`, `checked_by` required, `review` left in is a
warning) or `drafts` (`status: draft`, `checked_by` optional, `review` expected, a missing `sheet` a warning). The
build never opens `drafts/`; the entry page checks a draft as a draft, and the same file as a finished one before it
offers a final save. Problems have no file; the caller adds it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any, Callable, Container, Mapping

from scripts.core.fmt import is_first_last
from scripts.core.model import Problem
from scripts.core.problems import Checker, join_path, suggest

ENVELOPE_KEYS = ("game_id", "status", "home", "away", "checked_by", "scorekeeper", "notes", "review", "photo",
                 "forfeit", "sheet")
REQUIRED = {"games": ("game_id", "status", "home", "away", "checked_by"), "drafts": ("game_id", "status", "home", "away")}
FOLDERS = tuple(REQUIRED)
PHOTO_SUFFIXES = (".jpg", ".jpeg", ".png", ".pdf")


@dataclass
class Envelope:
    """What the top of a game file says, as far as it could be read. `row` is the schedule row the file name
    names (None when there is none); `sheet` is the `sheet:` block when the sport should check it (a mapping, and
    the game is not a forfeit)."""
    row: Any = None
    checked_by: str | None = None
    scorekeeper: str | None = None
    notes: list[str] = field(default_factory=list)
    photo: str | None = None
    forfeit: str | None = None
    sheet: dict | None = None
    readable: bool = False          # the file is a mapping (False: empty, or not 'key: value' lines)


def check_envelope(raw: Any, *, stem: str, folder: str = "games", rows: Mapping[str, Any],
                   rejected: Container[str] = (), photo_exists: Callable[[str], bool] | None = None
                   ) -> tuple[Envelope, list[Problem]]:
    """Check everything in a game file but its sheet. `stem` is the file name without `.yml`."""
    if folder not in FOLDERS:
        raise ValueError(f"folder must be one of {FOLDERS}, not {folder!r}")
    c = Checker("")
    env = Envelope()
    if raw is None:
        c.error("", "This file is empty. A game file starts with game_id, status, home, away and checked_by.")
        return env, c.problems
    if c.mapping(raw, "", allowed=ENVELOPE_KEYS, required=REQUIRED[folder]) is None:
        return env, c.problems
    env.readable = True
    env.row = _row(c, raw, stem, rows, rejected)
    _status(c, raw, folder)
    _sides(c, raw, env.row)
    env.checked_by = _name_field(c, raw, "checked_by")
    env.scorekeeper = _name_field(c, raw, "scorekeeper")
    env.notes = _notes(c, raw)
    _review(c, raw, folder)
    env.photo = _photo(c, raw, stem, photo_exists)
    env.forfeit = _forfeit(c, raw, env.row)
    env.sheet = _sheet(c, raw, folder)
    return env, c.problems


def _row(c: Checker, raw: dict, stem: str, rows: Mapping[str, Any], rejected: Container[str]) -> Any:
    gid = c.ident(raw["game_id"], "game_id") if "game_id" in raw else None
    if gid is not None and gid != stem:
        c.error("game_id", f"{gid!r} does not match the file name {stem}.yml. Name the file after the game_id.")
    row = rows.get(stem)             # the file name is the game's identity; game_id must agree with it
    if row is None and stem in rejected:
        c.error("game_id", f"{stem!r} is on a row of schedule.csv that has a problem (see schedule.csv). Fix that "
                           "row; this file is checked again once it is.")
    elif row is None and gid is not None:
        hint = suggest(stem, rows)
        c.error("game_id", f"{stem!r} is not a game in schedule.csv." + (f" Did you mean {hint!r}?" if hint else "")
                + " Add the game to the schedule first.")
    elif row is not None and row.cancelled:
        c.error("game_id", f"{row.game_id!r} is marked cancelled in schedule.csv, so it cannot have a game file. "
                           "Delete this file, or clear the cancelled status.")
    return row


def _status(c: Checker, raw: dict, folder: str) -> None:
    if "status" not in raw:
        return
    if folder == "games":
        if raw["status"] == "draft":
            c.error("status", "is 'draft', but the build reads only finished sheets. Move the file to drafts/, "
                              "or finish it and write 'status: final'.")
        else:
            c.choice(raw["status"], "status", ("final",))
    elif raw["status"] == "final":
        c.error("status", "is 'final', but the file is in drafts/, which the build never reads. Move it to games/, "
                          "or write 'status: draft'.")
    else:
        c.choice(raw["status"], "status", ("draft",))


def _sides(c: Checker, raw: dict, row: Any) -> None:
    sides = [c.ident(raw[k], k) if k in raw else None for k in ("home", "away")]
    if row is not None and None not in sides and (row.home, row.away) != tuple(sides):
        c.error("home", f"{sides[0]}/{sides[1]} doesn't match schedule.csv ({row.home}/{row.away}). "
                        "Fix the file, or the schedule row.")


def _name_field(c: Checker, raw: dict, key: str) -> str | None:
    if key not in raw:
        return None
    if is_first_last(raw[key]):
        return raw[key]
    c.error(key, f"{raw[key]!r} should be 'First L.' (a first name and the last initial, never a full name).")
    return None


def _notes(c: Checker, raw: dict) -> list[str]:
    notes: list[str] = []
    for i, note in enumerate(c.sequence(raw["notes"], "notes") or [] if "notes" in raw else []):
        if c.mapping(note, join_path("notes", i), required=("text",)) is not None and "text" in note:
            text = c.text(note["text"], join_path("notes", i, "text"))
            if text:
                notes.append(text)
    return notes


def _review(c: Checker, raw: dict, folder: str) -> None:
    items = c.sequence(raw["review"], "review") if "review" in raw else None
    for i, item in enumerate(items or []):
        if c.mapping(item, join_path("review", i), required=("at", "note")) is not None:
            for k in ("at", "note"):
                if k in item:
                    c.text(item[k], join_path("review", i, k))
    if items and folder == "games":
        c.warning("review", "still has review notes. They belong to drafts; clear them once the sheet is checked.")


def _photo(c: Checker, raw: dict, stem: str, photo_exists: Callable[[str], bool] | None) -> str | None:
    """The photo: `photo:` (a path inside the season folder) or by convention `sheets/<game_id>.*`."""
    if "photo" in raw:
        text = c.text(raw["photo"], "photo")
        if text is None:
            return None
        path = PurePosixPath(text)
        if path.is_absolute() or ".." in path.parts or text.startswith("/"):
            c.error("photo", f"{text!r} must be a path inside the season folder, like sheets/{stem}.jpg (no leading '/').")
            return None
        if photo_exists is None:
            return path.as_posix()
        if not photo_exists(path.as_posix()):
            c.warning("photo", f"{text!r} is not in the season folder. Add the photo there, or remove the 'photo:' line.")
            return None
        return path.as_posix()
    if photo_exists is None:
        return None
    for suffix in PHOTO_SUFFIXES:
        if photo_exists(f"sheets/{stem}{suffix}"):
            return f"sheets/{stem}{suffix}"
    return None


def _forfeit(c: Checker, raw: dict, row: Any) -> str | None:
    if "forfeit" not in raw:
        return None
    team = c.ident(raw["forfeit"], "forfeit")
    if team is not None and row is not None and team not in (row.home, row.away):
        c.error("forfeit", f"{team!r} is not one of the two teams in this game ({row.home}, {row.away}). "
                           "Write the id of the team that forfeited.")
        return None
    return team


def _sheet(c: Checker, raw: dict, folder: str) -> dict | None:
    if "forfeit" in raw:
        if "sheet" in raw:
            c.error("sheet", "must not be here: a forfeited game has no sheet. Remove the 'sheet:' block, or the 'forfeit:' line.")
        return None
    if "sheet" not in raw:
        c.add("error" if folder == "games" else "warning", "sheet",
              "is required. Add the 'sheet:' block with the scores, or 'forfeit: <team id>' for a forfeit.")
        return None
    return c.mapping(raw["sheet"], "sheet", any_keys=True)
