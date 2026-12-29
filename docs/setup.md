# Set up your league's website

This guide takes you from nothing to a working league website with your first game on it. You do everything in a web
browser. You do not need to install anything or know how to program.

The website is kept in a free account on **GitHub**. GitHub stores your league's files and publishes the site from
them. Two GitHub words are used below: your **repository** is your league's own folder of files, and **committing**
a change means saving it. Each saved change is checked, and the site updates a few minutes later. If something is
wrong, the site stays as it was and you are told what to fix.

## The checklist

If you have done this before, this is all of it. Each step is explained below.

1. **Make your copy:** **Use this template**, then **Create a new repository**, **Public**.
2. **Turn on the site:** **Settings**, **Pages**, **Source: GitHub Actions**. Then **Actions**, **Build and deploy**,
   **Run workflow**.
3. **Set up my league:** **Actions**, **Set up my league**, **Run workflow**, and fill in the six boxes.
4. **Your season:** teams, players and schedule, in `data/<your season>/`.
5. **Your first game:** type it on the entry page, `/enter/`.

## Contents

* [Before you start](#before-you-start)
* [Step 1. Make your copy](#step-1-make-your-copy)
* [Step 2. Turn on the site](#step-2-turn-on-the-site)
* [Step 3. Set up my league](#step-3-set-up-my-league)
* [Step 4. Your season](#step-4-your-season)
* [Step 5. Your first game](#step-5-your-first-game)
* [Printing score sheets](#printing-score-sheets)
* [Rules your league decides](#rules-your-league-decides)
* [The other settings](#the-other-settings)
* [Your own address](#your-own-address)
* [Turning things off](#turning-things-off)
* [Every new season](#every-new-season)
* [The nightly update stops after 60 quiet days](#the-nightly-update-stops-after-60-quiet-days)
* [When something goes wrong](#when-something-goes-wrong)
* [Changing sport](#changing-sport)
* [What else is in your repository](#what-else-is-in-your-repository)
* [Licences](#licences)

## Before you start

You need:

* **A GitHub account.** It is free: go to [github.com](https://github.com) and press **Sign up**. Your user name is
  part of your site's address, so pick one you are happy to show.
* **About an hour.**
* **Your teams, players and schedule**, ideally in a spreadsheet.

It costs nothing. One thing to know first: your repository will be **public**. Anyone can read your league's files,
including any photos of score sheets you add, even though the website does not show the photos. So:

* Write players as **"First L."** (`Dave M.`), never a full name. The site refuses full names.
* Never add phone numbers, email addresses or photos of players.

## Step 1. Make your copy

1. Sign in to GitHub and open [the template](https://github.com/kylermurphy/scorers-table).
2. Press the green **Use this template** button, then **Create a new repository**.
3. **Repository name:** a short name with no spaces, like `monday-hockey`. It becomes part of your address.
4. Choose **Public**. (A free account can only publish a website from a public repository.)
5. Leave **Include all branches** off.
6. Press **Create repository**.

**You'll know it worked when** you see a page at `github.com/<your name>/<repository name>` full of files.

**If it didn't:** if there is no **Use this template** button, check that you are signed in and on the template's
front page. If GitHub says the name already exists, choose another.

You may get a first run by itself in the **Actions** tab. It finishes with a green tick and says that the site is not
switched on yet. That is expected: step 2 switches it on.

## Step 2. Turn on the site

1. In your repository, press **Settings** (the tab with the gear, on the right of the row of tabs).
2. In the list on the left, press **Pages**.
3. Under **Build and deployment**, set **Source** to **GitHub Actions**. There is nothing to save. GitHub then
   suggests some workflows to **Configure**: ignore them, your copy has its own.
4. Press the **Actions** tab. In the list on the left, press **Build and deploy**.
5. Press **Run workflow** (on the right), then the green **Run workflow** button.
6. Wait two or three minutes and reload the page until the run has a green tick.

Your address is `https://<your name>.github.io/<repository name>/`. It is also shown in **Settings**, **Pages**, and
on the summary of the run (press the run's title to see it). Bookmark it.

**You'll know it worked when** your address shows this guide, with a box at the top saying
"Step 2 of 5 done".

**If it didn't:**

* The run's summary says this, so **Source** is not set to **GitHub Actions** yet. Do items 1 to 3 again, then
  run it again:

  ```text
  Step 1 of 5 done: your copy exists. Next: Settings > Pages > Source: GitHub Actions, then Actions > Build and deploy > Run workflow.
  ```

* Your address says **404** just after a green run: wait a few minutes and reload.
* No **Pages** in the list: you are not the repository's owner. Ask whoever made the copy.

## Step 3. Set up my league

1. Press the **Actions** tab. In the list on the left, press **Set up my league**.
2. Press **Run workflow**. A form opens. Leave **Use workflow from** as it is.
3. Fill in the six boxes:
   * **Sport:** your sport (see below).
   * **League name:** as you want it at the top of the site, like `Northside Old-Timers`.
   * **Time zone, like America/Toronto:** where you play, such as `America/Halifax`, `America/Toronto`,
     `America/Winnipeg`, `America/Regina`, `America/Edmonton`, `America/Vancouver` or `Europe/London`.
     [All the names](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones).
   * **Season, like 2027 or 2026-27:** a short name for this season. It names the folder your files go in.
   * **Look:** the colours and layout. **The sport's own** is a good start; every sport works in every look, and you
     can change it later.
   * **Paper for score sheets:** **Letter** (Canada and the US), **A4**, or **none** if you will not print sheets from
     the site.
4. Press the green **Run workflow** button and wait for the green tick (about five minutes).

### Choosing your sport

The site prints a score sheet for your sport, and you type games in the same boxes. Each link shows a made-up league
of that sport.

* [**Basketball**](https://kylermurphy.github.io/scorers-table/basketball/): two landscape pages: the rosters with fouls
  and free throws, and a running score by quarters.
* [**Curling**](https://kylermurphy.github.io/scorers-table/curling/): one portrait card: a box for each end for each
  rink, the hammer, and the lineups.
* [**Hockey**](https://kylermurphy.github.io/scorers-table/hockey/): two landscape pages: rosters, goals with assists,
  penalties, goalies and the score by period.
* [**Slo-pitch**](https://kylermurphy.github.io/scorers-table/slopitch/): one landscape scorebook page: runs by inning,
  R, H and E, and an optional batting line for each batter.

The form keeps only your sport's files, so your repository stays small. You can
[change sport](#changing-sport) until you save your first game.

**You'll know it worked when** the run's summary says this, and a few minutes later your address shows your league's
name with a made-up season under a **Sample data** banner:

```text
Step 3 of 5 done. Next: your teams
```

The made-up season is there so you can look around. It goes away by itself when you add your first team.

**If it didn't:** a red run changed nothing. Its summary says what was wrong with each answer; fix that box and run
the form again. The messages are under [When something goes wrong](#when-something-goes-wrong).

From now on, the **Sample data** banner has a link, **See the next step**, to this guide at `/setup/` on your site.
Bookmark `/setup/`: the banner goes once your teams are in, and the page stays until your first game is saved.

## Step 4. Your season

### How to change a file on github.com

1. In your repository, open the folders until you see the file, and press it.
2. Press the pencil button (**Edit this file**).
3. Make your change.
4. Press **Commit changes...**, keep **Commit directly to the main branch**, and press **Commit changes**.

Each commit is checked and published. Watch it in the **Actions** tab. A green tick means your site is updated.

Your season's files are in `data/<your season>/`, like `data/2027/`.

### Teams

Open `teams.yml`. **Delete the line that says `[]`**, then add one line for each team:

```yaml
- {id: otters, name: Otters, code: OTT}
- {id: pines, name: Pines, code: PIN}
```

* `id`: a short name in lower case, with hyphens and no spaces (`button-pushers`). Never change it later.
* `name`: the team's name. Don't name a team after a person's surname.
* `code`: two to four capital letters.

### Players

Open `players.yml`, **delete the `[]` line**, and add one line for each player. Copy the line for your sport:

```yaml
# Basketball (number is optional)
- {id: ann-b, name: Ann B., team: otters, number: 7}
# Curling (position: lead, second, vice or skip; no number)
- {id: ann-b, name: Ann B., team: otters, position: skip}
# Hockey (position: forward, defence or goalie)
- {id: ann-b, name: Ann B., team: otters, number: 30, position: goalie}
# Slo-pitch (number is optional)
- {id: ann-b, name: Ann B., team: otters, number: 7}
```

A spare who is on no team, in any sport:

```yaml
- {id: jim-k, name: Jim K., team: null, sub: true}
```

* `id`: a short name no other player has, written like a team's `id`.
* `name`: "First L.".
* `team`: the team's `id`.

More: [the league's data files](data.md#playersyml).

### Schedule

`schedule.csv` is a spreadsheet with one row for each game. Its first line is already there. The columns you must
fill in are `game_id`, `date`, `time`, `home` and `away`:

```
game_id,date,time,home,away
2027-01-05-1,2027-01-05,19:00,otters,pines
```

* `game_id`: a name no other game has. The date and a game number works well.
* `date`: `2027-01-05`. `time`: 24 hours, `19:00`.
* `home` and `away`: team ids.

The other columns in that first line (`venue`, `surface`, `type`, `round`, `week`, `status`, `moved_from`) are optional.
A short row is fine: you can stop after `away`.

`surface` is where the game is played, when there is more than one place: the curling sheet (`A`, shown as "Sheet A"),
the hockey rink or pad (`1`, shown as "Pad 1"), or the slo-pitch diamond (`2`, shown as "Diamond 2"). It is also
printed on the score sheet. Basketball does not show a court, so leave it empty. It is the seventh column, after
`venue`, so with the venue left empty a row ends like this:

```
2027-01-05-1,2027-01-05,19:00,otters,pines,,A
```

To make the file in Google Sheets: put those five headings in row 1 (and `surface`, if you use it), first set the columns
to **Format**, **Number**, **Plain text** (or the dates are rewritten), type your games, then **File**, **Download**,
**Comma-separated values (.csv)**. In Excel, save as **CSV UTF-8**. Name the file `schedule.csv`. On github.com open
`data/<your season>/`, press **Add file**, **Upload files**, drag the file in and press **Commit changes**. It
replaces the old one.

### Where you play

Open `data/seasons.yml`. In your season (the first one), replace `[Gym name]` with your gym, rink or diamond, inside
the quotes.

**You'll know it worked when** the made-up season and its banner are gone, your teams are on the **Teams** page, your
games are on the **Schedule**, and `/setup/` says "Step 4 of 5 done".

**If it didn't:** open the **Actions** tab. A red run has a table of the file, the place and the problem. Fix those
and commit again. Your site keeps showing the last good version. See
[When something goes wrong](#when-something-goes-wrong).

## Step 5. Your first game

1. **Print a score sheet.** On your site's **Schedule** page, under a coming game day, press **Score sheets (PDF)**.
2. **Open the entry page**: your address with `enter/` on the end. No menu links to it, so bookmark it.
3. **Add whoever will type games**, if it is not you: they make a free GitHub account, then you press **Settings**,
   **Collaborators**, **Add people**, and type their user name. They accept the invitation GitHub emails them. In an
   organization, give them the **Write** role.
4. After the game, on the entry page choose it under **A game from the schedule** (it lists games whose date has
   come), then press **Start this game's sheet**.
5. Type the sheet. Where both teams have a section, it shows one team at a time: press the other team's (or rink's)
   name to switch. Player lists start empty: press **Add a player** (slo-pitch: **Add a batter**) for each player,
   then choose the name.
6. Press **Save**, **Save as final**, then **Save to GitHub**, and on GitHub press **Commit changes**.

The whole story is in [Entering a game](entry.md): drafts, flags, forfeits, reading a photo with a chat assistant.

**You'll know it worked when**, a few minutes later, the game shows its score on your site, the standings have moved,
and `/setup/` is gone. That means you are set up.

**If it didn't:** the **Actions** tab shows a red run with the problem. Correct it on the entry page
(`enter/?game=<game id>`) and save again. If the game is not in the list, check its date in `schedule.csv`.

## Printing score sheets

Every update of the site makes a PDF of your sport's sheet for each coming game day, with the teams, date and time
filled in, and a blank one. They are on the **Schedule** page. Print at 100% ("Actual size") and keep the four black
corner squares on the page. Which sheets print on both sides is in [Entering a game](entry.md#print-a-score-sheet).

## Rules your league decides

Some rules differ from league to league. Until you set yours, the site uses the sport's usual rule, shows
**[placeholder]** where it matters, and lists it under **Still to decide** in the summary of every run. To settle
one, edit `league.yml` and write it under `rules:` or `standings:`. For example, a curling club that plays ties:

```yaml
standings: {ties: true}
```

Each sport's settings, and what they may be, are explained in its own notes:
[basketball](https://github.com/kylermurphy/scorers-table/blob/main/sports/basketball/README.md),
[curling](https://github.com/kylermurphy/scorers-table/blob/main/sports/curling/README.md),
[hockey](https://github.com/kylermurphy/scorers-table/blob/main/sports/hockey/README.md),
[slo-pitch](https://github.com/kylermurphy/scorers-table/blob/main/sports/slopitch/README.md). Setting a rule, even
to the usual value, removes its placeholder.

The **League rules** page is yours to write: edit `rules/index.md`.

## The other settings

`league.yml` holds your league's settings: the colour, a logo, a contact address, the line under the name, the hour
of the nightly update. Each is explained in the file. A line with `#` in front is off; remove the `#` and the space to
use it. See also [the league's data files](data.md).

## Your own address

To use a name you have bought, like `ourleague.ca`:

1. In your repository: **Settings**, **Pages**, **Custom domain**. Type the name and press **Save**.
2. Where you bought the name, add the records GitHub asks for. For a name like `ourleague.ca`: four **A** records,
   `185.199.108.153`, `185.199.109.153`, `185.199.110.153` and `185.199.111.153`. For `www.ourleague.ca`: a **CNAME**
   record pointing to `<your name>.github.io`.
3. When GitHub's check passes (it can take a day), tick **Enforce HTTPS**.
4. **Actions**, **Build and deploy**, **Run workflow**, so the links use the new address.

You do not need to add a `CNAME` file.

## Turning things off

Edit `league.yml`:

| To | Write |
|---|---|
| leave out the entry page | `entry_page: false` |
| stop making score sheets | `score_sheets: false` |
| stop building the sample copy at `/preview/` | `preview: false` |
| remove the **Save to GitHub** button | `github: false` |
| keep search engines away (already so) | `search_engines: false` |

To take the whole site down: **Settings**, **Pages**, then the **...** menu beside your address, **Unpublish site**.

## Every new season

1. In `data/`, press **Add file**, **Create new file**, and name it `data/2028/teams.yml` (the `/` makes the folder).
   Add your teams to it and commit.
2. Edit `data/seasons.yml`: add the new season and move `current: true` to it.
3. Add its `players.yml` and `schedule.csv` the same way.

The old season moves to the **Archive** by itself. More: [Start a new season](data.md#start-a-new-season).

## The nightly update stops after 60 quiet days

The site rebuilds every night, so "next game day" stays right. GitHub switches the nightly update off in a
repository that has had no changes for 60 days, which happens every off-season.
Saving a change still publishes the site. When your season starts, open **Actions**, **Nightly update**, and press
**Enable workflow**.

## When something goes wrong

Open the **Actions** tab and press the red run. Its summary lists what was wrong. A red run changes nothing: your
site stays as it was. Find the message below. A `…` stands for your own names, files or numbers.

### When publishing fails

The summary starts with this, then a table of **File**, **Place** and **Problem**:

```text
The site was not published
```

The **Place** says where in the file; numbers there count from 0, so `0.name` is the first player's name. See
[Reading an error message](data.md#reading-an-error-message).

```text
This file is not valid YAML
```

A colon, a space or a bracket is missing, at the line given. If it also says this, remove the `[]` line that the file
began with:

```text
Delete the line '[]': your list replaces it.
```

```text
… is not a team id in teams.yml.
```

The schedule or a player names a team that is not in `teams.yml`. Use the team's `id`, exactly.

```text
… should be 'First L.' (a first name and the last initial, never a full name).
```

```text
… is not a date. Write it as YYYY-MM-DD, like 2026-11-05
```

Often a spreadsheet rewrote your dates. Set the columns to plain text and export again.

```text
… is not a time. Write 24 hours, like 19:00
```

```text
… is not a game in schedule.csv. Add the game to the schedule first.
```

```text
… is not a time zone name.
```

Fix the `timezone:` line in `league.yml`.

```text
… Pick a darker colour.
```

Your `colour:` is too light to read. Choose a darker one, or remove the line.

```text
sport: is missing, but data/ already has … game file(s). Put the line back, like 'sport: basketball'.
```

Someone removed the `sport:` line from `league.yml`. Put it back.

### When Set up my league fails

The summary starts with **Nothing was changed**. Fix the box it names and run the form again.

```text
Sport '…' is not one of: Basketball, Curling, Hockey, Slo-pitch.
```

```text
League name is empty. Type your league's name. Run the form again.
```

```text
League name must be one line of at most 100 characters.
```

```text
Time zone '…' is not a time zone name. Did you mean …? Run the form again.
```

```text
Time zone '…' is not a time zone name. Use a name like America/Toronto or Europe/London. Run the form again.
```

```text
Season '…' can't be a folder name. Write it like 2027 or 2026-27. Run the form again.
```

```text
data/…/ already exists. Choose another season name and run the form again.
```

```text
league.yml could not be read. Fix it, then run the form again.
```

```text
data/seasons.yml could not be read. Fix it (docs/data.md), then run the form again.
```

```text
This season has … game file… A league that changes sport starts a new copy from the template (docs/setup.md, 'Changing sport').
```

```text
This is the template repository: make your own copy with Use this template.
```

```text
The … files are no longer in this copy. Start a new copy from the template (docs/setup.md, 'Changing sport').
```

If the run is grey and says it was **skipped**, you ran it from a branch other than `main`: run it again and leave
**Use workflow from** as it is.

### Things that are not failures

```text
league.yml names no sport yet, so the site is the instructions page. Next: Actions > Set up my league > Run workflow.
```

```text
The other sports are still in this repository. Actions > Set up my league removes them (docs/setup.md, step 3).
```

You wrote `sport:` in `league.yml` by hand. The site works; run the form if you want the small repository.

A list headed **Still to decide** is not a problem either: see [Rules your league decides](#rules-your-league-decides).

### The site did not change

Check the **Actions** tab for a red run. If the latest run is green, wait five minutes and reload the page. If there
is no new run, the change went to another branch: it must be committed to `main`.

## Changing sport

Until your first game is saved, run **Set up my league** again and pick another sport. It brings back that sport's
files and removes the old ones. After a game is saved, the form refuses, because a game sheet of one sport means
nothing in another: make a new copy from the template instead (step 1).

## What else is in your repository

You edit `league.yml`, the files in `data/` and, if you like, `rules/index.md`. Everything else is the website
itself. Leave it alone: it has no tests of its own, and a copy does not receive later changes from the template.

## Licences

* The code and design are under the **MIT licence**: keep the `LICENSE` file.
* The fonts are under the **SIL Open Font License**; their licences are in `assets/fonts/licenses/` and
  `scripts/sheets/fonts/OFL.txt`.
* Your league's data is your own.
* The "Made with scorers-table" line at the foot of each page stays.
