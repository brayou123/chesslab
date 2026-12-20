import chess, chess.pgn, chess.engine, math, json, os, sys, time

ME = "searchingforanunusedname"
DEPTH = 10
TIME = 1.0          # max seconds per position
SKIP_PLIES = 6      # ignore the first 3 moves (book)
OUT = "data/analysis.jsonl"
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

def wp(cp):
    return 50 + 50 * (2 / (1 + math.exp(-0.00368 * cp)) - 1)

def material(b, color):
    return sum(v * len(b.pieces(p, color)) for p, v in VAL.items())

def balance(b, me):
    return material(b, me) - material(b, not me)

def look(eng, b, n):
    return eng.analyse(b, chess.engine.Limit(depth=DEPTH, time=TIME), multipv=n)

done = set()
if os.path.exists(OUT):
    for line in open(OUT, encoding="utf-8"):
        done.add(json.loads(line)["link"])

eng = chess.engine.SimpleEngine.popen_uci("stockfish")
eng.configure({"Threads": 1, "Hash": 32})

max_games = int(sys.argv[1]) if len(sys.argv) > 1 else 10**9
count = 0

with open("data/games.pgn", encoding="utf-8") as f, open(OUT, "a", encoding="utf-8") as out:
    while (g := chess.pgn.read_game(f)):
        link = g.headers.get("Link", "")
        if link in done:
            continue
        if count >= max_games:
            break
        count += 1
        t0 = time.time()
        me_white = g.headers["White"].lower() == ME
        me = chess.WHITE if me_white else chess.BLACK
        b = g.board()
        recs = []
        for i, mv in enumerate(g.mainline_moves()):
            if b.turn != me or i < SKIP_PLIES:
                b.push(mv)
                continue
            top = look(eng, b, 2)
            best_cp = top[0]["score"].pov(me).score(mate_score=10000)
            second_cp = top[1]["score"].pov(me).score(mate_score=10000) if len(top) > 1 else None
            best_pv = top[0].get("pv", [])
            best_san = b.san(best_pv[0]) if best_pv else ""
            san, fen = b.san(mv), b.fen()
            bal_before = balance(b, me)
            b.push(mv)
            reply_san, swing = "", 0
            if b.is_checkmate():
                after_cp = 10000
            elif b.is_game_over():
                after_cp = 0
            else:
                nxt = look(eng, b, 1)[0]
                after_cp = nxt["score"].pov(me).score(mate_score=10000)
                rp = nxt.get("pv", [])
                if rp:
                    reply_san = b.san(rp[0])
                    b.push(rp[0])
                    swing = bal_before - balance(b, me)
                    b.pop()
            wb, wa = wp(best_cp), wp(after_cp)
            loss = 0 if san == best_san else max(0, wb - wa)
            recs.append({
                "i": i, "fen": fen, "san": san, "best": best_san,
                "wp_best": round(wb, 1), "wp_after": round(wa, 1), "loss": round(loss, 1),
                "only_move": bool(san == best_san and second_cp is not None and wb - wp(second_cp) >= 15),
                "swing": swing, "reply": reply_san,
            })
        out.write(json.dumps({"link": link, "me": "white" if me_white else "black",
                              "result": g.headers.get("Result"), "tc": g.headers.get("TimeControl"),
                              "date": g.headers.get("Date"), "moves": recs}) + "\n")
        out.flush()
        print(f"{count}. {g.headers['White']} vs {g.headers['Black']}: {len(recs)} moves, {time.time()-t0:.0f}s", flush=True)

eng.quit()
print("done")
