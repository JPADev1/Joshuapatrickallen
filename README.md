# notjoshingaround.com

Fan site tracking Josh Allen's stats and Bills franchise records.

## How the numbers stay current (free)
- `.github/workflows/update-data.yml` runs every hour on GitHub Actions and runs `scripts/update_data.py`.
- The script pulls free nflverse data (schedule, results, player and team stats, injury reports) and writes
  `allen-2026.json`, `matchup.json` and `nfl-ranks.json` to the **stats-data** branch.
- The pages read those files straight from GitHub, so data updates never trigger a Netlify deploy (no credits used).
  The copies in `data/` on main are only a fallback.
- After each Bills game, the Next game page switches to the following opponent on its own.

## Things to fill in by hand (no free feed)
`data/overrides.json`: TV network per game, and the all-time series record against an opponent
(through a given season; later games are added automatically). Without a series entry the page shows
the record since 1999.

## Touchdown Mountain (`touchdown-mountain.html`)
Opened from the "Career total touchdowns" tile. Allen vs the NFL's top 20 in total, passing, rushing or receiving
touchdowns, among all players, quarterbacks or running backs, career or through his first N seasons.
- `data/td-mountain.json`: everyone who reaches a top 50 in any view, season by season. Built by
  `python scripts/build_mountain.py` from nflverse (1999 on) and `scripts/history_pre1999.json` (before 1999).
- `scripts/history_pre1999.json` was built once from Wikipedia player pages by the job on the `history-build` branch;
  every player's seasons were checked against the career totals on his page.
- `td-mountain-2026.json` (stats-data branch): current-season touchdowns, refreshed hourly by update_data.py.
- Once a year after the Super Bowl: bump `SEASON` in update_data.py, then rerun build_mountain.py.

## Stat mountains (`mountain.html`)
Every career tile on the home page opens a mountain. Passing and rushing touchdowns open Touchdown Mountain preset to that
type; the others open `mountain.html`:
- `#s=yards` Yardage Mountain: passing or rushing yards, all players / QBs / RBs.
- `#s=wins` Win Mountain: wins as the starting QB, regular season, playoffs or both.
- `#s=afce` AFC East Mountain: AFC East titles since 1970, credited to the champion's main starter.
Each has career vs through-N-seasons, a play button, full screen, and (yards, wins) a week-by-week "This season" view.
- `data/mtn-yards.json`, `data/mtn-wins.json`, `data/mtn-afce.json`: built by `python scripts/build_stat_mountains.py`
  from nflverse (1999 on), `scripts/history_mtn_pre1999.json` (before 1999, from Wikipedia tables dumped by the job on the
  `history-build` branch), `scripts/official_careers.json` (official career totals for retired players) and
  `scripts/afc_east_titles.json` (add each new champion after the regular season).
