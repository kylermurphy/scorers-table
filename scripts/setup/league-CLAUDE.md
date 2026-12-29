# This league's website

A copy of the scorers-table template, set up for one sport. `README.md` says what is where.

* The league's facts are `league.yml` and `data/`; `docs/data.md` describes every file. Never hand-edit
  generated files (`_data/computed/`, `_games/`, `_players/`, `_teams/`, `_archive/`, `calendar/`, `enter/`,
  `score-sheets/`).
* Never invent league facts: what the league has not decided shows as `[placeholder]`.
* Players are "First L.", with an optional number. Never full names, contact details or photos of players.
* No analytics, ads, trackers or cookie banners.
* Check data with `python scripts/build.py --check` (`pip install -r requirements.txt`).
* This copy has no tests: change code in the template, not here.
