import chess, chess.engine, json, math, os, random, sys, time
from taunts import roast, praise

DATA = "data/analysis.jsonl"
PROG = "data/progress.json"
MIN_LOSS = 30      # only train on real blunders
MIN_WP = 20        # skip positions that were already lost
ACCEPT = 10        # other moves within 10% of best also count
DEPTH = 10
DAY = 86400
INTERVALS = [0, DAY, 3 * DAY, 7 * DAY, 21 * DAY]  # per box 0..4

def wp(cp):
    return 50 + 50 * (2 / (1 + math.exp(-0.00368 * cp)) - 1)

def tier(loss):
    return "huge" if loss >= 50 else "big" if loss >= 25 else "mild"

def load_puzzles():
    out, seen = [], set()
    for line in open(DATA, encoding="utf-8"):
        g = json.loads(line)
        me = chess.WHITE if g["me"] == "white" else chess.BLACK
        for r in g["moves"]:
            if r["loss"] < MIN_LOSS or r["wp_best"] < MIN_WP or not r["best"]:
                continue
            key = f'{g["link"]}#{r["i"]}'
            if key in seen:
                continue
            seen.add(key)
            out.append({**r, "key": key, "link": g["link"], "me": me})
    return out

def show(b, me):
    ranks = range(7, -1, -1) if me == chess.WHITE else range(8)
    files = range(8) if me == chess.WHITE else range(7, -1, -1)
    print()
    for r in ranks:
        row = [b.piece_at(chess.square(f, r)).symbol() if b.piece_at(chess.square(f, r)) else "." for f in files]
        print(f"{r + 1}  " + " ".join(row))
    print("   " + " ".join("abcdefgh"[f] for f in files))
    print()

def san_line(board, moves):
    b, out = board.copy(), []
    for i, m in enumerate(moves):
        if b.turn == chess.WHITE:
            prefix = f"{b.fullmove_number}."
        else:
            prefix = f"{b.fullmove_number}..." if i == 0 else ""
        out.append(prefix + b.san(m))
        b.push(m)
    return " ".join(out)

def parse(b, text):
    t = text.strip().replace(" ", "")
    if t.lower().replace("0", "o") in ("o-o", "o-o-o"):
        t = t.upper().replace("0", "O")
    cands = [t]
    if t[:1] in ("n", "b", "r", "q", "k"):
        cands.append(t[0].upper() + t[1:])
    for c in cands:
        for fn in (b.parse_san, b.parse_uci):
            try:
                return fn(c)
            except ValueError:
                pass
    return None

def load_prog():
    return json.load(open(PROG)) if os.path.exists(PROG) else {}

def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    puzzles = load_puzzles()
    prog = load_prog()
    now = time.time()
    due = sorted([p for p in puzzles if p["key"] in prog and prog[p["key"]]["due"] <= now],
                 key=lambda p: prog[p["key"]]["due"])
    new = sorted([p for p in puzzles if p["key"] not in prog], key=lambda p: -p["loss"])
    queue = (due + new)[:n]
    random.shuffle(queue)
    print(f"{len(puzzles)} puzzles from your games | due: {len(due)} | new: {len(new)} | this session: {len(queue)}")
    print("Uppercase = White, lowercase = Black. Type moves like Nf3, Qxd7+, O-O or e2e4.")
    if not queue:
        print("Nothing due. Come back later.")
        return

    eng = chess.engine.SimpleEngine.popen_uci("stockfish")
    eng.configure({"Threads": 1, "Hash": 32})
    lim = chess.engine.Limit(depth=DEPTH, time=0.6)
    solved = played = 0

    for idx, p in enumerate(queue, 1):
        b = chess.Board(p["fen"])
        me = p["me"]
        best = b.parse_san(p["best"])
        mate = "#" in p["best"]
        print("\n" + "=" * 30)
        print(f"[{idx}/{len(queue)}]  {'White' if me == chess.WHITE else 'Black'} to move. Find the best move.")
        show(b, me)
        ok, quit_now, mv = False, False, None
        while True:
            a = input("move (h=hint, s=skip, q=quit): ").strip()
            if a == "q":
                quit_now = True
                break
            if a == "s":
                break
            if a == "h":
                name = chess.piece_name(b.piece_at(best.from_square).piece_type).capitalize()
                print(f"Hint: move your {name}." + (" There is a forced MATE." if mate else ""))
                continue
            mv = parse(b, a)
            if mv is None:
                print("Not a legal move here, try again.")
                continue
            break
        if quit_now:
            break
        played += 1

        if mv is not None:
            after = b.copy()
            after.push(mv)
            if mv == best:
                ok = True
                print(praise("great" if mate else "good"))
            else:
                pv = []
                if after.is_checkmate():
                    w = 100.0
                elif after.is_game_over():
                    w = 50.0
                else:
                    info = eng.analyse(after, lim)
                    w = wp(info["score"].pov(me).score(mate_score=10000))
                    pv = info.get("pv", [])
                loss = p["wp_best"] - w
                if loss < ACCEPT:
                    ok = True
                    print(f"Different move but also strong. Engine's pick: {p['best']}")
                else:
                    print(roast(tier(loss)))
                    print(f"Your move {b.san(mv)} loses {loss:.0f}% win chance.")
                    if pv:
                        print("Punishment :", san_line(after, pv[:5]))
                    print("Best was   :", p["best"])
        else:
            print("Skipped. Best was:", p["best"])

        print(f"(In the real game you played {p['san']}, -{p['loss']:.0f}%)")
        print(p["link"])
        solved += ok
        e = prog.get(p["key"], {"box": 0})
        e["box"] = min(e["box"] + 1, 4) if ok else 0
        e["due"] = time.time() + INTERVALS[e["box"]]
        prog[p["key"]] = e
        json.dump(prog, open(PROG, "w"))
        if input("Enter = next, q = quit: ").strip().lower() == "q":
            break

    eng.quit()
    if played:
        print(f"\nSession: {solved}/{played} correct ({100 * solved // played}%)")

main()
