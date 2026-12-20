import json, collections

LINES = [json.loads(l) for l in open("data/analysis.jsonl", encoding="utf-8")]
MISTAKE, BLUNDER = 15, 30

def phase(r):
    pieces = sum(1 for c in r["fen"].split()[0] if c.isalpha())
    if r["i"] < 24:
        return "opening"
    return "endgame" if pieces <= 12 else "middlegame"

def kind(r):
    if r["swing"] >= 3:
        return "hung piece / lost material"
    if r["wp_best"] >= 80 and r["wp_after"] < 60:
        return "blown winning position"
    if r["swing"] >= 1:
        return "lost pawn / small material"
    if "x" in r["best"] or "+" in r["best"]:
        return "missed tactic (capture/check)"
    return "positional / quiet move"

def bar(n, total):
    k = round(20 * n / total) if total else 0
    return "#" * k + "." * (20 - k)

cat, ph, ph_total = collections.Counter(), collections.Counter(), collections.Counter()
moves = mistakes = blunders = only = brilliant = 0
total_loss = 0.0
worst, export = [], []

for g in LINES:
    for r in g["moves"]:
        moves += 1
        p = phase(r)
        ph_total[p] += 1
        total_loss += r["loss"]
        if r["only_move"]:
            only += 1
            if r["swing"] >= 2:
                brilliant += 1
        if r["loss"] >= MISTAKE:
            mistakes += 1
            blunders += r["loss"] >= BLUNDER
            k = kind(r)
            cat[k] += 1
            ph[p] += 1
            worst.append((r["loss"], g["link"], r["san"], r["best"], k))
            export.append({"game": g["link"], "fen": r["fen"], "move": r["san"], "loss": r["loss"]})

print(f"games: {len(LINES)} | your moves: {moves}")
print(f"avg win-chance loss/move: {total_loss / moves:.1f}%")
print(f"mistakes (>={MISTAKE}%): {mistakes} | blunders (>={BLUNDER}%): {blunders}")
print(f"only-moves found: {only} | brilliant candidates: {brilliant}")

print("\n-- mistake types --")
for k, n in cat.most_common():
    print(f"{k:32s} {bar(n, mistakes)} {n} ({100 * n / mistakes:.0f}%)")

print("\n-- mistakes per phase (rate per 100 moves) --")
for p in ("opening", "middlegame", "endgame"):
    print(f"{p:12s} {ph[p]:4d} mistakes / {ph_total[p]:5d} moves = {100 * ph[p] / max(1, ph_total[p]):.1f}")

print("\n-- worst 10 --")
for loss, link, san, best, k in sorted(worst, reverse=True)[:10]:
    print(f"-{loss:.0f}%  played {san}, best {best}  [{k}]  {link}")

json.dump(export, open("data/mistakes.json", "w"), indent=1)
print(f"\nexported {len(export)} mistakes to data/mistakes.json (punish.py now uses all games)")
