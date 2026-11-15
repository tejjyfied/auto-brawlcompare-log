"""Visit BrawlCompare for one player tag (same requests the site makes when you
open your profile), then log progress:
  - progress.csv : one row per run (trophy change, wins, losses, win rate)
  - battles.csv  : every battle seen once, so nothing is counted twice
"""
import csv, json, os, sys, time, urllib.request
from datetime import datetime, timezone

TAG = os.environ.get("PLAYER_TAG", "CUVVRY0Y").lstrip("#")
BASE = "https://www.brawlcompare.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; progress-logger)", "Accept": "application/json"}

PROGRESS = "progress.csv"
BATTLES = "battles.csv"
P_FIELDS = ["time_utc", "name", "trophies", "trophy_change", "new_battles",
            "wins", "losses", "win_rate_pct", "highest_trophies",
            "exp_level", "victories_3v3", "ranked_elo"]
B_FIELDS = ["key", "battle_time", "mode", "map", "brawler", "result", "rank", "trophy_change"]


def get(path, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(BASE + path, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:
            print(f"{path} attempt {i+1} failed: {e}", file=sys.stderr)
            time.sleep(5 * (i + 1))
    raise SystemExit(f"Giving up on {path}")


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def outcome(battle):
    """'win', 'loss' or None. Showdown has no result, so use the trophy change."""
    res = (battle.get("result") or "").lower()
    if res == "victory":
        return "win"
    if res == "defeat":
        return "loss"
    if res:  # draw
        return None
    tc = battle.get("trophyChange")
    if tc is None or tc == 0:
        return None
    return "win" if tc > 0 else "loss"


def main():
    # Same three calls the profile page makes. The history call is the one
    # that shows your tracked progress on the site.
    player = get(f"/api/players/{TAG}")["player"]
    battles = get(f"/api/players/{TAG}/battlelog").get("battles", [])
    get(f"/api/players/{TAG}/history?range=all")

    progress = read_csv(PROGRESS)
    seen_rows = read_csv(BATTLES)
    seen = {r["key"] for r in seen_rows}
    first_run_with_battles = not os.path.exists(BATTLES)

    new = [b for b in battles if b["key"] not in seen]
    for b in new:
        seen_rows.append({
            "key": b["key"], "battle_time": b.get("battleTime"),
            "mode": b.get("mode"), "map": b.get("map"),
            "brawler": (b.get("brawler") or {}).get("name"),
            "result": b.get("result") or outcome(b) or "",
            "rank": b.get("rank") or "", "trophy_change": b.get("trophyChange", ""),
        })
    write_csv(BATTLES, B_FIELDS, seen_rows)

    # The very first time battles.csv is created, those battles were played
    # before logging started, so don't count them in this row.
    counted = [] if first_run_with_battles else new
    wins = sum(outcome(b) == "win" for b in counted)
    losses = sum(outcome(b) == "loss" for b in counted)
    rate = round(100 * wins / (wins + losses), 1) if wins + losses else ""

    prev = int(progress[-1]["trophies"]) if progress else None
    row = {
        "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "name": player["name"],
        "trophies": player["trophies"],
        "trophy_change": player["trophies"] - prev if prev is not None else 0,
        "new_battles": len(counted),
        "wins": wins, "losses": losses, "win_rate_pct": rate,
        "highest_trophies": player["highestTrophies"],
        "exp_level": player["expLevel"],
        "victories_3v3": player["victories3v3"],
        "ranked_elo": player.get("ranked", {}).get("elo", ""),
    }
    write_csv(PROGRESS, P_FIELDS, progress + [row])  # also upgrades the old header
    print("Logged:", row)


if __name__ == "__main__":
    main()
