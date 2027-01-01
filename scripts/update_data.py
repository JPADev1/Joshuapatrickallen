"""Refresh every changing number on notjoshingaround.com from free nflverse data.

Writes three files into the output folder (default: data/):
  allen-2026.json  Josh Allen's 2026 season, game by game, plus career playoff totals
  matchup.json     the Bills' next game: opponent, kickoff, records, team comparison,
                   Allen's history against them, past box scores, injury report, plus (from
                   matchup_extras.py) standings, betting lines and their movement, playoff odds
  nfl-ranks.json   NFL all-time leader lists with active players' totals kept current

Runs on GitHub Actions, no API key. Standard library only.
Safety: if a download fails or Allen's totals would go DOWN, the script stops and the old files stay.
Hand-written extras (TV network, all-time series records) live in data/overrides.json.
"""
import csv, gzip, io, json, os, re, sys, time, urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime

SEASON = 2026
ALLEN = "00-0034857"          # Josh Allen in nflverse
BILLS = "BUF"
REL = "https://github.com/nflverse/nflverse-data/releases/download"
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "data")
CACHE = os.environ.get("NFL_CACHE", "")  # optional folder of already-downloaded files (for testing)

# Career playoff totals through the 2025 season, from nflverse (2019-2025 playoffs).
POST_BASE = {"games": 15, "yds": 3915, "td": 29, "rushTD": 9, "rushAtt": 135, "rushYds": 767}
# Old team codes that are the same franchise today.
SAME = {"OAK": "LV", "SD": "LAC", "STL": "LA"}
# Where the home stadium actually is, when that differs from the team's region name.
CITY = {"BUF": "Orchard Park", "NE": "Foxborough", "ARI": "Glendale", "CAR": "Charlotte", "MIN": "Minneapolis",
        "TEN": "Nashville", "DAL": "Arlington", "NYG": "East Rutherford", "NYJ": "East Rutherford",
        "SF": "Santa Clara", "LA": "Inglewood", "LAC": "Inglewood", "WAS": "Landover", "MIA": "Miami Gardens"}


# ---------- downloading ----------
def get(path, gz=False):
    name = path.split("/")[-1]
    if CACHE and os.path.exists(os.path.join(CACHE, name)):
        raw = open(os.path.join(CACHE, name), "rb").read()
    else:
        last = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(f"{REL}/{path}", timeout=120) as r:
                    raw = r.read()
                break
            except Exception as e:  # network hiccup: wait and retry
                last = e
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError(f"Could not download {path}: {last}")
    if gz:
        raw = gzip.decompress(raw)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


def num(r, *keys):
    for k in keys:
        v = r.get(k, "")
        if v not in ("", "NA", None):
            return float(v)
    return 0.0


def rating(c, a, y, t, i):
    if not a:
        return 0.0
    k = lambda x: max(0.0, min(2.375, x))
    return (k((c / a - .3) * 5) + k((y / a - 3) * .25) + k(t / a * 20) + k(2.375 - i / a * 25)) / 6 * 100


def load(name):
    try:
        return json.load(open(os.path.join(OUT, name)))
    except (FileNotFoundError, ValueError):
        return None


