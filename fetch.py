import json, os, urllib.request

USER = "searchingforanunusedname"  # Chess.com requires lowercase
MONTHS = 3  # last 3 months
UA = {"User-Agent": "chesslab/0.1 (personal use)"}

def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

os.makedirs("data", exist_ok=True)
seen_path = "data/seen.json"
seen = set(json.load(open(seen_path))) if os.path.exists(seen_path) else set()

archives = get(f"https://api.chess.com/pub/player/{USER}/games/archives")["archives"]
new = 0
with open("data/games.pgn", "a", encoding="utf-8") as out:
    for url in archives[-MONTHS:]:
        for g in get(url)["games"]:
            if g["url"] in seen or not g.get("pgn") or g.get("rules") != "chess":
                continue
            out.write(g["pgn"].strip() + "\n\n")
            seen.add(g["url"])
            new += 1
json.dump(sorted(seen), open(seen_path, "w"))
print(f"new: {new} | total: {len(seen)}")