- `mtn-live-2026.json` and `mtn-week-2026.json` (stats-data branch): this season, refreshed hourly by update_data.py.
- `scripts/starter_fixes.json`: games where nflverse names a different starting QB than the official record
  (Allen's one-snap starts in 2019, 2024 and 2025). Used for career wins everywhere.
- Once a year after the Super Bowl: add the AFC East champion, then rerun build_stat_mountains.py (after build_mountain.py).

## Postseason filter (both mountains) and playoff tables (stats page)
Touchdown Mountain and Yardage Mountain have a Regular season / Postseason switch (`#g=post` in the link). Win Mountain has its own Playoffs button.
- `data/mtn-post.json`: playoff TDs, yards and games by season. Built by `python scripts/build_post.py` from nflverse (1999 on),
  `scripts/post_pre1999.json` (before 1999) and `scripts/post_official.json` (Pro-Football-Reference playoff leader lists, used to check
  every total; the script prints any mismatch). Rerun it once a year after the Super Bowl, after refreshing post_official.json.
- `mtn-post-2026.json` (stats-data branch): this season's playoffs, refreshed by update_data.py. Empty until they start.
- Older leaders known only by a career playoff total are named under the headline when a "through N seasons" view can't place them.
- Stats page: `POSTSEASONS` in index.html holds Allen's past playoff seasons (add one row a year); this season's comes from `postNow`.
- `scripts/live.js`: a game after Week 18 counts only toward the postseason numbers, never the regular season.

## 90%+ props (Next game page)
`update_data.py` adds `props` to matchup.json every hour: every Bills and opponent prop (common alternate lines) that hit in
90%+ of the player's games this season, with game-log bars, a 1-5 star confidence rating and pros and cons. Games come
from snap counts, so a game on the field without a stat counts as a miss. A gambling disclaimer sits under the section.

## Gameday live card (`scripts/live.js`)
Holds Allen's in-game line and the **Records watch** (from `watch` in matchup.json) on the stats page and the Next game page.
- Normal spot: `#livebar-slot`. On gameday (the Next game's date, or while a game is live) it moves to `#livebar-gameday`:
  under the social links on the stats page, under the team cards on the Next game page. It goes back the next day.
- During the game each watch item counts down from Allen's live numbers (`k`, `need`, `goal`, `done`, optional `need2`/`goal2`/`done2`,
  written by `build_watch` in update_data.py). Items get an "Almost there" or "Achieved today" tag.
- When any record is very close (1 TD, 15 rushing yards or 30 passing yards away, or half of the pass-and-rush TD game), two spinning
  goal lights show on top of the card.

## Weekly Record Recap (stats page)
Sits under the career tiles. Shows only the records and milestones Allen reached in his most recent game.
- Written by hand after each game, reviewed, then published as `recap.json` on the **stats-data** branch, so it goes live
  with no Netlify deploy. `data/recap.json` on main is only the fallback.
- Fields: `date`, `game`, `result`, `allen` (his line), `official`, `items` (`tag`, `scope` nfl/bills/blank, `title`, `text`, `line`).
- It hides itself when `items` is empty, and as soon as a newer Bills game is live or in the official stats.

## MVP race (stats page, `scripts/mvpcard.js`)
Five-player order from our own MVP formula, plus a 10-page share card that explains each column.
- Inputs are in `mvp.json`. Put a new copy on the **stats-data** branch to update it with no Netlify deploy
  (`"hide": true` hides the section); `data/mvp.json` on main is the fallback.

## Win chance chart (Gameday live card)
Bills chance to win, drawn from kickoff to the final whistle inside the Gameday live card on both pages.
- Built by the **jpa-live Cloudflare Worker** (source kept in `worker/jpa-live.js`; deploy by pasting it into the Worker's
  code editor in Cloudflare). The same Tank01 box-score call includes play-by-play, and the Worker scores every play
  (score, time left, who has the ball, down, distance, field position, pregame spread from matchup.json) and saves the curve in KV,
  so every visitor sees the whole game.
- Model: `scripts/winprob/fit_model.py`, fitted on nflverse play-by-play 2021-2025. Refit after a season and paste the new
  coefficients (EPC, WPC) into the Worker.
- If Tank01 sends no plays, the Worker falls back to one point per update; with no Worker curve at all, `live.js` builds a simple
  score-and-clock curve in the browser.
- `/?replay` on the Worker: a one-time check of Tank01's play-by-play format on the last saved game (one Tank01 request, then cached in KV).

## Tank01 calls (free plan: 1,000 a month, resets on the 1st)
The Worker's timer fires every minute (Cloudflare: jpa-live > Settings > Triggers > Cron `* * * * *`). It calls Tank01 only
during Bills games: every minute while the ball is in play, every 5 minutes before kickoff and at halftime (about 180 a game),
and it slows down if the month's remaining calls run short for the Bills games left that month (stops at 5 left).
- Check it: `https://jpa-live.sterryrochester.workers.dev/?quota` (calls left from RapidAPI's own count, games left, pace).
- Visitors' pages check the Worker every 60 seconds (`poll` in its answer). To ease Cloudflare's free 100,000 requests a day
  on a huge day, add a `CLIENT_POLL` variable (seconds, e.g. 120) in the Worker's settings; no code change needed.

## Hall of Famers (`scripts/hof.js`)
A little gold jacket follows every Pro Football Hall of Famer named on the record cards, the Records watch, the Weekly Record Recap
and NFL firsts, and in the mountain tables and pills. On the mountains their pills also get a gold ring and a slow gold glow (also on the mountain share card).
- The list of names is in `scripts/hof.js` (through the Class of 2026). Each August, after the enshrinement, add the new class's players.
- Names match ignoring case, spaces and periods. The small-print notes under each record card are left plain.