def save(name, obj, rows=None):
    """Write only when something besides the 'updated' stamp changed.
    rows: name of a long list to write one item per line (small file, readable diffs)."""
    old = load(name)
    strip = lambda d: json.dumps({k: v for k, v in (d or {}).items() if k != "updated"}, sort_keys=True)
    if old is not None and strip(old) == strip(obj):
        print(f"{name}: no change")
        return
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        if rows:
            head = json.dumps({k: v for k, v in obj.items() if k != rows}, ensure_ascii=False)[:-1]
            f.write(head + f',"{rows}":[\n' + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":"))
                                                     for x in obj[rows]) + "\n]}\n")
        else:
            f.write(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")
    print(f"{name}: updated")


# ---------- shared lookups ----------
def short_date(d, weekday=False):
    m = ["Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."][d.month - 1]
    s = f"{m} {d.day}, {d.year}"
    return (d.strftime("%A") + ", " + s) if weekday else s


# nflverse keeps some stadiums under old names. Correct name by stadium and game date (YYYY-MM-DD).
RENAMES = {
    "BUF00": [("2020-08-01", "New Era Field"), ("2021-03-30", "Bills Stadium"), ("9999", "Highmark Stadium")],
    "HOU00": [("9999", "NRG Stadium")],
    "NOR00": [("2021-07-29", "Mercedes-Benz Superdome"), ("9999", "Caesars Superdome")],
    "CLE00": [("2023-01-01", "FirstEnergy Stadium"), ("2024-01-01", "Cleveland Browns Stadium"), ("9999", "Huntington Bank Field")],
    "JAX00": [("2023-03-01", "TIAA Bank Field"), ("9999", "EverBank Stadium")],
}


def stadium(g):
    for until, name in RENAMES.get(g.get("stadium_id", ""), []):
        if g["gameday"] < until:
            return name
    return g["stadium"]


def kickoff(t):
    h, m = map(int, t.split(":"))
    ap = "a.m." if h < 12 else "p.m."
    return f"{(h - 1) % 12 + 1}:{m:02d} {ap} ET"


def lum(hexcol):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def team_table():
    T = {}
    for r in get("teams/teams_colors_logos.csv"):
        cols = [c for c in (r["team_color"], r["team_color2"], r["team_color3"], r["team_color4"]) if c and c.startswith("#")]
        color = next((c for c in cols if 0.08 < lum(c) < 0.85), cols[0] if cols else "#888888")
        T[r["team_abbr"]] = {"name": r["team_name"], "nick": r["team_nick"], "color": color}
    return T


def result_for(g, team):
    """'W 27-13' from one team's point of view, or None if not played."""
    if g["home_score"] == "":
        return None
    hs, as_ = int(g["home_score"]), int(g["away_score"])
    me, them = (hs, as_) if g["home_team"] == team else (as_, hs)
    return ("W" if me > them else "L" if me < them else "T") + f" {me}-{them}"


def record(games, team):
    w = l = t = 0
    for g in games:
        r = result_for(g, team)
        if r:
            w += r[0] == "W"; l += r[0] == "L"; t += r[0] == "T"
    return f"{w}-{l}" + (f"-{t}" if t else "")


# ---------- Same-night stats for games nflverse hasn't posted yet ----------
# nflverse has final scores within the hour but player stats only overnight. Until a finished game's player stats are
# posted, use ESPN's free box score for the all-time ranks and the mountains. A game drops out of here as soon as
# nflverse has it, so the official numbers always win. Bills games are left out on purpose: Allen's own totals wait for
# the official stats, and the records watch holds on that game until then (see pending_game).
def espn_rows(game, by_espn):
    """One nflverse-style row per player with a pass, run or catch in this game."""
    req = urllib.request.Request("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=" + game["espn"],
                                 headers={"User-Agent": "notjoshingaround.com stats job"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return parse_box(json.loads(r.read().decode("utf-8")), game, by_espn)


def parse_box(j, game, by_espn):
    status = ((((j.get("header") or {}).get("competitions") or [{}])[0].get("status") or {}).get("type") or {})
    if status.get("completed") is False:
        return []
    want = {"passing": {"passingYards": "passing_yards", "passingTouchdowns": "passing_tds"},
            "rushing": {"rushingYards": "rushing_yards", "rushingTouchdowns": "rushing_tds"},
            "receiving": {"receivingTouchdowns": "receiving_tds"}}
    rows = {}
    for team in (j.get("boxscore") or {}).get("players", []):
        for grp in team.get("statistics", []):
            cols = want.get(grp.get("name"))
            if not cols:
                continue
            for a in grp.get("athletes", []):
                p = by_espn.get(str((a.get("athlete") or {}).get("id", "")))
                if not p:
                    print("same-night stats: no nflverse id for", (a.get("athlete") or {}).get("displayName"))
                    continue
                v = dict(zip(grp.get("keys") or [], a.get("stats") or []))
                row = rows.setdefault(p["gsis_id"], {
                    "player_id": p["gsis_id"], "player_display_name": p["display_name"], "position": p["position"],
                    "season": str(SEASON), "week": str(int(game["week"])), "game_id": game["game_id"],
                    "season_type": "REG" if game["game_type"] == "REG" else "POST",
                    "passing_yards": "0", "passing_tds": "0", "rushing_yards": "0", "rushing_tds": "0", "receiving_tds": "0"})
                for k, col in cols.items():
                    row[col] = str(int(v[k]))  # a missing or odd value raises: skip the game rather than save a wrong number
    return list(rows.values())


def same_night(week26, sched, max_days=4):
    """week26 plus unofficial rows for finished games it doesn't have yet. What was fetched is kept in
    unofficial-<season>.json, so one failed ESPN download can't make a player's total drop back."""
    have = {r.get("game_id") for r in week26}
    todo = [g for g in sched if g["season"] == str(SEASON) and g["home_score"] not in ("", "NA") and g.get("espn")
            and g["game_id"] not in have and BILLS not in (g["home_team"], g["away_team"])
            and (date.today() - date.fromisoformat(g["gameday"])).days <= max_days]
    kept = (load(f"unofficial-{SEASON}.json") or {}).get("games", {})
    games = {}
    if todo:
        by_espn = {p["espn_id"]: p for p in get("players/players.csv") if p.get("espn_id") not in ("", "NA", None)}
        for g in todo:
            rows = []
            try:
                rows = espn_rows(g, by_espn)
            except Exception as e:
                print("same-night stats unavailable for", g["game_id"], e)
            rows = rows or kept.get(g["game_id"])
            if rows:
                games[g["game_id"]] = rows
                print(f"same-night stats: {g['game_id']}, {len(rows)} players (ESPN, until nflverse posts it)")
    if games or kept:
        save(f"unofficial-{SEASON}.json", {"updated": date.today().isoformat(), "source": "ESPN box scores (unofficial)", "games": games})
    return week26 + [r for rows in games.values() for r in rows]


# ---------- 1. Allen's season ----------
def build_allen(week_rows, sched):
    by_game = {g["game_id"]: g for g in sched}
    rows = [r for r in week_rows if r["player_id"] == ALLEN and int(float(r["season"])) == SEASON]
    reg = sorted([r for r in rows if r["season_type"] == "REG"], key=lambda r: int(float(r["week"])))
    post = [r for r in rows if r["season_type"] == "POST"]
    if not reg:
        sys.exit("No regular-season rows for Josh Allen in the nflverse file.")
    games = []
    for r in reg:
        g = by_game.get(r["game_id"], {})
        home = g.get("home_team") == BILLS if g else None
        games.append({
            "week": int(float(r["week"])), "opp": r.get("opponent_team", ""),
            "date": g.get("gameday"), "home": home, "result": result_for(g, BILLS) if g else None,
            "started": g.get("home_qb_id" if home else "away_qb_id") == ALLEN if g else True,
            "cmp": int(num(r, "completions")), "att": int(num(r, "attempts")),
            "yds": int(num(r, "passing_yards")), "td": int(num(r, "passing_tds")),
            "int": int(num(r, "passing_interceptions", "interceptions")),
            "sk": int(num(r, "sacks_suffered", "sacks")),
            "rushAtt": int(num(r, "carries")), "rushYds": int(num(r, "rushing_yards")),
            "rushTD": int(num(r, "rushing_tds")), "recTD": int(num(r, "receiving_tds")),
            "fum": int(num(r, "fumbles_total")) or int(num(r, "sack_fumbles") + num(r, "rushing_fumbles") + num(r, "receiving_fumbles")),
            "fumLost": int(num(r, "fumbles_lost_total")) or int(num(r, "sack_fumbles_lost") + num(r, "rushing_fumbles_lost") + num(r, "receiving_fumbles_lost")),
        })
    keys = ("cmp", "att", "yds", "td", "int", "sk", "rushAtt", "rushYds", "rushTD", "recTD", "fum", "fumLost")
    n = {k: sum(g[k] for g in games) for k in keys}
    now = {"label": f"{SEASON}*", "g": len(games), "gs": sum(1 for g in games if g["started"]), **n,
           "rate": round(rating(n["cmp"], n["att"], n["yds"], n["td"], n["int"]), 1)}
    p = {"games": POST_BASE["games"] + len(post),
         "yds": POST_BASE["yds"] + int(sum(num(r, "passing_yards") for r in post)),
         "td": POST_BASE["td"] + int(sum(num(r, "passing_tds") for r in post)),
         "rushTD": POST_BASE["rushTD"] + int(sum(num(r, "rushing_tds") for r in post)),
         "rushAtt": POST_BASE["rushAtt"] + int(sum(num(r, "carries") for r in post)),
         "rushYds": POST_BASE["rushYds"] + int(sum(num(r, "rushing_yards") for r in post))}

    # this season's playoff line and game dates (the dates tell live.js a playoff game is official, so it isn't counted twice)
    pn = None
    if post:
        t = {k: int(sum(num(r, c) for r in post)) for k, c in (("cmp", "completions"), ("att", "attempts"), ("yds", "passing_yards"),
             ("td", "passing_tds"), ("int", "passing_interceptions"), ("sk", "sacks_suffered"), ("rushAtt", "carries"),
             ("rushYds", "rushing_yards"), ("rushTD", "rushing_tds"), ("recTD", "receiving_tds"))}
        t["fum"] = int(sum(num(r, "fumbles_total") or num(r, "sack_fumbles") + num(r, "rushing_fumbles") + num(r, "receiving_fumbles") for r in post))
        t["fumLost"] = int(sum(num(r, "fumbles_lost_total") or num(r, "sack_fumbles_lost") + num(r, "rushing_fumbles_lost") + num(r, "receiving_fumbles_lost") for r in post))
        pn = {"g": len(post), "gs": len(post), **t, "rate": round(rating(t["cmp"], t["att"], t["yds"], t["td"], t["int"]), 1)}
    pdates = [by_game[r["game_id"]]["gameday"] for r in post if r["game_id"] in by_game]

    old = load("allen-2026.json")
    if old and old.get("now"):
        o = old["now"]
        if now["g"] < o["g"] or now["yds"] < o["yds"] - 25 or now["td"] < o["td"] or now["rushTD"] < o["rushTD"]:
            sys.exit(f"New totals are lower than the saved ones ({now} vs {o}); refusing to overwrite.")
    last = games[-1]
    thru = f"Week {last['week']}" + (f" ({short_date(date.fromisoformat(last['date']))})" if last.get("date") else "")
    return {"updated": date.today().isoformat(), "source": "nflverse weekly player stats (play-by-play based)",
            "thru": thru, "now": now, "post": p, **({"postNow": pn} if pn else {}), "postDates": pdates, "games": games}


# ---------- 2. Next game ----------
def team_stats(team_rows, sched_reg):
    S = defaultdict(Counter)
    for r in team_rows:
        if r["season_type"] != "REG":
            continue
        t, o = r["team"], r["opponent_team"]
        S[t]["g"] += 1
        for k in ("passing_yards", "rushing_yards", "sacks_suffered", "def_sacks", "passing_interceptions", "def_interceptions"):
            S[t][k] += num(r, k)
        S[o]["pass_allowed"] += num(r, "passing_yards")
        S[o]["rush_allowed"] += num(r, "rushing_yards")
    for g in sched_reg:
        if g["home_score"] == "":
            continue
        h, a, hs, as_ = g["home_team"], g["away_team"], int(g["home_score"]), int(g["away_score"])
        S[h]["pf"] += hs; S[h]["pa"] += as_; S[a]["pf"] += as_; S[a]["pa"] += hs
    return S


CATS = [  # label, field, per-game?, better
    ("Points scored, per game", "pf", True, "high"),
    ("Points allowed, per game", "pa", True, "low"),
    ("Passing yards, per game", "passing_yards", True, "high"),
    ("Passing yards allowed, per game", "pass_allowed", True, "low"),
    ("Rushing yards, per game", "rushing_yards", True, "high"),
    ("Rushing yards allowed, per game", "rush_allowed", True, "low"),
    ("Sacks allowed, season", "sacks_suffered", False, "low"),
    ("Sacks, season", "def_sacks", False, "high"),
    ("Interceptions thrown, season", "passing_interceptions", False, "low"),
    ("Interceptions, season", "def_interceptions", False, "high"),
]


def compare(S, a, b):
    out = []
    teams = [t for t in S if S[t]["g"]]
    for label, f, pg, better in CATS:
        rate = {t: S[t][f] / S[t]["g"] for t in teams}
        def rank(t):  # 1 = best; ties share a rank
            v = rate[t]
            return 1 + sum(1 for x in teams if (rate[x] > v if better == "high" else rate[x] < v) and abs(rate[x] - v) > 1e-9)
        val = lambda t: round(rate[t]) if pg else int(S[t][f])
        out.append({"label": label, "better": better, "dec": 0,
                    "bills": {"v": val(a), "rank": rank(a)}, "opp": {"v": val(b), "rank": rank(b)}})
    return out


def line_score(pbp, game_id, teams):
    """[[q1,q2,q3,q4,(ot),final] per team] in the given team order, from play-by-play."""
    plays = [p for p in pbp if p["game_id"] == game_id]
    if not plays:
        return None
    home, away = plays[0]["home_team"], plays[0]["away_team"]
    end = {}
    for p in plays:
        q = int(float(p["qtr"] or 0))
        if q and p["total_home_score"] not in ("", "NA"):
            end[q] = (int(float(p["total_home_score"])), int(float(p["total_away_score"])))
    qs = sorted(end)
    prev = (0, 0); rows = {home: [], away: []}
    for q in qs:
        h, a = end[q]
        rows[home].append(h - prev[0]); rows[away].append(a - prev[1]); prev = (h, a)
    while len(rows[home]) < 4:
        rows[home].append(0); rows[away].append(0)
    if len(qs) > 5:  # several OT periods: fold into one
        rows[home] = rows[home][:4] + [sum(rows[home][4:])]; rows[away] = rows[away][:4] + [sum(rows[away][4:])]
    rows[home].append(prev[0]); rows[away].append(prev[1])
    return [rows[t] for t in teams]


def lines_for(rows, team, skip=None):
    """Short stat lines for one team's top performers in one game."""
    rows = [r for r in rows if r["team"] == team and r["player_id"] != skip]
    out = []
    for r in sorted(rows, key=lambda r: -num(r, "attempts")):
        if num(r, "attempts") >= 10:
            out.append(f"{r['player_display_name']}: {int(num(r,'completions'))}-{int(num(r,'attempts'))}, {int(num(r,'passing_yards'))} yds, "
                       f"{int(num(r,'passing_tds'))} TD, {int(num(r,'passing_interceptions'))} INT")
    for r in sorted(rows, key=lambda r: -num(r, "rushing_yards"))[:2]:
        if num(r, "carries") >= 3 and num(r, "attempts") < 10:
            td = int(num(r, "rushing_tds"))
            out.append(f"{r['player_display_name']}: {int(num(r,'carries'))} carries, {int(num(r,'rushing_yards'))} yds" + (f", {td} TD" if td else ""))
    for r in sorted(rows, key=lambda r: -num(r, "receiving_yards"))[:3]:
        if num(r, "receptions") >= 1:
            td = int(num(r, "receiving_tds"))
            out.append(f"{r['player_display_name']}: {int(num(r,'receptions'))} rec, {int(num(r,'receiving_yards'))} yds" + (f", {td} TD" if td else ""))
    return out


def allen_line(r):
    c, a, y, t, i = (int(num(r, k)) for k in ("completions", "attempts", "passing_yards", "passing_tds", "passing_interceptions"))
    sk = int(num(r, "sacks_suffered"))
    car, ry, rt = int(num(r, "carries")), int(num(r, "rushing_yards")), int(num(r, "rushing_tds"))
    s = f"{c}-{a}, {y} yds, {t} TD, {i} INT, {sk} sack{'s' if sk != 1 else ''}, {rating(c, a, y, t, i):.1f} rating."
    if car:
        s += f" {car} carr{'ies' if car != 1 else 'y'}, {ry} yd{'s' if abs(ry) != 1 else ''}" + (f", {rt} TD" if rt else "") + "."
    return s


def build_matchup(sched, team_rows, week26, inj, T, overrides):
    canon = lambda t: SAME.get(t, t)
    bills_all = [g for g in sched if BILLS in (g["home_team"], g["away_team"])]
    cur = sorted([g for g in bills_all if g["season"] == str(SEASON)], key=lambda g: (g["gameday"], g["gametime"]))
    nxt = next((g for g in cur if g["home_score"] == ""), None)
    old = load("matchup.json")
    if nxt is None:
        print("matchup: no upcoming Bills game in the schedule; keeping the current page")
        return old
    home = nxt["home_team"] == BILLS
    opp = nxt["away_team"] if home else nxt["home_team"]
    reg26 = [g for g in sched if g["season"] == str(SEASON) and g["game_type"] == "REG"]
    S = team_stats(team_rows, reg26)
    ov = overrides.get("games", {}).get(nxt["game_id"], {})
    when = date.fromisoformat(nxt["gameday"])
    host = T.get(nxt["home_team"], {})
    city = CITY.get(nxt["home_team"], host.get("name", "").replace(" " + host.get("nick", ""), "")) if nxt["location"] != "Neutral" else ""
    gtype = nxt["game_type"]
    label = f"Week {nxt['week']}" if gtype == "REG" else {"WC": "Wild Card round", "DIV": "Divisional round", "CON": "AFC Championship", "SB": "Super Bowl"}.get(gtype, gtype)

    # Allen as the Bills' starter against this franchise, regular season
    vs_games = [g for g in bills_all if canon(g["home_team"] if g["away_team"] == BILLS else g["away_team"]) == opp
                and g["home_score"] != "" and int(g["season"]) >= 2018
                and g["home_qb_id" if g["home_team"] == BILLS else "away_qb_id"] == ALLEN]
    reuse = old if old and old.get("gameId") == nxt["game_id"] and old.get("history") else None
    seasons = sorted({int(g["season"]) for g in vs_games if int(g["season"]) < SEASON})
    ids = {g["game_id"] for g in vs_games}
    if reuse:  # same game as last run: Allen's older games are already saved, box scores too
        hist_rows = reuse["history"]["rows"]
    else:      # new opponent: read past seasons once
        hist_rows = []
        for y in seasons:
            hist_rows += [{k: r[k] for k in r if k in KEEP} for r in get(f"stats_player/stats_player_week_{y}.csv")
                          if r.get("game_id") in ids]
    history = {"rows": [r for r in hist_rows if r["player_id"] == ALLEN]}
    allrows = hist_rows + [{k: r[k] for k in r if k in KEEP} for r in week26 if r.get("game_id") in ids]
    reg_ids = {g["game_id"] for g in vs_games if g["game_type"] == "REG"}
    me = [r for r in allrows if r["player_id"] == ALLEN and r["game_id"] in reg_ids]
    s = lambda k: int(sum(num(r, k) for r in me))
    wins = sum(1 for g in vs_games if g["game_id"] in reg_ids and result_for(g, BILLS)[0] == "W")
    losses = sum(1 for g in vs_games if g["game_id"] in reg_ids and result_for(g, BILLS)[0] == "L")
    allen_vs = {"wins": wins, "losses": losses, "games": len(reg_ids), "cmp": s("completions"), "att": s("attempts"),
                "yds": s("passing_yards"), "td": s("passing_tds"), "int": s("passing_interceptions"), "sacks": s("sacks_suffered"),
                "rushAtt": s("carries"), "rushYds": s("rushing_yards"), "rushTD": s("rushing_tds"),
                "rating": round(rating(s("completions"), s("attempts"), s("passing_yards"), s("passing_tds"), s("passing_interceptions")), 1)}
    post = [g for g in vs_games if g["game_type"] != "REG"]
    allen_vs["postWins"] = sum(1 for g in post if result_for(g, BILLS)[0] == "W")
    allen_vs["postLosses"] = sum(1 for g in post if result_for(g, BILLS)[0] == "L")

    # Box scores of the three most recent meetings (Allen starts, regular season or playoffs)
    recent = sorted(vs_games, key=lambda g: g["gameday"], reverse=True)[:3]
    boxes = []
    cached = {b.get("gameId"): b for b in (old or {}).get("boxscores", []) if b.get("gameId")}
    pbp_by_season = {}
    for g in recent:
        if g["game_id"] in cached:
            boxes.append(cached[g["game_id"]]); continue
        y = int(g["season"])
        if y not in pbp_by_season:
            try:
                pbp_by_season[y] = [{k: p[k] for k in ("game_id", "qtr", "home_team", "away_team", "total_home_score", "total_away_score")}
                                    for p in get(f"pbp/play_by_play_{y}.csv.gz", gz=True)]
            except Exception as e:
                print("pbp unavailable:", e); pbp_by_season[y] = []
        order = [g["away_team"], g["home_team"]]
        line = line_score(pbp_by_season[y], g["game_id"], order) or [[int(g["away_score"])], [int(g["home_score"])]]
        grows = [r for r in allrows if r["game_id"] == g["game_id"]]
        me_r = next((r for r in grows if r["player_id"] == ALLEN), None)
        d = date.fromisoformat(g["gameday"])
        hostg = T.get(g["home_team"], {})
        boxes.append({
            "gameId": g["game_id"], "date": short_date(d),
            "site": stadium(g) + ("" if g["location"] == "Neutral" else ", " + CITY.get(g["home_team"], hostg.get("name", "").replace(" " + hostg.get("nick", ""), ""))),
            "week": f"Week {g['week']}" if g["game_type"] == "REG" else "Playoffs",
            "teams": [T.get(canon(t), {}).get("nick", t) if canon(t) == opp else "Bills" for t in order],
            "line": line,
            "allen": allen_line(me_r) if me_r else "",
            "bills": lines_for(grows, BILLS, skip=ALLEN),
            "opp": lines_for(grows, g["away_team"] if g["home_team"] == BILLS else g["home_team"]),
            "source": "nflverse"})

    # Series: all-time baseline from overrides (if known) plus every game since, else since 1999
    meet = [g for g in bills_all if canon(g["home_team"] if g["away_team"] == BILLS else g["away_team"]) == opp
            and g["home_score"] != "" and g["game_type"] == "REG"]
    base = overrides.get("series", {}).get(opp)
    nick = T[opp]["nick"]
    if base:
        later = [g for g in meet if int(g["season"]) > base["thru"]]
        w = base["w"] + sum(result_for(g, BILLS)[0] == "W" for g in later)
        l = base["l"] + sum(result_for(g, BILLS)[0] == "L" for g in later)
        t = base.get("t", 0) + sum(result_for(g, BILLS)[0] == "T" for g in later)
        lead = "Bills lead" if w > l else f"{nick} lead" if l > w else "The series is tied"
        hi, lo = max(w, l), min(w, l)
        summary = f"{lead} the regular-season series {hi}-{lo}" + (f"-{t}" if t else "") + "."
    else:
        w = sum(result_for(g, BILLS)[0] == "W" for g in meet); l = sum(result_for(g, BILLS)[0] == "L" for g in meet)
        summary = f"Bills are {w}-{l} against the {nick} in the regular season since 1999."
    last = max([g for g in bills_all if canon(g["home_team"] if g["away_team"] == BILLS else g["away_team"]) == opp
                and g["home_score"] != ""], key=lambda g: g["gameday"], default=None)
    last_txt = ""
    if last:
        bs = int(last["home_score"] if last["home_team"] == BILLS else last["away_score"])
        os_ = int(last["away_score"] if last["home_team"] == BILLS else last["home_score"])
        a, b = (("Bills", bs), (nick, os_)) if bs >= os_ else ((nick, os_), ("Bills", bs))
        last_txt = f"Last meeting: {short_date(date.fromisoformat(last['gameday']))}, {a[0]} {a[1]}, {b[0]} {b[1]}."

    # Injury report for this game's week
    wk = int(nxt["week"])
    STATUS = {"Did Not Participate In Practice": "DNP", "Limited Participation in Practice": "Limited",
              "Full Participation in Practice": "Full"}
    def injuries(team):
        rows = [r for r in inj if r["team"] == team and int(float(r["week"])) == wk and r["season_type"] == nxt["game_type"].replace("WC", "POST").replace("DIV", "POST").replace("CON", "POST").replace("SB", "POST")]
        out = []
        for r in rows:
            game = r.get("report_status", "")
            prac = STATUS.get(r.get("practice_status", ""), r.get("practice_status", ""))
            hurt = r.get("report_primary_injury") or r.get("practice_primary_injury") or ""
            if not game and prac == "Full":
                continue
            out.append({"name": r["full_name"], "pos": r["position"], "injury": hurt, "status": game or prac,
                        "game": bool(game)})
        order = {"Inactive": 0, "Out": 0, "Doubtful": 1, "Questionable": 2, "DNP": 3, "Limited": 4}
        return sorted(out, key=lambda x: (order.get(x["status"], 5), x["name"]))
    bi, oi = injuries(BILLS), injuries(opp)
    any_game = any(x["game"] for x in bi + oi)

    oppseason = []
    for g in [g for g in reg26 if opp in (g["home_team"], g["away_team"]) and g["home_score"] != ""]:
        o = g["away_team"] if g["home_team"] == opp else g["home_team"]
        oppseason.append({"week": int(g["week"]), "opp": T.get(o, {}).get("nick", o), "home": g["home_team"] == opp,
                          "result": result_for(g, opp)})

    return {
        "updated": date.today().isoformat(), "gameId": nxt["game_id"], "week": int(nxt["week"]), "label": label,
        "bills": {"name": T[BILLS]["name"], "record": record(reg26_for(reg26, BILLS), BILLS)},
        "opp": {"name": T[opp]["name"], "abbr": opp, "nick": nick, "record": record(reg26_for(reg26, opp), opp)},
        "home": home, "gameday": nxt["gameday"], "date": short_date(when, weekday=True), "time": kickoff(nxt["gametime"]),
        "venue": stadium(nxt) + (f", {city}" if city else ""), "tv": ov.get("tv", ""), "analyst": ov.get("analyst", ""),
        "series": {"summary": summary, "last": last_txt},
        "injuries": {"week": wk, "bills": bi, "opp": oi,
                     "note": ("Game status (Out, Doubtful, Questionable) is from the final injury report. " if any_game else
                              "Practice participation this week; game status (Out, Doubtful, Questionable) is added when the final report comes out, usually Friday. ")
                             + "Full participants without a game status are not listed."},
        "allenVs": allen_vs, "boxscores": boxes, "history": history,
        "sources": "Schedule, results, team stats, player stats and injury reports: nflverse (free, open NFL data). Updated automatically.",
        "teamStats": {"asOf": short_date(date.today()), "note": f"{SEASON} regular season. Averages are per game, rounded to whole numbers; sacks and interceptions are season totals. Rank is out of 32 NFL teams (1 = best) and is based on the per-game rate, since some teams have played more games than others.",
                      "cats": compare(S, BILLS, opp)},
        "colors": {"bills": T[BILLS]["color"], "opp": T[opp]["color"]},
        "oppSeason": oppseason,
    }


KEEP = {"player_id", "player_display_name", "team", "game_id", "completions", "attempts", "passing_yards", "passing_tds",
        "passing_interceptions", "sacks_suffered", "carries", "rushing_yards", "rushing_tds", "receptions",
        "receiving_yards", "receiving_tds"}


def reg26_for(reg26, team):
    return [g for g in reg26 if team in (g["home_team"], g["away_team"])]


# ---------- 3. NFL all-time ranks ----------
def build_ranks(week26, sched):
    """Retired players' totals stay fixed; active players add their 2026 numbers as they happen."""
    cfg = json.load(open(os.path.join(HERE, "nfl_ranks_base.json")))
    add = defaultdict(Counter)
    for r in week26:
        if r["season_type"] == "REG":
            for k in ("passing_yards", "passing_tds", "rushing_tds", "receiving_tds"):
                add[r["player_id"]][k] += num(r, k)
    pick = {"Career passing yards": lambda c: c["passing_yards"], "Career passing touchdowns": lambda c: c["passing_tds"],
            "Career rushing touchdowns": lambda c: c["rushing_tds"],
            "Career total touchdowns": lambda c: c["passing_tds"] + c["rushing_tds"] + c["receiving_tds"]}
    lists, act_names = {}, {}
    for title, spec in cfg["lists"].items():
        vals = list(spec["fixed"])
        for a in spec["active"]:
            v = int(a["base"] + pick[title](add[a["id"]]))
            vals.append(v)
            act_names.setdefault(title, {}).setdefault(str(v), []).append(a["name"])  # so the records watch can name active players
        lists[title] = sorted(vals, reverse=True)

    # QB wins as the starter: retired QBs fixed, anyone who started since 2025 counted live from results.
    wb = json.load(open(os.path.join(HERE, "wins_base.json")))
    active = {g[s + "_qb_id"] for g in sched if int(g["season"]) >= 2025 for s in ("home", "away") if g[s + "_qb_id"]}
    reg, post = Counter(), Counter()
    for g in sched:
        if g["home_score"] == "":
            continue
        hs, as_ = int(g["home_score"]), int(g["away_score"])
        for side, me, op in (("home", hs, as_), ("away", as_, hs)):
            q = g[side + "_qb_id"]
            if q in active and me > op:
                (reg if g["game_type"] == "REG" else post)[q] += 1
    lists["Career wins"] = sorted(wb["regular"] + [v for q, v in reg.items() if q != ALLEN], reverse=True)
    lists["Playoff wins"] = sorted(wb["post"] + [v for q, v in post.items() if q != ALLEN], reverse=True)
    lists["Games with a passing & rushing TD"] = list(wb["bothGamesFixed"])
    W = json.load(open(os.path.join(HERE, "watch_base.json")))["qbRushYds"]
    lists["QB rushing yards"] = sorted([q["v"] for q in W["fixed"]] + [int(a["base"] + sum(num(r, "rushing_yards") for r in week26
                                        if r["player_id"] == a["id"] and r["season_type"] == "REG")) for a in W["active"]], reverse=True)
    both = 50 + sum(1 for r in week26 if r["player_id"] == ALLEN and r["season_type"] == "REG"
                    and num(r, "passing_tds") >= 1 and num(r, "rushing_tds") >= 1)
    allen = {"wins": reg[ALLEN], "postWins": post[ALLEN], "both": both,
             "afcEast": wb["afcEast"]}
    return {"updated": date.today().isoformat(), "asOf": short_date(date.today()), "lists": lists, "allen": allen, "names": act_names}


# ---------- Late injury report additions (stats-data/injury-adds.json) ----------
# nflverse's injury feed stops at Friday's final report, so a Saturday addition (a player added as Questionable the
# day before the game) never shows up. injury-adds.json holds those by hand, and editing it never redeploys the site:
#   {"gameId": "...", "bills": [{"name": "...", "pos": "...", "injury": "...", "status": "Questionable"}], "opp": [...]}
# A listed player replaces his row from the feed (or is added). Ignored once the next game comes up.
def apply_injury_adds(m, adds):
    if not adds or adds.get("gameId") != m.get("gameId"):
        return
    order = {"Inactive": 0, "Out": 0, "Doubtful": 1, "Questionable": 2, "DNP": 3, "Limited": 4}
    for side in ("bills", "opp"):
        L = adds.get(side) or []
        if not L:
            continue
        keys = {pname(x["name"]) for x in L}
        rows = [x for x in m["injuries"][side] if pname(x["name"]) not in keys]
        rows += [{"name": x["name"], "pos": x.get("pos", ""), "injury": x.get("injury", ""),
                  "status": x.get("status", "Questionable"), "game": True} for x in L]
        m["injuries"][side] = sorted(rows, key=lambda x: (order.get(x["status"], 5), x["name"]))


# ---------- Official gameday inactives (stats-data/inactives.json) ----------
# Teams post their inactives about 90 minutes before kickoff; nflverse never has them. inactives.json holds them:
#   {"gameId": "...", "bills": {"posted": "6:44 p.m. ET", "source": "...", "players": [{"name": "...", "pos": "..."}]},
#    "opp": {...}}
# Once a team's list is in, its injury report turns into the official word: listed players are Inactive, players who
# were on the report but are not on the list are Active (anyone already Out stays Out), and healthy scratches are added.
def apply_inactives(m, ia):
    if not ia or ia.get("gameId") != m.get("gameId"):
        return
    inj = m["injuries"]; posted = {}
    for side in ("bills", "opp"):
        t = ia.get(side) or {}
        L = t.get("players") or []
        if not L:
            continue
        posted[side] = {"posted": t.get("posted", ""), "source": t.get("source", "")}
        key = {pname(x["name"]): x for x in L}
        seen = set(); rows = []
        for x in inj[side]:
            k = pname(x["name"])
            if k in key:
                seen.add(k); rows.append(dict(x, status="Inactive", game=True, was=x["status"]))
            elif x["status"] == "Out":
                rows.append(x)
            else:
                rows.append(dict(x, status="Active", game=True, was=x["status"]))
        for k, x in key.items():
            if k not in seen:
                rows.append({"name": x["name"], "pos": x.get("pos", ""), "injury": x.get("injury", ""), "status": "Inactive", "game": True})
        order = {"Inactive": 0, "Out": 1, "Active": 2}
        inj[side] = sorted(rows, key=lambda x: (order.get(x["status"], 3), x["name"]))
    if posted:
        inj["inactives"] = posted
        inj["note"] = ("Official gameday inactives, posted by the teams about 90 minutes before kickoff, replace the injury report. "
                       "Active = was on the injury report but is playing. ")


# ---------- 4. Records watch (Next game page) ----------
def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def add_extra_watch(w, allen, extra, wins=None):
    """Records added by hand in watch-extra.json (stats-data branch), each {title, k, target, goal, done, detail?, ctx?, top?}.
    k is a career stat (passTD, rushTD, totalTD, passYds, rushYds, cmp = completions) or "win" (career regular-season wins as the starter);
    target is the career total that sets the mark. A "win" item is listed only when a win in the next game reaches it.
    The item counts down live like the others, and drops off on its own once his official total reaches the target."""
    if not extra or not extra.get("items"):
        return
    A, now = json.load(open(os.path.join(HERE, "watch_base.json")))["allen"], allen["now"]
    cur = {"passYds": A["passYds"] + now["yds"], "passTD": A["passTD"] + now["td"], "rushTD": A["rushTD"] + now["rushTD"],
           "rushYds": A["rushYds"] + now["rushYds"]}
    cur["totalTD"] = cur["passTD"] + cur["rushTD"] + A["recTD"] + now.get("recTD", 0)
    if A.get("cmp") is not None:
        cur["cmp"] = A["cmp"] + now.get("cmp", 0)
    unit = {"passYds": ("passing yard", "passing yards"), "passTD": ("passing TD", "passing TDs"),
            "rushYds": ("rushing yard", "rushing yards"), "rushTD": ("rushing TD", "rushing TDs"), "totalTD": ("total TD", "total TDs"),
            "cmp": ("completion", "completions")}
    if wins is not None:
        cur["win"] = wins
    add = []
    for x in extra["items"]:
        k = x.get("k")
        if k == "win" and k in cur and x.get("target") is not None:
            if int(x["target"]) - cur["win"] == 1:  # one game adds at most one win
                it = {"title": x["title"], "k": "win", "need": 1, "goal": x["goal"], "done": x["done"],
                      "detail": (x.get("detail") or f"A win {x['goal']}.").replace("{have}", str(cur["win"]))}
                if x.get("ctx"):
                    it["ctx"] = x["ctx"]
                add.append((x.get("top", True), it))
            continue
        if k not in cur or x.get("target") is None:
            continue
        need = int(x["target"]) - cur[k]
        if need <= 0:
            continue  # already his (official numbers)
        it = {"title": x["title"], "k": k, "need": need, "goal": x["goal"], "done": x["done"],
              "detail": x.get("detail") or f"Needs {need:,} {unit[k][0] if need == 1 else unit[k][1]} {x['goal']}. He has {cur[k]:,}."}
        it["detail"] = it["detail"].replace("{need}", f"{need:,}").replace("{have}", f"{cur[k]:,}")
        add.append((x.get("top", True), it))
    w["items"] = [i for t, i in add if t] + w.get("items", []) + [i for t, i in add if not t]


def build_watch(allen, ranks, week26, m):
    """Records Allen can realistically reach in the next game: only marks within his best single game."""
    W = json.load(open(os.path.join(HERE, "watch_base.json")))
    A, now, post = W["allen"], allen["now"], allen.get("post", {})
    hi = dict(A["highs"])
    for g in allen["games"]:  # a new career high widens the range
        hi["passYds"] = max(hi["passYds"], g["yds"]); hi["passTD"] = max(hi["passTD"], g["td"])
        hi["rushYds"] = max(hi["rushYds"], g["rushYds"]); hi["rushTD"] = max(hi["rushTD"], g["rushTD"])
        hi["totalTD"] = max(hi["totalTD"], g["td"] + g["rushTD"] + g.get("recTD", 0))
    cur = {"passYds": A["passYds"] + now["yds"], "passTD": A["passTD"] + now["td"], "rushTD": A["rushTD"] + now["rushTD"],
           "rushYds": A["rushYds"] + now["rushYds"]}
    cur["totalTD"] = cur["passTD"] + cur["rushTD"] + A["recTD"] + now.get("recTD", 0)
    nick = m["opp"]["nick"]
    items = []  # (difficulty 0-1, title, detail, live) -- live: what the page needs to count down during the game
    # live keys: k = stat (passTD, rushTD, passYds, rushYds, totalTD, both, win); need = amount in this game for the
    # first mark, goal/done = text before/after it; need2/goal2/done2 = an optional second mark; ctx = a line that stays true.
    unit = {"passYds": ("passing yard", "passing yards"), "passTD": ("passing TD", "passing TDs"),
            "rushYds": ("rushing yard", "rushing yards"), "rushTD": ("rushing TD", "rushing TDs"), "totalTD": ("total TD", "total TDs")}
    def needs(k, n):
        return f"Needs {n:,} {unit[k][0] if n == 1 else unit[k][1]} (career high in a game: {hi[k]:,})."

    # Bills record: passing TDs, regular season + playoffs
    combo = cur["passTD"] + post.get("td", 0)
    kelly = W["bills"]["comboPassTD"]
    if combo <= kelly["v"]:
        n = kelly["v"] + 1 - combo
        if n <= hi["passTD"]:
            items.append((n / hi["passTD"], "Bills record: passing TDs, regular season + playoffs",
                          f"{needs('passTD', n)} He has {combo}; {kelly['name']} has {kelly['v']}.",
                          {"k": "passTD", "need": n, "goal": f"to pass {kelly['name']} ({kelly['v']}) for the Bills record",
                           "done": f"Bills record! He passed {kelly['name']} ({kelly['v']})."}))

    # QB rushing yards: next 1,000-yard milestone and the next QB ahead
    qbs = list(W["qbRushYds"]["fixed"])
    for a in W["qbRushYds"]["active"]:
        qbs.append({"name": a["name"], "v": int(a["base"] + sum(num(r, "rushing_yards") for r in week26
                                                         if r["player_id"] == a["id"] and r["season_type"] == "REG"))})
    mile = (cur["rushYds"] // 1000 + 1) * 1000
    n = mile - cur["rushYds"]
    if n <= hi["rushYds"]:
        club = sorted([q for q in qbs if q["v"] >= mile], key=lambda q: -q["v"])
        names = ", ".join(q["name"] for q in club[:-1]) + (" and " if len(club) > 1 else "") + (club[-1]["name"] if club else "")
        club_txt = f"He'd be the {ordinal(len(club) + 1)} QB ever to reach it" + (f", joining {names}." if club else ".")
        items.append((n / hi["rushYds"], f"{mile:,} career rushing yards", f"{needs('rushYds', n)} {club_txt}",
                      {"k": "rushYds", "need": n, "goal": f"to reach {mile:,}", "ctx": club_txt,
                       "done": f"He reached {mile:,} career rushing yards, the {ordinal(len(club) + 1)} QB ever to get there."}))
    ahead = sorted([q for q in qbs if q["v"] > cur["rushYds"]], key=lambda q: q["v"])
    if ahead and ahead[0]["v"] + 1 - cur["rushYds"] <= hi["rushYds"]:
        q = ahead[0]; n = q["v"] + 1 - cur["rushYds"]
        nxt = [{"who": f"{x['name']} ({x['v']:,})", "tie": x["v"] - cur["rushYds"], "pass": x["v"] + 1 - cur["rushYds"]} for x in ahead[1:4]]
        items.append((n / hi["rushYds"], "NFL career rushing yards by a QB", f"{needs('rushYds', n)} Passes {q['name']} ({q['v']:,}).",
                      {"k": "rushYds", "need": n, "goal": f"to pass {q['name']} ({q['v']:,})", "done": f"He passed {q['name']} ({q['v']:,}).",
                       "next": nxt}))

    # His NFL record: games with a passing TD and a rushing TD
    both = A["bothGamesReg"] + sum(1 for g in allen["games"] if g["td"] >= 1 and g["rushTD"] >= 1)
    nx = W["bothGamesNext"]
    items.append((0.34, "NFL record: games with a passing TD and a rushing TD",
                  f"Needs at least one of each to extend his record to {both + 1} (regular season). Next closest: {nx['name']}, {nx['v']}.",
                  {"k": "both", "need": 1, "goal": f"to extend his record to {both + 1}", "ctx": f"Next closest: {nx['name']}, {nx['v']}.",
                   "done": f"Record extended to {both + 1} games (regular season). Next closest: {nx['name']}, {nx['v']}."}))

    # NFL all-time leader lists
    # Former Bills on the career leader lists near Allen's range get named as such in the Records watch
    BILLS_ALUMNI = {"Jim Kelly": "Bills legend", "Drew Bledsoe": "former Bills QB", "Thurman Thomas": "Bills legend",
                    "Andre Reed": "Bills legend", "Doug Flutie": "former Bills QB", "Joe Ferguson": "former Bills QB",
                    "Jack Kemp": "former Bills QB", "Ryan Fitzpatrick": "former Bills QB", "Fred Jackson": "former Bill",
                    "Marshawn Lynch": "former Bill", "Willis McGahee": "former Bill", "Terrell Owens": "former Bill",
                    "Eric Moulds": "former Bill", "Cookie Gilchrist": "former Bill", "Travis Henry": "former Bill"}
    def rank_name(title, v):  # retired players from watch_base.json, active players from the live leader lists; ties joined
        n = [x for x in [W["names"].get(title, {}).get(str(v))] if x] + sorted(ranks.get("names", {}).get(title, {}).get(str(v), []))
        return " and ".join(n) if n else None
    keymap = {"Career passing touchdowns": "passTD", "Career rushing touchdowns": "rushTD",
              "Career passing yards": "passYds", "Career total touchdowns": "totalTD"}
    for title, L in ranks["lists"].items():
        if title not in keymap:
            continue
        k = keymap[title]; me = cur[k]
        above = sorted({v for v in L if v > me})
        if not above:
            continue
        v = above[0]; tie = v - me
        if tie > hi[k]:
            continue
        spot = 1 + sum(1 for x in L if x > v)
        who = rank_name(title, v)
        tied = sum(1 for x in L if x == v)
        label = f"{who} ({v:,})" if who else f"{v:,}"
        if who in BILLS_ALUMNI:
            label = f"{BILLS_ALUMNI[who]} {label}"
        detail = f"{needs(k, tie)} Ties {label} for No. {spot}"
        them = 'them' if tied > 1 else ('him' if who else 'that mark')
        live = {"k": k, "need": tie, "goal": f"to tie {label} for No. {spot}", "done": f"He tied {label} for No. {spot}."}
        nxt = []  # the next names up the list, for "Next up" once he passes this one
        for rv in above[1:4]:
            rw = rank_name(title, rv); rs = 1 + sum(1 for x in L if x > rv)
            lbl = next((BILLS_ALUMNI[n] + " " for n in BILLS_ALUMNI if rw and rw == n), "")  # "Bills legend Jim Kelly"
            nxt.append({"who": f"{lbl}{rw} ({rv:,})" if rw else f"the No. {rs} mark ({rv:,})", "spot": rs, "tie": rv - me, "pass": rv + 1 - me})
        live["next"] = nxt
        if tie + 1 <= hi[k]:
            detail += f"; {tie + 1:,} passes {them}"
        # A former Bill right behind this name gets called out too (e.g. Blanda 236, then Jim Kelly 237)
        bill = next((n for n in BILLS_ALUMNI if nxt and n in nxt[0]["who"]), None)
        if bill and nxt[0]["tie"] <= hi[k]:
            nb = nxt[0]; last = bill.split()[-1]
            if nb["tie"] == tie + 1 and tie + 1 <= hi[k]:
                detail += f" and ties {nb['who']} for No. {nb['spot']}"
            else:
                detail += f"; {nb['tie']:,} ties {nb['who']} for No. {nb['spot']}"
            if nb["pass"] <= hi[k]:
                detail += f"; {nb['pass']:,} passes {last}"
            live["bill"] = {"who": nb["who"], "label": BILLS_ALUMNI[bill], "spot": nb["spot"], "tie": nb["tie"], "pass": nb["pass"]}
        live.update({"need2": tie + 1, "goal2": f"to pass {them}", "done2": f"He passed {label} and moved up to No. {spot}."})
        items.append((tie / hi[k], f"NFL career {title.split('Career ')[1]}", detail + ".", live))

    # NFL record: most regular-season wins as the starter in a QB's first 9 seasons (2026 is Allen's 9th).
    # His career wins are all in his first 9 seasons this year; listed once a win would at least tie the record.
    F9 = W.get("winsFirst9")
    if F9 and F9.get("season") == SEASON and ranks.get("allen", {}).get("wins") is not None:
        wn, R, nx = ranks["allen"]["wins"], F9["record"], F9["next"]
        rec = f"{R['name']} ({R['v']}, {R['years']})"
        sec = (f"{R['name']} is 2nd with {R['v']} ({R['years']})." if wn > R["v"] else
               f"{nx['name']} is next with {nx['v']} ({nx['years']}).")
        if wn + 1 >= R["v"]:
            if wn > R["v"]:
                detail = f"He has {wn} regular-season wins in his first 9 seasons, the NFL record. A win extends it to {wn + 1}."
                goal = f"extends his record to {wn + 1}"
                done = f"Win! He extends his NFL record to {wn + 1} regular-season wins in a QB's first 9 seasons. {sec}"
                wst = "A win extends his record for most regular-season wins by a QB in his first 9 seasons"
                wsl = f"Now {wn} · {sec[:-1]}"
            elif wn == R["v"]:
                detail = (f"He has {wn} regular-season wins as a starter in his first 9 seasons, tied with {R['name']} ({R['years']}) "
                          f"for the most ever. A win makes it {wn + 1} and the record is his alone.")
                goal = f"makes it {wn + 1}, passing {rec} for the most regular-season wins by a QB in his first 9 seasons"
                done = (f"Win! That's {wn + 1} regular-season wins in his first 9 seasons, passing {rec} "
                        f"for the most by any QB in NFL history.")
                wst = "A win breaks the record for most regular-season wins by a QB in his first 9 seasons"
                wsl = f"Now {wn}, tied with {R['name']} ({R['years']})"
            else:
                detail = f"He has {wn} regular-season wins in his first 9 seasons. A win ties {rec} for the most by any QB."
                goal = f"ties {rec} for the most regular-season wins by a QB in his first 9 seasons"
                done = f"Win! That's {wn + 1}, tying {rec} for the most regular-season wins by a QB in his first 9 seasons."
                wst = "A win ties the record for most regular-season wins by a QB in his first 9 seasons"
                wsl = f"Now {wn} · {R['name']} has the record with {R['v']}"
            items.append((0.3, "NFL record: most wins by a QB in his first 9 seasons", detail,
                          {"k": "win", "need": 1, "goal": goal, "ctx": sec, "done": done,
                           "st": "Most regular-season wins by a QB in his first 9 seasons", "sb": str(wn + 1),
                           "sk": "Wins as a starter, 2018-26", "sl": sec[:-1],
                           "wst": wst, "wsb": str(wn + 1), "wsk": f"Josh Allen vs the {nick} today", "wsl": wsl}))

    # Record against this opponent
    v = m.get("allenVs", {})
    if v.get("games"):
        w1, l1 = v["wins"] + 1, v["losses"]
        try:  # hand-entered in data/overrides.json "vsBest": best career win % vs this team (min games) and the runner-up
            best = json.load(open(os.path.join(REPO, "data", "overrides.json"))).get("vsBest", {}).get(m.get("opp", {}).get("abbr"))
        except Exception:
            best = None
        if best and best.get("playoffs"):  # count playoff games too
            g0, w0, l0 = v["games"] + v.get("postWins", 0) + v.get("postLosses", 0), v["wins"] + v.get("postWins", 0), v["losses"] + v.get("postLosses", 0)
        else:
            g0, w0, l0 = v["games"], v["wins"], v["losses"]
        if best and g0 + 1 >= best.get("min", 0):
            P = lambda w, l: f"{int(w * 1000 / (w + l) + 0.5) / 10:.1f}%"  # round half up (13-3 = 81.3%)
            w1, l1 = w0 + 1, l0
            crit = f"min. {best['min']} games" + (", incl. playoffs" if best.get("playoffs") else "")
            nb = best["next"]; npct = P(nb["w"], nb["l"]); holds = g0 >= best["min"]
            ctx = f"{nb['name']} is 2nd: {nb['w']}-{nb['l']} ({npct})."
            lead = f"extending his league-leading career win percentage against the {nick} to {P(w1, l1)}" if holds \
                else f"the best career win percentage against the {nick} by any QB: {P(w1, l1)}"
            items.append((0.5, f"Record against the {nick}",
                          f"A win moves him to {w1}-{l1} against the {nick}, {lead} ({crit}).",
                          {"k": "win", "need": 1, "goal": f"moves him to {w1}-{l1} against the {nick}, {lead} ({crit})", "ctx": ctx,
                           "bg": best.get("bg", ""),
                           # share cards: st/sb/sk/sl once achieved; wst/wsb/wsk/wsl for the Record Watch card before
                           "st": f"Best career win percentage against the {nick} by any QB ({crit})", "sb": P(w1, l1),
                           "sk": f"{w1}-{l1} career", "sl": ctx[:-1],
                           "wst": (f"A win extends his league-leading win percentage against the {nick} ({crit})" if holds
                                   else f"A win gives him the best career win percentage against the {nick} ({crit})"),
                           "wsb": P(w1, l1), "wsk": f"Josh Allen vs the {nick} today",
                           "wsl": (f"Now {w0}-{l0} ({P(w0, l0)}), a win makes it {w1}-{l1}" if holds else f"A win makes him {w1}-{l1}") + f" · {nb['name']} is 2nd: {nb['w']}-{nb['l']}",
                           "done": f"Win! He's {w1}-{l1} against the {nick}, " + (f"extending his league-leading career win percentage against them to {P(w1, l1)}" if holds else f"the best career win percentage against them by any QB: {P(w1, l1)}") + f" ({crit}). {ctx}"}))
        else:
            w1, l1 = v["wins"] + 1, v["losses"]
            items.append((0.5, f"Record against the {nick}", f"A win makes him {w1}-{l1} as a starter against them in the regular season.",
                          {"k": "win", "need": 1, "goal": f"to go {w1}-{l1} against them",
                           "done": f"Win! He's {w1}-{l1} as a starter against the {nick} in the regular season."}))

    items.sort(key=lambda x: x[0])
    return {"asOf": short_date(date.today()), "highs": hi, "gameday": m.get("gameday"), "gameId": m.get("gameId"),
            "opp": nick, "home": m.get("home"),
            "items": [dict({"title": t, "detail": d}, **lv) for _, t, d, lv in items]}


def pending_game(sched, week26, max_days=4):
    """The Bills' last finished game, while nflverse's player stats don't have Allen's line from it yet
    (the schedule gets the final score within the hour; player stats usually come the next day).
    None once the stats are in, or if they still aren't after max_days (so a missed game can't freeze the watch)."""
    done = sorted([g for g in sched if g["season"] == str(SEASON) and BILLS in (g["home_team"], g["away_team"])
                   and g["home_score"] not in ("", "NA")], key=lambda g: (g["gameday"], g["gametime"]))
    if not done:
        return None
    last = done[-1]
    if any(r["player_id"] == ALLEN and r.get("game_id") == last["game_id"] for r in week26):
        return None
    if (date.today() - date.fromisoformat(last["gameday"])).days > max_days:
        return None
    return last


def unplayed(sched, game):
    """The schedule as it stood before this game was played (its score blanked)."""
    return [dict(g, home_score="", away_score="") if g["game_id"] == game["game_id"] else g for g in sched]


def espn_final(game):
    """Allen's unofficial final line from ESPN's free box score, so the held records watch can show how the game
    ended even after the live Worker has moved on. Same shape as scripts/live.js's live line. None if unavailable."""
    eid = game.get("espn", "")
    if not eid:
        return None
    req = urllib.request.Request("https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=" + eid,
                                 headers={"User-Agent": "notjoshingaround.com stats job"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode("utf-8"))
    s = {k: 0 for k in ("cmp", "att", "yds", "td", "int", "sk", "rushAtt", "rushYds", "rushTD", "recTD", "fum", "fumLost")}
    found = False
    for team in (j.get("boxscore") or {}).get("players", []):
        for grp in team.get("statistics", []):
            keys = grp.get("keys") or []
            for a in grp.get("athletes", []):
                if (a.get("athlete") or {}).get("displayName") != "Josh Allen":
                    continue
                v = dict(zip(keys, a.get("stats") or []))
                n = lambda x: int(float(str(x).split("-")[0].split("/")[0])) if str(x).strip() not in ("", "--") else 0
                name = grp.get("name")
                if name == "passing":
                    ca = str(v.get("completions/passingAttempts", "0/0")).split("/")
                    s.update(cmp=n(ca[0]), att=n(ca[1] if len(ca) > 1 else 0), yds=n(v.get("passingYards")),
                             td=n(v.get("passingTouchdowns")), int=n(v.get("interceptions")), sk=n(v.get("sacks-sackYardsLost")))
                    found = True
                elif name == "rushing":
                    s.update(rushAtt=n(v.get("rushingAttempts")), rushYds=n(v.get("rushingYards")), rushTD=n(v.get("rushingTouchdowns")))
                    found = True
                elif name == "receiving":
                    s["recTD"] = n(v.get("receivingTouchdowns"))
                elif name == "fumbles":
                    s.update(fum=n(v.get("fumbles")), fumLost=n(v.get("fumblesLost")))
    if not found:
        return None
    home = game["home_team"] == BILLS
    return {"date": game["gameday"], "final": True, "opp": game["away_team"] if home else game["home_team"],
            "bills": int(game["home_score"] if home else game["away_score"]), "them": int(game["away_score"] if home else game["home_score"]),
            "status": "Final", "s": s, "source": "ESPN box score (unofficial)"}


# ---------- Weekly Record Recap (automatic) ----------
# Written by the data job, no hand step: right after the final (the held records watch + ESPN's unofficial line)
# it publishes the achievements Allen reached in that game, then rebuilds them from the official stats once they're in.
# Only achievements he reached (records-watch items he hit), plus the full-game win-chance chart from the live Worker.
# The watch it was built from is kept in recap.json ("_src"), since the Next game page moves on to the next opponent.
WORKER = "https://jpa-live.sterryrochester.workers.dev/"
RECAP_UNIT = {"passTD": ("passing TD", "passing TDs"), "rushTD": ("rushing TD", "rushing TDs"), "totalTD": ("total TD", "total TDs"),
              "passYds": ("passing yard", "passing yards"), "rushYds": ("rushing yard", "rushing yards"),
              "cmp": ("completion", "completions")}


def recap_items(items, s, won, nick):
    import re
    fmt = lambda n: f"{n:,}"
    unit = lambda k, n: RECAP_UNIT[k][0 if n == 1 else 1]
    vals = {"passTD": s.get("td", 0), "rushTD": s.get("rushTD", 0), "passYds": s.get("yds", 0), "rushYds": s.get("rushYds", 0),
            "totalTD": s.get("td", 0) + s.get("rushTD", 0) + s.get("recTD", 0), "cmp": s.get("cmp", 0)}
    out = []
    for x in items:
        k, title = x.get("k"), x.get("title", "")
        tag, scope = "Milestone", ""
        if title.startswith("NFL first:"):
            tag, scope, title = "NFL first", "nfl", title[len("NFL first:"):].strip()
        elif title.startswith("NFL record:"):
            tag, scope, title = "NFL record", "nfl", title[len("NFL record:"):].strip()
        elif title.startswith("Bills record:"):
            tag, scope, title = "Bills record", "bills", title[len("Bills record:"):].strip()
        title = title[:1].upper() + title[1:]
        if k == "both":
            if s.get("td", 0) >= 1 and s.get("rushTD", 0) >= 1:
                out.append({"tag": "NFL record extended" if tag == "NFL record" else tag, "scope": scope, "title": title,
                            "text": x.get("done", ""), "line": f"{s['td']} passing and {s['rushTD']} rushing TD{'s' if s['rushTD'] != 1 else ''} vs the {nick}"})
            continue
        if k == "win":
            if won:
                nfl = "any QB" in (x.get("st") or "") or "league-leading" in (x.get("done") or "")
                it = {"tag": "Record extended", "scope": "nfl" if nfl else "", "title": x.get("st") or title,
                      "text": x.get("done", ""), "line": x.get("sk") or x.get("sl") or x.get("ctx") or ""}
                if x.get("sb"): it["big"] = x["sb"]
                if x.get("bg"): it["bg"] = x["bg"]
                out.append(it)
            continue
        if k not in RECAP_UNIT or x.get("need") is None:
            continue
        v = vals[k]
        need2 = x.get("need2")
        reached2 = need2 is not None and v >= need2
        if v < x["need"]:
            continue
        text = x.get("done2") if reached2 else x.get("done", "")
        passed, spot, nxt = [], None, None
        if (reached2 or need2 is None) and x.get("next"):
            for r in x["next"]:
                if v >= r["pass"]:
                    passed.append(r["who"]); spot = r.get("spot") or spot
                else:
                    nxt = r; break
            mm = re.match(r"^He passed (.+) and moved up to No\. \d+\.$", text or "")
            if mm and passed and spot:
                names = [mm.group(1)] + passed
                text = "He passed " + (" and ".join(names) if len(names) == 2 else ", ".join(names[:-1]) + " and " + names[-1]) + f" and moved up to No. {spot}."
            elif passed:
                text += " Also passed " + ", ".join(passed) + "."
        sp = re.search(r"No\. (\d+)", text or "")
        if title.startswith("NFL career") and sp:
            tag = "Moved up"
            title = f"{title}: {'tied for' if ' tied ' in ' ' + text and not reached2 and not passed else 'up to'} No. {sp.group(1)}"
        line = f"{fmt(v)} {unit(k, v)} vs the {nick}"
        if nxt and nxt['tie'] - v <= 0:
            line += f" · Tied with {nxt['who']}; {fmt(nxt['pass'] - v)} more {unit(k, nxt['pass'] - v)} to pass"
        elif nxt:
            line += f" · Next up: {nxt['who']}, {fmt(nxt['tie'] - v)} {unit(k, nxt['tie'] - v)} to tie"
        elif need2 is not None and not reached2:
            line += f" · {fmt(need2 - v)} more {unit(k, need2 - v)} {x.get('goal2', '')}".rstrip()
        out.append({"tag": tag, "scope": scope, "title": title, "text": text, "line": line})
    return out


def worker_wp(game_id):
    """The full-game win-chance curve from the live Worker, if its saved game is this one and it's final."""
    try:
        req = urllib.request.Request(WORKER, headers={"User-Agent": "notjoshingaround.com stats job"})
        with urllib.request.urlopen(req, timeout=30) as r:
            rec = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print("recap: live Worker unavailable:", e); return None
    if rec.get("nflGame") != game_id or not re.search(r"final|completed", str(rec.get("status", "")), re.I):
        return None
    wp = rec.get("wp") or {}
    return {k: wp[k] for k in ("pts", "p0", "mu", "src") if k in wp} if wp.get("pts") else None


def auto_recap(w, allen, mt):
    """w: the records watch just built (held on the game just played, or the next game's); mt: the matchup it belongs to."""
    old = load("recap.json") or {}
    if old.get("manual"):  # a hand-written recap wins
        return
    src = None
    pend = load("recap-src.json") or {}  # the records watch as it stood before the last game (see keep_recap_src)
    played = {x.get("date") for x in allen.get("games", []) if x.get("started") and x.get("result")}
    if w and w.get("held") and w.get("final"):
        src = {"gameId": w.get("gameId"), "gameday": w.get("gameday"), "items": w.get("items", []),
               "week": mt.get("week"), "opp": mt["opp"]["abbr"], "oppNick": mt["opp"]["nick"],
               "oppColor": (mt.get("colors") or {}).get("opp", ""), "home": mt.get("home")}
    elif pend.get("gameday") in played and pend.get("gameday") != old.get("date"):
        # the official stats came in before a job run caught the held watch with ESPN's final line (hourly runs get
        # delayed), so build the recap from the saved pre-game watch instead of skipping the game
        src = pend
    elif (old.get("_src") or {}).get("gameday") == old.get("date"):
        src = old["_src"]
    if not src or not src.get("gameday"):
        return
    g = next((x for x in allen.get("games", []) if x.get("date") == src["gameday"] and x.get("started")), None)
    if g and g.get("result"):
        res = g["result"]; parts = res.split()[1].split("-")
        bills, them, s, official = int(parts[0]), int(parts[1]), g, True
    elif w and w.get("held") and w.get("final") and w["final"].get("date") == src["gameday"]:
        f = w["final"]; s, bills, them, official = f["s"], f["bills"], f["them"], False
        res = ("W" if bills > them else "L" if bills < them else "T") + f" {bills}-{them}"
    else:
        return
    if old.get("date") == src["gameday"] and old.get("official") and old.get("wp") and official:
        return  # already final and complete
    nick = src["oppNick"]
    line = f"{s.get('cmp', 0)} of {s.get('att', 0)}, {s.get('yds', 0):,} yards, {s.get('td', 0)} TD, {s.get('int', 0)} INT"
    if s.get("rushTD"):
        line += f" · {s['rushTD']} rushing TD{'s' if s['rushTD'] != 1 else ''}"
    wp = worker_wp(src["gameId"]) or (old.get("wp") if old.get("date") == src["gameday"] else None)
    out = {"_how": "Weekly Record Recap, written automatically by scripts/update_data.py (auto_recap): only the achievements "
                   "Allen reached in his most recent game, plus the full-game win-chance chart. Set \"manual\": true to hand-edit "
                   "without the job overwriting it.",
           "date": src["gameday"], "game": f"Week {src.get('week')} {'vs' if src.get('home') else 'at'} {nick}", "result": res,
           "allen": line, "official": official, "items": recap_items(src["items"], s, bills > them, nick),
           "opp": src["opp"], "oppNick": nick, "oppColor": src.get("oppColor", ""), "home": bool(src.get("home")),
           "bills": bills, "them": them, "_src": src}
    if wp:
        out["wp"] = wp
    save("recap.json", out)


def keep_recap_src(w, mt, allen):
    """Save the upcoming game's records watch (items as of before kickoff) to recap-src.json, so the Weekly Record Recap
    can be built from it whenever Allen's official stats for that game arrive. Never overwrites the source of a game
    that has been played but has no recap yet."""
    if not w or w.get("held") or not w.get("gameday"):
        return
    pend = load("recap-src.json") or {}
    played = {x.get("date") for x in allen.get("games", []) if x.get("started") and x.get("result")}
    rec = load("recap.json") or {}
    if pend.get("gameday") and pend["gameday"] != w["gameday"] and pend["gameday"] in played and rec.get("date") != pend["gameday"]:
        return  # its recap hasn't been written yet
    if w["gameday"] in played:
        return  # that game is already in the official stats: its watch is no longer the pre-game one
    save("recap-src.json", {"_how": "Records watch for the next game as it stood before kickoff (written by scripts/update_data.py, "
                                    "keep_recap_src). The Weekly Record Recap is built from it once Allen's official stats for that game are in.",
                            "gameId": w.get("gameId") or mt.get("gameId"), "gameday": w["gameday"], "items": w.get("items", []),
                            "week": mt.get("week"), "opp": mt["opp"]["abbr"], "oppNick": mt["opp"]["nick"],
                            "oppColor": (mt.get("colors") or {}).get("opp", ""), "home": mt.get("home")})


# ---------- 5. 90%+ props (Next game page) ----------
# Alternate lines books commonly post. A prop shows when a player cleared a line in 90%+ of his games this season.
MARKETS = [  # key, label, category, value(row), lines, who
    ("passYds", "Passing yards", "Passing", lambda r: num(r, "passing_yards"), [150, 175, 200, 225, 250, 275, 300], "qb"),
    ("passTD", "Passing TDs", "Passing", lambda r: num(r, "passing_tds"), [1, 2, 3], "qb"),
    ("cmp", "Completions", "Passing", lambda r: num(r, "completions"), [12, 15, 18, 20, 22, 25], "qb"),
    ("rushYds", "Rushing yards", "Rushing", lambda r: num(r, "rushing_yards"), [10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100], "rush"),
    ("rushAtt", "Rushing attempts", "Rushing", lambda r: num(r, "carries"), [4, 6, 8, 10, 12, 15, 18, 20], "rush"),
    ("rec", "Receptions", "Receiving", lambda r: num(r, "receptions"), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], "rec"),
    ("recYds", "Receiving yards", "Receiving", lambda r: num(r, "receiving_yards"), [10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100], "rec"),
    ("anyTD", "Anytime TD", "TD", lambda r: num(r, "rushing_tds") + num(r, "receiving_tds"), [1], "td"),
]
DEF_FOR = {"Passing": ("pass_allowed", "against the pass", "passing yards"), "Receiving": ("pass_allowed", "against the pass", "passing yards"),
           "Rushing": ("rush_allowed", "against the run", "rushing yards"), "TD": ("pa", "in points allowed", "points")}


def pname(s):
    import re
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s.lower())
    return re.sub(r"[^a-z]", "", s)


def stars(x):
    return max(1.0, min(5.0, round(x * 2) / 2))


# Stadium coordinates for the game-day forecast (Open-Meteo, free, no key). Roof: nflverse "dome" or blank
# (retractable) means weather doesn't count; unknown stadiums get no weather adjustment.
STADIUM_LL = {
    "ATL97": (33.755, -84.401), "BAL00": (39.278, -76.623), "BOS00": (42.091, -71.264), "BUF00": (42.774, -78.787),
    "CAR00": (35.226, -80.853), "CHI98": (41.862, -87.617), "CIN00": (39.095, -84.516), "CLE00": (41.506, -81.700),
    "DAL00": (32.748, -97.093), "DEN00": (39.744, -105.020), "DET00": (42.340, -83.046), "GNB00": (44.501, -88.062),
    "HOU00": (29.685, -95.411), "IND00": (39.760, -86.164), "JAX00": (30.324, -81.637), "KAN00": (39.049, -94.484),
    "LAX01": (33.953, -118.339), "MIA00": (25.958, -80.239), "MIN01": (44.974, -93.258), "NAS00": (36.166, -86.771),
    "NOR00": (29.951, -90.081), "NYC01": (40.813, -74.074), "PHI00": (39.901, -75.168), "PHO00": (33.528, -112.263),
    "PIT00": (40.447, -80.016), "SEA00": (47.595, -122.332), "SFO01": (37.403, -121.970), "TAM00": (27.976, -82.503),
    "VEG00": (36.091, -115.184), "WAS00": (38.908, -76.864), "LON00": (51.556, -0.280), "LON02": (51.604, -0.066),
    "MEX00": (19.303, -99.150),
}


def game_weather(g):
    """Kickoff-window forecast for an outdoor game within a week: {roof, temp, wind, gust, rain, snow, pop} or a roof note."""
    roof = (g.get("roof") or "").lower()
    if roof in ("dome", "closed", ""):
        return {"indoor": True, "roof": "dome" if roof == "dome" else "retractable roof"}
    ll = STADIUM_LL.get(g.get("stadium_id", ""))
    if not ll:
        return None
    day = date.fromisoformat(g["gameday"])
    if (day - date.today()).days > 7 or day < date.today():
        return None
    q = (f"https://api.open-meteo.com/v1/forecast?latitude={ll[0]}&longitude={ll[1]}"
         "&hourly=temperature_2m,precipitation,precipitation_probability,snowfall,wind_speed_10m,wind_gusts_10m"
         "&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch&timezone=America%2FNew_York"
         f"&start_date={g['gameday']}&end_date={g['gameday']}")
    try:
        with urllib.request.urlopen(q, timeout=30) as r:
            h = json.load(r)["hourly"]
    except Exception as e:
        print("weather unavailable:", e)
        return None
    k = int(g["gametime"].split(":")[0])
    idx = [i for i, t in enumerate(h["time"]) if k <= int(t[11:13]) <= k + 3]
    if not idx:
        return None
    avg = lambda key: sum(h[key][i] or 0 for i in idx) / len(idx)
    return {"indoor": False, "temp": round(avg("temperature_2m")), "wind": round(avg("wind_speed_10m")),
            "gust": round(max(h["wind_gusts_10m"][i] or 0 for i in idx)), "rain": round(sum(h["precipitation"][i] or 0 for i in idx), 2),
            "snow": round(sum(h["snowfall"][i] or 0 for i in idx), 1), "pop": max(h["precipitation_probability"][i] or 0 for i in idx)}


def weather_effects(w):
    """[(categories, keys or None, star change, pro/con text)] from the forecast."""
    if not w or w.get("indoor"):
        return []
    out = []
    air = ("Passing", "Receiving")
    if w["wind"] >= 20 or w["gust"] >= 35:
        out.append((air, None, -1, f"Forecast wind {w['wind']} mph (gusts to {w['gust']}) at kickoff: hard on passing and catching."))
    elif w["wind"] >= 15:
        out.append((air, None, -0.5, f"Forecast wind {w['wind']} mph at kickoff can cut into passing."))
    wet = w["snow"] >= 0.2 or (w["rain"] >= 0.15 and w["pop"] >= 50)
    if wet:
        what = f"snow ({w['snow']} in)" if w["snow"] >= 0.2 else f"rain ({w['pop']}% chance, about {w['rain']} in)"
        out.append((air, None, -0.5, f"Forecast {what} during the game: a slick ball hurts passing."))
        out.append((("Rushing",), ("rushAtt",), 0.5, f"Forecast {what}: wet games usually lean on the run."))
    if w["temp"] <= 20:
        out.append((air, None, -0.5, f"Forecast {w['temp']}°F at kickoff: very cold games tend to depress passing."))
    if (w["wind"] >= 15 or wet) and not any(c == ("Rushing",) for c, _, _, _ in out):
        out.append((("Rushing",), ("rushAtt",), 0.5, "Bad weather usually pushes play-calling toward the run."))
    return out


def injury_effects(m, snaps, teams, games):
    """Game-status (Out/Doubtful) starters and what they change: [(team, categories, keys, positions, delta, text)].
    A starter played 60%+ of his team's offensive or defensive snaps in the games he played this season."""
    share = defaultdict(list)
    for s in snaps:
        if s.get("game_type") == "REG" and s["team"] in teams and s["game_id"] in games:
            share[(s["team"], pname(s["player"]))].append(max(num(s, "offense_pct"), num(s, "defense_pct")))
    starter = lambda team, nm: bool(share.get((team, pname(nm)))) and sum(share[(team, pname(nm))]) / len(share[(team, pname(nm))]) >= 0.6
    out = []
    for side, team in (("bills", BILLS), ("opp", teams[1])):
        other = teams[1] if team == BILLS else BILLS
        gone = [x for x in m["injuries"][side] if x["status"] in ("Out", "Doubtful", "Inactive") and starter(team, x["name"])]
        pos = lambda grp: [x for x in gone if x["pos"] in grp]
        nm = lambda L: ", ".join(f"{x['name']} ({x['pos']})" for x in L[:3])
        db, front = pos({"CB", "S", "SS", "FS", "DB"}), pos({"DE", "DT", "NT", "LB", "OLB", "ILB", "MLB", "DL", "EDGE"})
        if db:  # helps the other team's passing game
            out.append((other, ("Passing", "Receiving"), None, None, 0.5 if len(db) >= 1 else 0, f"Starting DB{'s' if len(db) > 1 else ''} out for the defense: {nm(db)}."))
        if front:
            out.append((other, ("Rushing",), None, None, 0.5 if len(front) >= 2 else 0, f"Starting front-seven player{'s' if len(front) > 1 else ''} out for the defense: {nm(front)}."))
        rec = pos({"WR", "TE"})
        if rec:  # more targets for the other pass catchers, fewer weapons for the QB
            out.append((team, ("Receiving",), None, {"WR", "TE", "RB"}, 0.5, f"Teammate{'s' if len(rec) > 1 else ''} out: {nm(rec)}, freeing up targets."))
            out.append((team, ("Passing",), None, {"QB"}, -0.5 if len(rec) >= 2 else 0, f"Starting receiver{'s' if len(rec) > 1 else ''} out: {nm(rec)}."))
        rb = pos({"RB", "FB", "HB"})
        if rb:
            out.append((team, ("Rushing", "Receiving"), None, {"RB"}, 0.5, f"Starting back out: {nm(rb)}, so more work for the others."))
        ol = pos({"T", "G", "C", "OT", "OG", "OL"})
        if len(ol) >= 2:
            out.append((team, ("Passing", "Rushing"), None, None, -0.5, f"Two or more starting linemen out: {nm(ol)}."))
        qb = pos({"QB"})
        if qb:
            out.append((team, ("Receiving",), None, None, -1, f"Starting QB out: {nm(qb)}."))
    return out


def build_props(week26, sched, S, m, snaps):
    """Every Bills and opponent prop that hit in 90%+ of the player's games this season, with the game log,
    a confidence rating (1-5 stars) and pros and cons. Games come from snap counts, so a game a player
    was on the field for without a catch or carry counts as a zero (a miss), not a skipped game."""
    teams = [BILLS, m["opp"]["abbr"]]
    games = {g["game_id"]: g for g in sched if g["season"] == str(SEASON) and g["game_type"] == "REG"}
    played = {t: sorted({gid for gid, g in games.items() if t in (g["home_team"], g["away_team"]) and g["home_score"] not in ("", "NA")},
                        key=lambda gid: games[gid]["gameday"]) for t in teams}
    rows = defaultdict(dict)   # (team, pid) -> {game_id: row}
    names = {}
    for r in week26:
        if r.get("season_type") == "REG" and r["team"] in teams and r["game_id"] in games:
            rows[(r["team"], r["player_id"])][r["game_id"]] = r
            names[(r["team"], pname(r["player_display_name"]))] = r["player_id"]
            names.setdefault(("pos", r["player_id"]), r.get("position", ""))
            names.setdefault(("name", r["player_id"]), r["player_display_name"])
    on_field = defaultdict(set)  # (team, pid) -> games with an offensive snap
    for s in snaps:
        if s.get("game_type") == "REG" and s["team"] in teams and s["game_id"] in games and num(s, "offense_snaps") > 0:
            pid = names.get((s["team"], pname(s["player"])))
            if pid:
                on_field[(s["team"], pid)].add(s["game_id"])
    status = {}
    for side, team in (("bills", BILLS), ("opp", teams[1])):
        for x in m["injuries"][side]:
            status[(team, pname(x["name"]))] = x["status"]
    rank = {}
    tlist = [t for t in S if S[t]["g"]]
    for f in ("pass_allowed", "rush_allowed", "pa"):
        per = {t: S[t][f] / S[t]["g"] for t in tlist}
        rank[f] = {t: 1 + sum(1 for x in tlist if per[x] < per[t] - 1e-9) for t in tlist}  # 1 = allows the least
        rank[f + "_v"] = per
    opp_of = {BILLS: teams[1], teams[1]: BILLS}
    nickname = {BILLS: "Bills", teams[1]: m["opp"]["nick"]}
    nxt = next((g for g in sched if g["game_id"] == m.get("gameId")), None)
    wx = game_weather(nxt) if nxt else None
    wfx = weather_effects(wx)
    ifx = injury_effects(m, snaps, teams, games) if any(x["game"] for x in m["injuries"]["bills"] + m["injuries"]["opp"]) else []

    def context(team, pos, cat, key):
        """game-day star change plus pro and con lines from weather and the final injury report"""
        d, pros, cons = 0.0, [], []
        for cats, keys, delta, text in wfx:
            if cat in cats and (keys is None or key in keys):
                d += delta; (pros if delta > 0 else cons).append(text)
        for t, cats, keys, poss, delta, text in ifx:
            if t == team and cat in cats and (keys is None or key in keys) and (poss is None or pos in poss):
                d += delta; (cons if delta < 0 or text.startswith(("Starting receiver", "Starting QB", "Two or more")) else pros).append(text)
        return d, pros, cons

    out = []
    for (team, pid), by_game in rows.items():
        gids = [g for g in played[team] if g in by_game or g in on_field[(team, pid)]]
        if len(gids) < 4 or not set(gids) & set(played[team][-2:]):
            continue  # needs 4+ games and to have played in one of the team's last two
        name = names[("name", pid)]
        st = status.get((team, pname(name)), "")
        if st in ("Out", "Doubtful", "Inactive"):
            continue
        pos = names[("pos", pid)]
        zero = defaultdict(float)
        log = [by_game.get(g, zero) for g in gids]
        labels = []
        for g in gids:
            gm = games[g]
            home = gm["home_team"] == team
            labels.append({"wk": int(gm["week"]), "opp": ("" if home else "@") + (gm["away_team"] if home else gm["home_team"])})
        att = [num(r, "attempts") for r in log]
        car = [num(r, "carries") for r in log]
        tgt = [num(r, "targets") for r in log]
        n = len(log)
        for key, label, cat, f, lines, who in MARKETS:
            if who == "qb" and (pos != "QB" or min(att) < 10):
                continue
            if who == "rush" and sum(car) / n < 4:
                continue
            if who == "rec" and (sum(tgt) / n < 2.5 or pos == "QB"):
                continue
            if who == "td" and (pos == "QB" and key == "anyTD" and sum(car) / n < 4):
                continue
            vals = [int(f(r)) for r in log]
            avg = sum(vals) / n
            med = sorted(vals)[n // 2] if n % 2 else (sorted(vals)[n // 2 - 1] + sorted(vals)[n // 2]) / 2
            rungs = []
            for ln in lines:
                hit = sum(1 for v in vals if v >= ln)
                if hit / n >= 0.9 and (ln >= 0.4 * avg or key in ("passTD", "anyTD")):
                    rungs.append((ln, hit))
            if not rungs:
                continue
            fld, against, unit = DEF_FOR[cat]
            o = opp_of[team]
            drank, dval = rank[fld].get(o), rank[fld + "_v"].get(o, 0)
            gd, gpros, gcons = context(team, {"FB": "RB", "HB": "RB"}.get(pos, pos), cat, key)
            ladder = []
            for ln, hit in rungs:
                misses = [i for i, v in enumerate(vals) if v < ln]
                minv = min(vals)
                margin = (med - ln) / ln
                s = 2.5 + (1 if hit == n else 0) + (0.5 if n >= 6 else 0)
                s += 1 if margin >= 0.5 else 0.5 if margin >= 0.25 else -0.5 if margin < 0.1 else 0
                if hit == n and minv - ln < max(1, 0.1 * ln):
                    s -= 0.5  # cleared every game, but one only just
                if drank and drank <= 8:
                    s -= 0.5
                if drank and drank >= 25:
                    s += 0.5
                if st == "Questionable":
                    s -= 1
                elif st in ("DNP", "Limited"):
                    s -= 0.5
                s += gd
                if any(i >= n - 2 for i in misses):
                    s -= 0.5
                elif key != "anyTD" and sum(vals[-2:]) / 2 < 0.75 * avg:
                    s -= 0.5  # trending down
                ladder.append({"line": ln, "hit": hit, "stars": stars(s)})
            top = ladder[-1]
            ln = top["line"]
            unit_word = label.lower() if key != "anyTD" else "touchdowns"
            pros, cons = [], []
            pros.append(f"Cleared {ln}+ in {'all ' + str(n) if top['hit'] == n else str(top['hit']) + ' of ' + str(n)} games.")
            if key != "anyTD":
                pros.append(f"Averages {avg:.1f} {unit_word} a game (median {med:g}).")
            else:
                pros.append(f"{sum(vals)} touchdowns in {n} games.")
            streak = 0
            for v in reversed(vals):
                if v >= ln:
                    streak += 1
                else:
                    break
            if 3 <= streak < n:
                pros.append(f"Cleared it in each of his last {streak} games.")
            lo_i = min(range(n), key=lambda i: vals[i])
            if top["hit"] == n and vals[lo_i] - ln >= max(1, 0.2 * ln):
                pros.append(f"Even his lowest game ({vals[lo_i]} vs {labels[lo_i]['opp'].lstrip('@')}) cleared it comfortably.")
            if key in ("rushYds",) and sum(car) / n >= 8:
                pros.append(f"Steady workload: {sum(car) / n:.1f} carries a game.")
            if key in ("rec", "recYds") and sum(tgt) / n >= 4:
                pros.append(f"Steady volume: {sum(tgt) / n:.1f} targets a game.")
            dline = f"The {nickname[o]} rank {ordinal(drank)} of 32 {against}, allowing {dval:.0f} {unit} a game." if drank else ""
            if drank and drank >= 17:
                pros.append(dline)
            for i in [i for i, v in enumerate(vals) if v < ln][:2]:
                cons.append(f"Missed in Week {labels[i]['wk']} vs {labels[i]['opp'].lstrip('@')} ({vals[i]}).")
            if top["hit"] == n and vals[lo_i] - ln < max(1, 0.1 * ln):
                cons.append(f"Closest call: {vals[lo_i]} vs {labels[lo_i]['opp'].lstrip('@')} in Week {labels[lo_i]['wk']}.")
            if drank and drank <= 16:
                cons.append(dline)
            # Lines above the top rung that still cleared 80%+ of games: clickable on the page (marked as under 90%),
            # then the first line under 80% as the display-only "next line up"
            extra, top_next = [], None
            for x in [x for x in lines if x > ln]:
                nh = sum(1 for v in vals if v >= x)
                if nh / n >= 0.8:
                    extra.append({"line": x, "hit": nh})
                else:
                    top_next = {"line": x, "hit": nh}
                    break
            if key != "anyTD" and max(vals) - min(vals) > avg:
                cons.append(f"Swingy: anywhere from {min(vals)} to {max(vals)} this season.")
            if st:
                cons.append(f"On this week's injury report: {st}.")
            pros += gpros
            cons = gcons + cons
            if n >= 4 and key != "anyTD":
                last2 = sum(vals[-2:]) / 2
                if last2 < 0.75 * avg:
                    cons.append(f"Trending down: {last2:.1f} a game over his last two, below his {avg:.1f} average.")
            if key != "anyTD" and (med - ln) / ln < 0.15:
                cons.append(f"The line sits close to his median ({med:g}), so there's little cushion.")
            if n < 6:
                cons.append(f"Small sample: {n} games.")
            if not cons and top_next:
                cons.append(f"The next line up ({top_next['line']}+) hit only {top_next['hit']} of {n}, so the margin isn't huge.")
            if not cons:
                cons.append("Nothing in the numbers stands out; one off game is all it takes to lose.")
            out.append({"team": team, "nick": nickname[team], "player": name, "pos": pos, "cat": cat, "market": label, "key": key,
                        "games": labels, "vals": vals, "ladder": ladder, "extra": extra, "next": top_next, "gameday": gd, "pros": pros[:5], "cons": cons[:5],
                        "status": st})
    out.sort(key=lambda p: (-p["ladder"][-1]["stars"], -p["ladder"][-1]["hit"] / len(p["vals"]), p["team"] != BILLS, p["player"]))
    if wx and wx.get("indoor"):
        wtxt = f"Game-day weather: played under a {wx['roof']}, so weather doesn't change the ratings."
    elif wx:
        wtxt = (f"Game-day forecast at kickoff: {wx['temp']}°F, wind {wx['wind']} mph (gusts {wx['gust']}), "
                f"{wx['pop']}% chance of precipitation" + (f", {wx['snow']} in of snow" if wx["snow"] >= 0.1 else "") + ". "
                + ("Ratings are adjusted for it." if wfx else "Nothing in it changes the ratings."))
    else:
        wtxt = "Game-day forecast: not available right now (it's checked every hour during game week for outdoor stadiums)."
    itxt = ("Final injury report: starters ruled Out or Doubtful are factored into the ratings." if ifx else
            "Final injury report: no starter is ruled Out or Doubtful in a way that changes the ratings." if any(x["game"] for x in m["injuries"]["bills"] + m["injuries"]["opp"]) else
            "Final injury report: not out yet (usually Friday); ratings will update with it.")
    return {"asOf": short_date(date.today()), "items": out, "weather": wx, "conditions": [wtxt, itxt],
            "note": f"{SEASON} regular season only. A game counts if the player was on the field for at least one offensive snap "
                    "(from snap counts), so a game without a catch or carry counts as a zero. Lines shown are common alternate lines, "
                    "not a sportsbook's posted line; check your book for the actual line and price. Players listed Out or Doubtful are left off. "
                    "Confidence starts from the hit rate and moves with the cushion over the line, the opponent's defensive rank, "
                    "recent games, the player's own injury status, and on game week the kickoff weather forecast (Open-Meteo) and "
                    "starters ruled Out or Doubtful on either side (a starter played 60%+ of snaps)."}


def build_mountain_live(week26):
    """Current-season touchdowns for the Touchdown Mountain page (td-mountain-<season>.json).
    Everyone already on the page, plus anyone new with 3+ TDs this season (usually rookies)."""
    try:
        base = {p["id"]: p for p in json.load(open(os.path.join(REPO, "data", "td-mountain.json")))["players"]}
    except FileNotFoundError:
        return
    tot, meta, gp = defaultdict(lambda: [0, 0, 0]), {}, defaultdict(int)
    for r in week26:
        if r.get("season_type") != "REG":
            continue
        t = tot[r["player_id"]]
        t[0] += int(num(r, "passing_tds")); t[1] += int(num(r, "rushing_tds")); t[2] += int(num(r, "receiving_tds"))
        gp[r["player_id"]] += 1  # one row per game played
        meta[r["player_id"]] = (r.get("player_display_name") or r["player_id"], r.get("position", ""))
    # games: nflverse rows only exist for games with a stat; snap counts catch games without one
    try:
        by_pfr = {b["pfr"]: pid for pid, b in base.items() if b.get("pfr")}
        snaps = defaultdict(int)
        for r in get(f"snap_counts/snap_counts_{SEASON}.csv"):
            if r.get("game_type") == "REG" and r.get("pfr_player_id") in by_pfr and \
                    any(num(r, k) > 0 for k in ("offense_snaps", "defense_snaps", "st_snaps")):
                snaps[by_pfr[r["pfr_player_id"]]] += 1
        for pid, g in snaps.items():
            gp[pid] = max(gp[pid], g)
            tot[pid]  # on the field with no stats still counts as a game
    except Exception as e:
        print("snap counts skipped:", e)
    old = load(f"td-mountain-{SEASON}.json") or {}
    first = dict(old.get("first", {}))  # rookie season of newcomers, so the player list is only downloaded once each
    new = [pid for pid, t in tot.items() if pid not in base and sum(t) >= 3 and pid not in first]
    if new:
        for p in get("players/players.csv"):
            if p["gsis_id"] in new:
                first[p["gsis_id"]] = int(p.get("rookie_season") or SEASON)
    out = []
    for pid, t in sorted(tot.items()):
        if (pid not in base and not any(t)) or (pid not in base and (sum(t) < 3 or pid not in first)):
            continue
        b = base.get(pid)
        if b is None and pid not in meta:
            continue
        out.append({"id": pid, "name": b["name"] if b else meta[pid][0], "pos": b["pos"] if b else meta[pid][1],
                    "first": b["first"] if b else first[pid], "td": t, "g": gp[pid]})
    save(f"td-mountain-{SEASON}.json", {"updated": date.today().isoformat(), "season": SEASON,
                                        "first": {k: v for k, v in first.items() if k in tot}, "players": out})


def build_stat_live(week26, sched):
    """This season for the stat mountains (mountain.html): yards and starter wins, season totals
    (mtn-live-<season>.json) and week by week (mtn-week-<season>.json)."""
    base = set()
    for name in ("mtn-yards.json", "mtn-wins.json"):
        try:
            base.update(p["id"] for p in json.load(open(os.path.join(REPO, "data", name)))["players"])
        except FileNotFoundError:
            return
    yd, meta, wk = defaultdict(lambda: [0, 0, 0]), {}, defaultdict(dict)
    for r in week26:
        if r.get("season_type") != "REG":
            continue
        pid, w = r["player_id"], int(r["week"])
        py, ry = int(num(r, "passing_yards")), int(num(r, "rushing_yards"))
        t = yd[pid]; t[0] += py; t[1] += ry; t[2] += 1
        meta[pid] = (r.get("player_display_name") or pid, {"FB": "RB", "HB": "RB"}.get(r.get("position", ""), r.get("position", "")))
        if py or ry:
            wk[pid][w] = [w, py, ry, None]
    wins = defaultdict(lambda: [0, 0, 0, 0])
    last_wk, in_prog = 0, False
    for g in sched:
        if g["season"] != str(SEASON):
            continue
        done = g["home_score"] not in ("", "NA")
        if g["game_type"] == "REG" and done:
            last_wk = max(last_wk, int(g["week"]))
        if not done:
            continue
        hs, as_ = int(g["home_score"]), int(g["away_score"])
        for side, me, op in (("home", hs, as_), ("away", as_, hs)):
            q = g[side + "_qb_id"]
            if not q:
                continue
            post = g["game_type"] != "REG"
            wins[q][(2 if post else 0) + (0 if me > op else 1)] += 1
            meta.setdefault(q, (g[side + "_qb_name"], "QB"))
            if not post:
                w = int(g["week"])
                row = wk[q].setdefault(w, [w, 0, 0, None])
                row[3] = 1 if me > op else 0
    in_prog = any(g["home_score"] in ("", "NA") for g in sched if g["season"] == str(SEASON)
                  and g["game_type"] == "REG" and int(g["week"]) == last_wk)
    old = load(f"mtn-live-{SEASON}.json") or {}
    first = dict(old.get("first", {}))
    notable = lambda pid: yd[pid][0] >= 500 or yd[pid][1] >= 200 or sum(wins[pid][:2]) >= 2
    new = [pid for pid in set(yd) | set(wins) if pid not in base and pid not in first and notable(pid)]
    if new:
        for p in get("players/players.csv"):
            if p["gsis_id"] in new:
                first[p["gsis_id"]] = int(p.get("rookie_season") or SEASON)
    keep = [pid for pid in set(yd) | set(wins) if pid in base or (pid in first and notable(pid))]
    out = []
    for pid in sorted(keep):
        if pid not in meta:
            continue
        out.append({"id": pid, "name": meta[pid][0], "pos": meta[pid][1], **({"first": first[pid]} if pid in first else {}),
                    "y": yd[pid] if pid in yd else [0, 0, 0], "w": wins[pid] if pid in wins else [0, 0, 0, 0]})
    save(f"mtn-live-{SEASON}.json", {"updated": date.today().isoformat(), "season": SEASON,
                                     "first": {k: v for k, v in first.items() if k in keep}, "players": out}, rows="players")
    weeks = []
    for pid in sorted(wk):
        if pid not in meta:
            continue
        weeks.append({"id": pid, "name": meta[pid][0], "pos": meta[pid][1], "w": [wk[pid][k] for k in sorted(wk[pid])]})
    bills_wk = {int(g["week"]) for g in sched if g["season"] == str(SEASON) and g["game_type"] == "REG" and BILLS in (g["home_team"], g["away_team"])}
    bye = [w for w in range(1, last_wk + 1) if w not in bills_wk]
    save(f"mtn-week-{SEASON}.json", {"updated": date.today().isoformat(), "season": SEASON, "weeks": last_wk,
                                     "inProgress": in_prog, "billsBye": bye, "players": weeks}, rows="players")


def build_post_live(week26):
    """This season's playoffs for the Postseason filter on the mountains (mtn-post-<season>.json): every player with a
    playoff touchdown or yard. Empty until the playoffs start."""
    try:
        base = {p["id"]: p for p in json.load(open(os.path.join(REPO, "data", "mtn-post.json")))["players"]}
    except FileNotFoundError:
        return
    tot, meta = defaultdict(lambda: [0] * 6), {}
    for r in week26:
        if r.get("season_type") != "POST":
            continue
        t = tot[r["player_id"]]
        for i, k in enumerate(("passing_tds", "rushing_tds", "receiving_tds", "passing_yards", "rushing_yards")):
            t[i] += int(num(r, k))
        t[5] += 1
        meta[r["player_id"]] = (r.get("player_display_name") or r["player_id"], {"FB": "RB", "HB": "RB"}.get(r.get("position", ""), r.get("position", "")))
    name = f"mtn-post-{SEASON}.json"
    first = dict((load(name) or {}).get("first", {}))
    want = [pid for pid, t in tot.items() if pid in base or any(t[:5])]
    new = [pid for pid in want if pid not in base and pid not in first]
    if new:
        for p in get("players/players.csv"):
            if p["gsis_id"] in new:
                first[p["gsis_id"]] = int(p.get("rookie_season") or SEASON)
    # began before 1999 and not in the base file: his earlier playoffs are unknown, so he stays out
    out = [{"id": pid, "name": base[pid]["name"] if pid in base else meta[pid][0], "pos": base[pid]["pos"] if pid in base else meta[pid][1],
            "first": base[pid]["first"] if pid in base else first[pid], "t": tot[pid]}
           for pid in sorted(want) if pid in base or first.get(pid, 0) >= 1999]
    save(name, {"updated": date.today().isoformat(), "season": SEASON, "first": {k: v for k, v in first.items() if k in tot}, "players": out}, rows="players")


def build_season_weeks(week26, sched):
    """This season, week by week, for the Touchdown Mountain "This season" view (td-week-<season>.json).
    Every player with a touchdown this season, with each week he played: [week, pass, rush, rec]."""
    fb = {"FB": "RB", "HB": "RB"}
    rows = [r for r in week26 if r.get("season_type") == "REG"]
    if not rows:
        return
    weeks = defaultdict(dict)
    meta = {}
    for r in rows:
        pid, wk = r["player_id"], int(r["week"])
        t = [int(num(r, "passing_tds")), int(num(r, "rushing_tds")), int(num(r, "receiving_tds"))]
        old = weeks[pid].get(wk, [0, 0, 0])
        weeks[pid][wk] = [a + b for a, b in zip(old, t)]
        meta[pid] = (r.get("player_display_name") or pid, fb.get(r.get("position", ""), r.get("position", "")))
    last = max(int(r["week"]) for r in rows)
    games = [g for g in sched if int(g["season"]) == SEASON and g["game_type"] == "REG" and int(g["week"]) == last]
    in_progress = any(g["home_score"] in ("", "NA") for g in games)
    out = []
    for pid, w in sorted(weeks.items()):
        if pid != ALLEN and not any(sum(t) for t in w.values()):
            continue
        out.append({"id": pid, "name": meta[pid][0], "pos": meta[pid][1],
                    "w": [[k] + w[k] for k in sorted(w)]})
    bye = [wk for wk in range(1, last + 1) if wk not in weeks.get(ALLEN, {})]
    save(f"td-week-{SEASON}.json", {"updated": date.today().isoformat(), "season": SEASON, "weeks": last,
                                    "inProgress": in_progress, "billsBye": bye, "players": out}, rows="players")


def fix_starters(sched):
    """Official starters where nflverse credits someone else (e.g. Allen's one-snap starts that kept his streak alive)."""
    fixes = json.load(open(os.path.join(HERE, "starter_fixes.json")))["games"]
    for g in sched:
        for team, pid in fixes.get(g["game_id"], {}).items():
            side = "home" if g["home_team"] == team else "away" if g["away_team"] == team else None
            if side:
                g[side + "_qb_id"] = pid
    return sched


def main():
    T = team_table()
    sched = fix_starters([g for g in get("schedules/games.csv") if int(g["season"]) >= 1999])
    week26 = get(f"stats_player/stats_player_week_{SEASON}.csv")
    try:
        overrides = json.load(open(os.path.join(REPO, "data", "overrides.json")))
    except FileNotFoundError:
        overrides = {}
    allen = build_allen(week26, sched)
    try:
        now26 = same_night(week26, sched)  # for ranks, mountains and the records watch's leader lists
    except Exception as e:  # never let the same-night numbers block the official ones
        print("same-night stats skipped:", e); now26 = week26
    ranks = build_ranks(now26, sched)
    save("allen-2026.json", allen)
    save("nfl-ranks.json", ranks)
    try:
        build_mountain_live(now26)
    except Exception as e:  # never let the mountain page block the rest of the update
        print("touchdown mountain skipped:", e)
    try:
        build_season_weeks(now26, sched)
    except Exception as e:
        print("touchdown mountain (this season) skipped:", e)
    try:
        build_stat_live(now26, sched)
    except Exception as e:
        print("stat mountains (this season) skipped:", e)
    try:
        build_post_live(now26)
    except Exception as e:
        print("postseason mountains (this season) skipped:", e)
    team_rows = get(f"stats_team/stats_team_week_{SEASON}.csv")
    try:
        inj = get(f"injuries/injuries_{SEASON}.csv")
    except RuntimeError as e:
        print(e); inj = []
    m = build_matchup(sched, team_rows, week26, inj, T, overrides)
    if m:
        try:
            apply_injury_adds(m, load("injury-adds.json"))
        except Exception as e:  # never let the late additions block the rest of the page
            print("injury report additions skipped:", e)
        try:
            apply_inactives(m, load("inactives.json"))
        except Exception as e:  # never let the inactives block the rest of the page
            print("inactives skipped:", e)
        try:
            # Records watch. Right after a game the schedule moves on to the next opponent within the hour, but Allen's
            # official stats lag (usually until the next day). Until they're in, keep the watch on the game just played,
            # built exactly as it stood before kickoff, so the page keeps showing how that game ended (live.js applies
            # the final numbers) instead of a next-game watch built on totals that are missing a game.
            held = pending_game(sched, week26)
            if held:
                prev = build_matchup(unplayed(sched, held), team_rows, week26, inj, T, overrides)
                w = build_watch(allen, ranks, now26, prev)
                w["held"] = True
                try:
                    w["final"] = espn_final(held)
                except Exception as e:
                    print("ESPN final line unavailable:", e)
                print(f"records watch: holding on {held['game_id']} until Allen's official stats from it are in")
            else:
                w = build_watch(allen, ranks, now26, m)
            try:  # hand-added records (watch-extra.json on the stats-data branch; editing it never redeploys the site)
                add_extra_watch(w, allen, load("watch-extra.json"), ranks.get("allen", {}).get("wins"))
            except Exception as e:
                print("extra watch items skipped:", e)
            m["watch"] = w
            try:  # Weekly Record Recap, published automatically after each game
                auto_recap(w, allen, prev if held else m)
            except Exception as e:
                print("weekly record recap skipped:", e)
            try:  # remember this watch for the recap, in case the official stats beat the held watch
                keep_recap_src(w, m, allen)
            except Exception as e:
                print("recap source not saved:", e)
        except Exception as e:  # never let the watch list block the rest of the page
            print("records watch skipped:", e)
        try:
            snaps = get(f"snap_counts/snap_counts_{SEASON}.csv")
        except Exception as e:
            print("snap counts unavailable for props:", e); snaps = []
        try:
            S = team_stats(team_rows, [g for g in sched if g["season"] == str(SEASON) and g["game_type"] == "REG"])
            m["props"] = build_props(week26, sched, S, m, snaps)
        except Exception as e:  # never let the props block the rest of the page
            print("props skipped:", e)
        try:  # standings, lines, primetime, playoff odds, what a win would mean (scripts/matchup_extras.py)
            import matchup_extras
            old = load("matchup.json")
            m.update(matchup_extras.build_extras(m, sched, get("teams/teams_colors_logos.csv"), SEASON, old))
            key, changed, iso = matchup_extras.injury_stamp(m["injuries"], old if old and old.get("gameId") == m["gameId"] else None)
            m["injuries"].update({"hash": key, "changed": changed, "changedIso": iso})
        except Exception as e:  # never let the extras block the rest of the page
            print("matchup extras skipped:", e)
        save("matchup.json", m)


if __name__ == "__main__":
    main()
