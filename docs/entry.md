# Entering a game

A guide for whoever types the score sheets into the site. You need a phone or computer, the paper sheet and, to save
straight to GitHub, a GitHub account that may change the league's repository.

* [Print a score sheet](#print-a-score-sheet)
* [Open the page](#open-the-page)
* [Pick a game](#pick-a-game)
* [Type the sheet](#type-the-sheet)
* [What the problems mean](#what-the-problems-mean)
* [Flags and drafts](#flags-and-drafts)
* [The photo](#the-photo)
* [Paste from a chat](#paste-from-a-chat)
* [Save on GitHub](#save-on-github)
* [Copy or Download instead](#copy-or-download-instead)
* [Change a game later](#change-a-game-later)
* [A forfeit](#a-forfeit)
* [Notes for each sport](#notes-for-each-sport)

## Print a score sheet

The site makes the sheets: a PDF laid out box for box like the entry page. Open the **Schedule** page:

* **Score sheets (PDF)**, under a coming game day: one file with every game that day, the teams, date, time and place
  printed in.
  Each team's regular players are printed too. <!-- only: basketball, hockey -->
* **Print a score sheet**, then **Blank score sheet (PDF)**: no names, for a game that is not in the schedule.

A link shows only when its file exists. There are no links when the league has `score_sheets: false` in `league.yml`,
and only the blank when no game is left. The files are remade at every deploy, nightly ones too, so print on the day or
just before. A game whose teams are not known yet, or a cancelled one, has no sheet.

**Paper:** Letter, or A4 if the league has `score_sheets: a4`. Black and white is fine. Print at 100% ("Actual size")
and keep the four black corner squares on the page.

| Sport | Sheet | Print |
|---|---|---|
| Basketball | two landscape pages | **both sides**, "flip on the short edge" | <!-- only: basketball -->
| Hockey | two landscape pages | **both sides**, "flip on the short edge" | <!-- only: hockey -->
| Curling | one portrait page | **one side** | <!-- only: curling -->
| Slo-pitch | one landscape page | **one side** | <!-- only: slopitch -->

<!-- sport: basketball, hockey -->
"Flip on the short edge" means page 2 reads the right way up when you turn the sheet over sideways, like the page of a
book.
<!-- /sport -->
<!-- sport: curling, slopitch -->
Turn double-sided **off**: a day's file has one page per game, so both sides of a sheet would be two games.
<!-- /sport -->
For extra copies, use the printer's copies setting.

## Open the page

Go to your site's address with `/enter/` on the end, and bookmark it: no menu links to it. It never appears on search
engines. It needs JavaScript. If the page is not there, the league has `entry_page: false` in `league.yml`.

<!-- template -->
The template's own showcase site has no `/enter/` at its front page: each sport's made-up league has one, at
`/basketball/enter/`, `/curling/enter/`, `/hockey/enter/` and `/slopitch/enter/`. Those save by Copy and Download
only. Every played game of a demo already has its file, so there the schedule list offers every played game, to type
again from an empty sheet, and the demo's drafts open from the list.
<!-- /template -->

While the site shows the made-up sample season, the page says so, and a file saved there belongs in the sample's own
folder, not in your real season.

## Pick a game

The first screen offers, from the top:

1. **Unsaved work on this device**: what you were typing last time. **Open** or **Discard**.
2. **Drafts to finish**, with how many flags each has.
3. **A game from the schedule**: played games that have no file yet, newest first. Choose one and press **Start this
   game's sheet**.
4. **Open a file, or paste one**.
5. **Read a photo with a chat assistant** (below).

A game that is not in `schedule.csv` cannot be entered: add it there first ([`data.md`](data.md)).

The lists are as of the last time the site was built. If last night's game is missing, open
`/enter/?game=<game id>` (the id is in `schedule.csv`, like `2026-11-05-1`). When the league's repository is public
and `league.yml` has `github:`, the page asks GitHub for the current list of files, and says "Up to date with GitHub".

A draft has an **Open** button when the page can read it: with `github:` set and a public repository. Otherwise
the list says what to do: download the draft from the repository on github.com and open it with **Choose a file**.

## Type the sheet

Copy the paper one section at a time, in the order the page shows it (the sport's README,
`sports/<sport>/README.md`, under "Entering a game", gives the order).

* **One team at a time.** A section both teams have shows one team, with two buttons to switch. Each button shows how
  many problems that team has.
* **Wide tables** scroll sideways inside their own box; the first column stays put.
* **Boxes** bring up the number keyboard where they take numbers. "Next" or Enter moves to the next box. A time needs
  no colon: type `412` for 4:12.
* **Circles** (free throws): each tap changes empty, made, missed. **Tally boxes** (fouls): tap the number to slash. <!-- only: basketball -->
* **Lists and rows**: **Add a player**, **Add a goal** and so on add a row; the **✕** at the end of a row removes it.
* **Pick the player** from the list. It offers the team's players, then the spares, then other teams. For someone who
  is not in `players.yml`, choose **Someone else…** and type "First L.". Such a file can only be a draft until the
  player is added to `players.yml`. Choosing a player does not fill in the jersey number: type the number written on
  the sheet.
* **Who kept and checked it**, at the bottom: the scorekeeper, and who checked the file against the paper ("First L.").
* **What the site will show**, under that: once the sheet reads, the score and each player's numbers as the site will
  work them out. Compare them with the paper.

What you type is kept on your device as you go, so a reload, a flat battery or no signal loses nothing. It stays in
that one browser: it does not move to another phone. Once the page is open you can type without signal; opening it
and saving to GitHub need the network.

## What the problems mean

The page checks the sheet as you type, with the same rules the site uses. A problem shows on its box, in a list at the
top (tap one to jump to it), and as a count in the bar at the bottom. Tap the count to go to the next one.

| | Looks like | Means |
|---|---|---|
| **Error** | a solid outline, a round icon, "Error:" | Something is wrong. A game cannot be saved as final with one. |
| **Check** (a warning) | a dashed outline, a triangle, "Check:" | Unusual, or a box still empty in a draft. Look at the paper. |

The outline colours follow your league's look, so go by the word and the outline, not the colour.

A final file is checked more strictly than a draft: a box a draft may leave empty can stop a final save. Press
**Save** to see the list of what is still in the way.

If the scorekeeper made a mistake on the paper (a total that does not add up), the page will say so. Settle it with
whoever kept the sheet; do not change a number just to make the message go away.

"Other problems" at the top holds anything that has no box, which only happens in a file typed or pasted by hand.

## Flags and drafts

* **Flag** a box you are not sure of: tap the box, then **Flag** in the bottom bar, and write a short note. **Clear**
  the flag once you have checked it.
* **A draft** can be saved at any time, with errors and all. The site never reads drafts.
* **Final** needs no errors, a name in **Checked by**, and no flags left. Warnings do not stop it.

## The photo

**Open the photo** shows a picture of the sheet above the boxes. Drag it, zoom with + and −, and turn it. The photo
stays on your device: the page never uploads it. The browser does not keep it after you leave the page.

To keep a copy with the league's files, upload it yourself: when the league has `github:` set and you have opened a
photo, the save steps link to GitHub's upload page for the season's `sheets/` folder and give the name to use. Photos
there are not shown on the site unless the league sets `photos: true`.

## Paste from a chat

A chat assistant that reads pictures can do the first typing for you. It often misreads handwriting, so treat its
answer as a rough start.

1. On the first screen, press **Copy the prompt**.
2. In the chat, paste it and attach **close-up photos of each part of the sheet** (flat, in good light). Send it.
3. Copy the whole answer, paste it into **Paste a game file or a chat answer**, and press **Open what I pasted**.

The answer **always opens as a draft**. The page matches the names to your players and lists every match. A row marked
**Check** or **Not matched** has a flag: confirm the player or choose another. It never chooses between two players
who both fit. Then check every flagged box, and the rest of the sheet, against the paper.

The prompt holds no names or other details of your league. The photos you attach do go to the chat service, with
whatever is written on the sheet.

## Save on GitHub

Press **Save**, then **Save as a draft** or **Save as final**. The panel shows the file's path, numbered steps and the
file itself.

**A new file** (this needs `github:`, which the deploy fills in for you; see [`data.md`](data.md)):

1. Press **Save to GitHub**. GitHub opens a new file with the name and contents filled in. Sign in if asked.
2. Press **Commit changes**, keeping "Commit directly to the main branch".

A long sheet does not fit in a link. The button then reads **Copy and open GitHub**: press it, paste into GitHub's
empty editor, and commit.

**A file that is already there**: GitHub cannot fill in an edit from a link. Press **Copy**, open the link to the file
in GitHub's editor, select everything, paste, and commit.

**Finishing a draft**: save it as final (a new file in `games/`), then follow the panel's link to delete the draft.

If your league protects its main branch, choose "Create a new branch and start a pull request" instead. The checks
run on the pull request, and someone merges it.

**What happens next.** A final file on the main branch makes the site rebuild itself, which takes a few minutes. Then
the game, the standings and the stats are updated. If the site has not changed, open the repository's **Actions** tab:
a red cross means the build found a problem. The site stays as it was until it is fixed. A draft changes nothing on
the site.

After the game is on the site, the start screen says you can **Discard** the copy kept on your device.

## Copy or Download instead

**Copy** and **Download** are always beside the GitHub button. Use them when the league has no `github:` setting, in a
demo, or when the link is not convenient. Put the file at the path the panel shows (on github.com: **Add file**, then
**Create new file** or **Upload files**). If you are replacing a draft, delete the draft yourself.

## Change a game later

The start screen does not list finished games.

Open `/enter/?game=<game id>`. A public repository with `github:` set gives the newest file, from GitHub; otherwise
the page opens the copy of the file the site was last built with (the same file, unless someone changed it since).

That public copy leaves out **Scorekeeper** and **Checked against the paper by**, so those boxes are empty and the save
panel says so. Fill them in again before saving as final (the file in the repository still has the names).

A draft opens from **Drafts to finish** (or with `?game=`) when `github:` is set and the repository is public.
Otherwise (a private repository, or no `github:`) the page says what to do: on github.com, open the draft in
`data/<season>/drafts/`, download it, and use **Choose a file** on the start screen.

Correct the boxes, save as final, and replace the file as described above.

## A forfeit

Open the game, press **Forfeit** and choose the team that forfeited. There is no sheet to type. Fill in **Checked
by**, then save as final. **Undo the forfeit** brings the boxes back.

## Notes for each sport

<!-- sport: basketball -->
* **Basketball:** the running score takes the scorer's jersey number beside each new total. It shows 50 boxes at a
  time and is a long scroll on a phone. Tick **Here** for everyone who played.
<!-- /sport -->
<!-- sport: curling -->
* **Curling:** an `X` in an end box means the end was not played. Curlers wear no numbers, so check every name
  matched from a chat answer. The page has no box for the printed card's **Notes** lines: to put a note on the site,
  add it to the game file's `notes:` by hand ([`data.md`](data.md)). Notes are public.
<!-- /sport -->
<!-- sport: hockey -->
* **Hockey:** goal and penalty times are saved in quotes (`"4:12"`); the page does it for you. A time typed into a
  file by hand needs the quotes. For a bench penalty press **Bench** beside the number, and give who served it.
<!-- /sport -->
<!-- sport: slopitch -->
* **Slo-pitch:** the visitors are listed first, as on the site. **Batted first** is only for a coin toss that had the
  home team bat first. `X` marks a bottom half that was not needed.
<!-- /sport -->
