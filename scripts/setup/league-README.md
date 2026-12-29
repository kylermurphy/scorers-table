# Your league's website

This repository is your league's website: standings, schedule, results, player stats and past seasons, kept from
your paper score sheets. Every change you commit to `main` is checked and published by itself.

## The guides

* [`docs/setup.md`](docs/setup.md): setting the site up, step by step.
* [`docs/data.md`](docs/data.md): the league's files (teams, players, schedule, games, a new season).
* [`docs/entry.md`](docs/entry.md): typing a score sheet on a phone, and printing sheets.

## What you edit

* `league.yml`: the league's settings (name, look, colour, rules).
* `data/`: your seasons.

## Files you never touch

Everything else is the website itself. It has no tests of its own, so change code in the template
([scorers-table](https://github.com/kylermurphy/scorers-table)), not in this copy. Never edit `_data/computed/`
or the other generated folders.

## When something goes wrong

Open the **Actions** tab. A red run lists each problem with its file and what to change; the site stays as it was
until the problem is fixed.

Code and design under the MIT licence (keep `LICENSE`); the fonts are under the OFL
(`assets/fonts/licenses/`); the data is your league's own.
