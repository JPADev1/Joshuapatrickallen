"""Build data/mtn-post.json: playoff touchdowns, yards and games, season by season, for the Postseason filter on
Touchdown Mountain and Yardage Mountain.

Sources
  1999 to last season: nflverse playoff stats (every player)                    -> complete
  before 1999:         scripts/post_pre1999.json (Wikipedia and Pro-Football-Reference player pages)
  checks / totals:     scripts/post_official.json (official career playoff leader lists). Every merged total is compared
                       with them. Older leaders with no season-by-season table get their official career total only
                       (miss + car), so they count in career views; the page names them when a "through N seasons"
                       view has to leave them out.
This season's playoffs are added by update_data.py (mtn-post-<season>.json).

Run once a year after the Super Bowl, after build_mountain.py and build_stat_mountains.py:
    python scripts/build_post.py
"""
import json, os, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], os.path.join(os.path.dirname(HERE), "data")]
import update_data as U  # noqa: E402
from build_mountain import norm as _norm, pos_code  # noqa: E402

COL = {"pass": 0, "rush": 1, "rec": 2, "py": 3, "ry": 4}
TOP, MAX_N = 50, 30
norm = lambda s: _norm(re.sub(r"\(.*?\)", "", s))


def main():
    src = json.load(open(os.path.join(HERE, "post_pre1999.json")))
    pre, wiki_games = src["players"], src["games"]
    off = json.load(open(os.path.join(HERE, "post_official.json")))
    lists, aafc = off["lists"], {norm(n) for n in off["aafc"]}
    roster = {r["gsis_id"]: r for r in U.get("players/players.csv")}
    # name, position and career span as the other mountains have them
    known, by_name = {}, defaultdict(list)
    for f in ("td-mountain", "mtn-yards", "mtn-wins"):
        for p in json.load(open(os.path.join(U.OUT, f + ".json")))["players"]:
            if p["id"] not in known:
                known[p["id"]] = p
                by_name[norm(p["name"])].append(p["id"])
    hist = {norm(h["name"]): h for h in json.load(open(os.path.join(HERE, "history_pre1999.json")))["players"]}

    people = {}
    def person(pid, name, pos, y):
        k, r = known.get(pid), roster.get(pid, {})
        return people.setdefault(pid, {
            "id": pid, "name": k["name"] if k else name, "pos": k["pos"] if k else pos_code(r.get("position") or pos),
            "first": k["first"] if k else int(r.get("rookie_season") or y),
            "last": k["last"] if k else max(y, int(float(r.get("last_season") or y))), "s": {}, "miss": set(), "car": {}})
    for y in range(1999, U.SEASON):
        for r in U.get(f"stats_player/stats_player_post_{y}.csv"):
            p = person(r["player_id"], r.get("player_display_name") or "", r.get("position", ""), y)
            p["s"][y] = [int(U.num(r, k)) for k in ("passing_tds", "rushing_tds", "receiving_tds", "passing_yards", "rushing_yards", "games")]
            p["first"], p["last"] = min(p["first"], y), max(p["last"], y)
    # playoff games on the field without a stat (snap counts, 2012 on)
    pfr = {r["pfr_id"]: g for g, r in roster.items() if r.get("pfr_id")}
    for y in range(2012, U.SEASON):
        n = defaultdict(int)
        for r in U.get(f"snap_counts/snap_counts_{y}.csv"):
            if r["game_type"] != "REG" and r["pfr_player_id"] in pfr and any(U.num(r, k) > 0 for k in ("offense_snaps", "defense_snaps", "st_snaps")):
                n[pfr[r["pfr_player_id"]]] += 1
        for pid, g in n.items():
            if pid in people:
                s = people[pid]["s"].setdefault(y, [0, 0, 0, 0, 0, 0])
                s[5] = max(s[5], g)

    span = defaultdict(list)
    for pid, p in people.items():
        span[norm(p["name"])].append(pid)
    for name, g in wiki_games.items():
        if len(span[norm(name)]) == 1:
            p = people[span[norm(name)][0]]
            for y, n in g.items():
                if p["first"] <= int(y) <= p["last"]:
                    s = p["s"].setdefault(int(y), [0, 0, 0, 0, 0, 0])
                    s[5] = max(s[5], n)

    # ---- before 1999 ----
    late = defaultdict(list)   # nflverse players whose careers began before 1999
    for pid, p in people.items():
        if p["first"] < 1999:
            late[norm(p["name"])].append(pid)
    def find(name):
        """the person with this name who played before 1999 (made from the other site files when he has no playoff games since)"""
        k = norm(name)
        if late.get(k):
            return people[late[k][0]] if len(late[k]) == 1 else None
        ids = [i for i in by_name.get(k, []) if known[i]["first"] < 1999]
        if len(ids) == 1:
            return person(ids[0], name, known[ids[0]]["pos"], known[ids[0]]["first"])
        h, m, w = hist.get(k), off["meta"].get(name), pre.get(name, {})
        if h:
            pos, a, b = pos_code(h["pos"]), h["first"], h["last"]
        elif m:
            pos, a, b = m
        elif w.get("yrs"):
            pos, (a, b) = "QB", w["yrs"]
        else:
            return None
        i = "w:" + re.sub(r"\s*\(.*?\)", "", name)
        return people.setdefault(i, {"id": i, "name": i[2:], "pos": pos, "first": a, "last": b, "s": {}, "miss": set(), "car": {}})
    notes, split = [], set()
    for name, w in pre.items():
        p = find(name)
        if not p:
            notes.append(f"{name}: no match, left out")
            continue
        split.add(p["id"])
        for row in w["s"]:
            p["s"][row[0]] = row[1:]
        for c in w.get("nocol", []):
            # a quarterback's page rarely has receiving columns, nor a back's or receiver's passing ones: those are zero.
            # A missing rushing or receiving column for anyone else means "not known".
            if c in ("rush", "ry", "rec") and not (c == "rec" and p["pos"] == "QB") and not (c != "rec" and p["pos"] in ("WR", "TE")):
                p["miss"].add(c)
    def official(key, name):
        return lists.get(key, {}).get(name, off["statmuse"].get(key, {}).get(name))
    names = {n for L in lists.values() for n in L} | {n for L in off["statmuse"].values() for n in L}
    for name in sorted(names):
        k = norm(name)
        if k in aafc:
            continue
        cand = [p for p in people.values() if norm(p["name"]) == k]
        if any(p["first"] >= 1999 or p["id"] in split for p in cand):
            continue
        p = find(name)
        if not p:
            notes.append(f"{name}: official leader without a match")
            continue
        # seasons since 1999 may be all he has: fine when they add up to every official total we know
        if p["s"] and all(official(c, name) is None or abs(official(c, name) - sum(s[i] for s in p["s"].values())) <= (5 if c in ("py", "ry") else 0) for c, i in COL.items()) \
                and (official("rushrec", name) in (None, sum(s[1] + s[2] for s in p["s"].values()))):
            split.add(p["id"])
            continue
        p["s"], p["miss"] = {}, set(COL)
        for c in COL:
            if official(c, name) is not None:
                p["car"][c] = official(c, name)
        rr = official("rushrec", name)
        if p["pos"] != "QB":
            p["car"].update({"pass": 0, "py": 0})
            if rr is not None:
                p["car"]["tot"] = rr
                if "rush" in p["car"]: p["car"]["rec"] = rr - p["car"]["rush"]
                elif "rec" in p["car"]: p["car"]["rush"] = rr - p["car"]["rec"]
        elif official("tot", name) is not None:
            p["car"]["tot"] = official("tot", name)
        split.add(p["id"])
    # began before 1999 with unknown earlier playoffs: can't be placed fairly
    for pid in [i for i, p in people.items() if p["first"] < 1999 and i not in split]:
        del people[pid]

    # ---- check against the official lists; small yardage differences use the official number ----
    bad = []
    for key, L in lists.items():
        for name, v in L.items():
            if norm(name) in aafc:
                continue
            c = [p for p in people.values() if norm(p["name"]) == norm(name)]
            got = []
            for p in c:
                if key == "rushrec":
                    got.append(p["car"].get("tot") if p["miss"] >= {"rush", "rec"} else sum(s[1] + s[2] for s in p["s"].values()))
                else:
                    got.append(p["car"].get(key) if key in p["miss"] else sum(s[COL[key]] for s in p["s"].values()))
            if v in got:
                continue
            near = [p for p, g in zip(c, got) if g is not None and key in ("py", "ry") and abs(g - v) <= 5]
            if len(near) == 1:
                near[0]["car"][key] = v
                notes.append(f"{name}: {key} {got} -> official {v}")
            else:
                bad.append(f"{name}: {key} {got} != official {v}")

    # the other way round: the lists are complete down to their last value, so nobody else may exceed it
    floor = {"pass": 10, "rush": 5, "rec": 6, "rushrec": 7, "py": 1745, "ry": 550}
    for key, lo in floor.items():
        on = {norm(n) for n in lists[key]}
        for p in people.values():
            if p["miss"] & ({"rush", "rec"} if key == "rushrec" else {key}):
                continue  # already treated as unknown
            v = sum(s[1] + s[2] for s in p["s"].values()) if key == "rushrec" else sum(s[COL[key]] for s in p["s"].values())
            if v >= (lo + 1 if key == "rushrec" else lo) and norm(p["name"]) not in on and norm(p["name"]) not in aafc:
                bad.append(f"{p['name']}: {key} {v}, but he is not on the official list (it goes down to {lo})")

    # ---- keep everyone who reaches a top 50 in any view ----
    def total(p, kind, n):
        cap = 9999 if n is None else p["first"] + n - 1
        whole, parts = cap >= p["last"], {"tot": ("pass", "rush", "rec")}.get(kind, (kind,))
        if kind == "tot" and p["miss"] and whole and "tot" in p["car"]:
            return p["car"]["tot"]
        t = 0
        for c in parts:
            if c in p["miss"]:
                if not whole or c not in p["car"]:
                    return None
                t += p["car"][c]
            else:
                t += sum(s[COL[c]] for y, s in p["s"].items() if y <= cap)
        return t
    keep = {U.ALLEN}
    for pos in ("ALL", "QB", "RB"):
        grp = [p for p in people.values() if pos == "ALL" or p["pos"] == pos]
        for kind in ("tot",) + tuple(COL):
            for n in list(range(1, MAX_N + 1)) + [None]:
                sc = sorted(((v, p["id"]) for p in grp for v in [total(p, kind, n)] if v and v > 0), reverse=True)
                cut = sc[TOP - 1][0] if len(sc) >= TOP else 1
                cut = max(cut, 2) if len(sc) > 2 * TOP else cut
                keep.update(i for v, i in sc if v >= cut)
    out = []
    for p in sorted((people[i] for i in keep), key=lambda p: p["name"]):
        q = {k: p[k] for k in ("id", "name", "pos", "first", "last")}
        q["s"] = [[y] + s for y, s in sorted(p["s"].items())]
        if p["miss"]: q["miss"] = sorted(p["miss"])
        if p["car"]: q["car"] = p["car"]
        out.append(q)
    path = os.path.join(U.OUT, "mtn-post.json")
    with open(path, "w") as f:
        f.write('{"through":%d,"cols":["pass","rush","rec","py","ry","g"],"players":[\n' % (U.SEASON - 1))
        f.write(",\n".join(json.dumps(p, separators=(",", ":"), ensure_ascii=False) for p in out) + "\n]}\n")
    print(f"{len(out)} of {len(people)} players kept, {os.path.getsize(path) // 1024} KB")
    print("notes:"); [print("  " + x) for x in notes]
    print("MISMATCHES:" if bad else "every official total matches"); [print("  " + x) for x in bad]


if __name__ == "__main__":
    main()
