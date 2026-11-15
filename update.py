"""Visit BrawlCompare for one player tag (same requests the site makes when you
open your profile) and append a snapshot to progress.csv."""
import csv, json, os, sys, time, urllib.request
from datetime import datetime, timezone

TAG = os.environ.get("PLAYER_TAG", "CUVVRY0Y").lstrip("#")
BASE = "https://www.brawlcompare.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; progress-logger)", "Accept": "application/json"}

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

# Same three calls the profile page makes. The history call is the one that
# shows your tracked progress on the site.
player = get(f"/api/players/{TAG}")["player"]
get(f"/api/players/{TAG}/battlelog")
get(f"/api/players/{TAG}/history?range=all")

row = {
    "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "name": player["name"],
    "trophies": player["trophies"],
    "highest_trophies": player["highestTrophies"],
    "exp_level": player["expLevel"],
    "victories_3v3": player["victories3v3"],
    "ranked_elo": player.get("ranked", {}).get("elo", ""),
}
new = not os.path.exists("progress.csv")
with open("progress.csv", "a", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=row.keys())
    if new:
        w.writeheader()
    w.writerow(row)
print("Logged:", row)
