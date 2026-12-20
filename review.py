import chess, chess.engine, chess.pgn, io, json, math, os, re, threading, time, urllib.request, uuid
from taunts import roast, praise
import vision

BASE = os.path.dirname(os.path.abspath(__file__))
FAVS = os.path.join(BASE, "data", "favs.json")
ME_USER = "searchingforanunusedname"
LIM = chess.engine.Limit(depth=10, time=0.6)
LIM_DEEP = chess.engine.Limit(depth=14, time=2.0)
MV = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
JOBS = {}
_steps = None
_engine = None
_legal = None


def init(steps_fn, engine_fn=None, legal_fn=None):
    global _steps, _engine, _legal
    _steps, _engine, _legal = steps_fn, engine_fn, legal_fn


def legal(fen):
    return {"legal": _legal(chess.Board(fen))}


def check_move(fen, uci, wb):
    """Engine verdict on a guessed move: win% lost versus the best win% before the move."""
    b = chess.Board(fen)
    try:
        mv = chess.Move.from_uci(uci)
    except ValueError:
        return {"error": "bad move"}
    if mv not in b.legal_moves:
        return {"error": "illegal move"}
    mover = b.turn
    san = b.san(mv)
    b.push(mv)
    if b.is_checkmate():
        wa = 100.0
    elif b.is_game_over():
        wa = 50.0
    else:
        wa = 100 - mover_wp(_engine().analyse(b, chess.engine.Limit(depth=10, time=0.6)), b)
    return {"san": san, "loss": round(max(0.0, float(wb) - wa)), "wa": round(wa)}


def wp(cp):
    return 50 + 50 * (2 / (1 + math.exp(-0.00368 * cp)) - 1)


def tier(loss):
    return "huge" if loss >= 50 else "big" if loss >= 25 else "mild"


def mover_wp(info, board):
    if info is None:
        return 0.0 if board.is_checkmate() else 50.0
    return wp(info["score"].pov(board.turn).score(mate_score=10000))


def ev_text(info, board):
    if info is None:
        return "#0" if board.is_checkmate() else "0.0"
    sc = info["score"].white()
    if sc.is_mate():
        m = sc.mate()
        return ("" if m > 0 else "-") + "M" + str(abs(m))
    return "%+.1f" % (sc.score() / 100)


def mat(board, color):
    t = 0
    for p in board.piece_map().values():
        t += MV[p.piece_type] if p.color == color else -MV[p.piece_type]
    return t


def is_sac(bd, m, af, mover):
    """Real piece sacrifice: after the move, the opponent can win >= 2 points net by exchanges."""
    opp = not mover
    got = 0
    if bd.is_en_passant(m):
        got = 1
    else:
        cp = bd.piece_at(m.to_square)
        if cp:
            got = MV[cp.piece_type]
    worst = 0
    for sq, pc in af.piece_map().items():
        if pc.color != mover or pc.piece_type in (chess.KING, chess.PAWN):
            continue
        worst = max(worst, vision.gain_on(af, sq, opp))
    return worst >= 3 and got - worst <= -2


PN = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
      chess.ROOK: "rook", chess.QUEEN: "queen", chess.KING: "king"}


def explain(bd, m, af, mover):
    """Short, concrete reasons why a move is useful (facts only, from the board)."""
    why = []
    pc = bd.piece_at(m.from_square)
    mover_name = "white" if mover else "black"
    if bd.is_castling(m):
        why.append("Castles: the king gets safe and the rook joins the game.")
    elif bd.is_capture(m):
        cap = bd.piece_at(m.to_square)
        cname = PN[cap.piece_type] if cap else "pawn"
        why.append("Captures the %s on %s." % (cname, chess.square_name(m.to_square)))
    if m.promotion:
        why.append("Promotes to a %s." % PN[m.promotion])
    if af.is_checkmate():
        why.append("Checkmate.")
    elif af.is_check():
        why.append("Gives check, so the opponent must answer it.")
    hang_after = vision.hanging(af)
    threats = [h for h in hang_after if h["color"] != mover_name]
    for h in threats[:2]:
        why.append("Threatens the %s on %s (%s)." % (h["name"], h["sq"], h["why"].split(" (")[0]))
    mine_before = {h["sq"]: h for h in vision.hanging(bd) if h["color"] == mover_name}
    mine_after = {h["sq"] for h in hang_after if h["color"] == mover_name}
    from_sq = chess.square_name(m.from_square)
    for sq, h in mine_before.items():
        if sq == from_sq and chess.square_name(m.to_square) not in mine_after:
            why.append("Moves the attacked %s to safety." % h["name"])
        elif sq != from_sq and sq not in mine_after:
            why.append("Saves the %s on %s." % (h["name"], sq))
    targets = []
    for sq in af.attacks(m.to_square):
        p = af.piece_at(sq)
        if p and p.color != mover and p.piece_type != chess.KING and (MV[p.piece_type] >= 3 or chess.square_name(sq) in {t["sq"] for t in threats}):
            targets.append(PN[p.piece_type])
    if len(targets) >= 2:
        why.append("Fork: attacks the %s and the %s at the same time." % (targets[0], targets[1]))
    back = 0 if mover else 7
    if pc.piece_type in (chess.KNIGHT, chess.BISHOP) and bd.fullmove_number <= 12 and chess.square_rank(m.from_square) == back:
        why.append("Develops the %s toward the center." % PN[pc.piece_type])
    if pc.piece_type == chess.PAWN and bd.fullmove_number <= 10 and chess.square_name(m.to_square) in ("e4", "d4", "e5", "d5"):
        why.append("Fights for the center.")
    if not why:
        why.append("A quiet move that improves the position without any immediate tactic.")
    return why[:4]


CENTER = [chess.D4, chess.E4, chess.D5, chess.E5]


def ctrl(b, sq, color):
    return len(b.attackers(color, sq))


def outposts(b, opp):
    """Squares in the mover's half where an `opp` piece would sit stably: supported by an opp pawn and
    no pawn of the other side can ever challenge it (approximation)."""
    mover = not opp
    out = set()
    for sq in chess.SQUARES:
        rel = chess.square_rank(sq) if mover == chess.WHITE else 7 - chess.square_rank(sq)
        if rel not in (2, 3, 4):
            continue
        p = b.piece_at(sq)
        if p and not (p.color == opp and p.piece_type in (chess.KNIGHT, chess.BISHOP)):
            continue
        if not any(b.piece_type_at(a) == chess.PAWN for a in b.attackers(opp, sq)):
            continue
        f, can = chess.square_file(sq), False
        for ff in (f - 1, f + 1):
            if 0 <= ff <= 7:
                for rr in range(0, rel):
                    real = rr if mover == chess.WHITE else 7 - rr
                    q = b.piece_at(chess.square(ff, real))
                    if q and q.color == mover and q.piece_type == chess.PAWN:
                        can = True
        if not can:
            out.add(sq)
    return out


def tactical_loss(af, pv, mover):
    """True if the opponent wins material by capture within the first 3 plies of the best line."""
    t = af.copy()
    for mv in (pv or [])[:3]:
        if t.turn != mover and t.is_capture(mv):
            return True
        t.push(mv)
    return False


def key_squares(bd, af, mover):
    """Positional damage of a move: central squares given up, king-zone squares weakened, outposts handed over."""
    opp = not mover
    out = []
    for sq in sorted(outposts(af, opp) - outposts(bd, opp)):
        n = chess.square_name(sq)
        out.append({"sq": n, "kind": "outpost",
                    "text": "Gives the opponent a stable outpost on %s: a pawn supports it and none of your pawns can ever challenge it." % n})
    for sq in CENTER:
        mb, ob, ma, oa = ctrl(bd, sq, mover), ctrl(bd, sq, opp), ctrl(af, sq, mover), ctrl(af, sq, opp)
        if mb >= ob and mb > 0 and ma < oa and ma < mb:
            n = chess.square_name(sq)
            out.append({"sq": n, "kind": "center",
                        "text": "You gave up control of the central square %s (control was %d vs %d, now %d vs %d)." % (n, mb, ob, ma, oa)})
    k = af.king(mover)
    if k is not None:
        for sq in chess.SquareSet(chess.BB_KING_ATTACKS[k]):
            mb, ob, ma, oa = ctrl(bd, sq, mover), ctrl(bd, sq, opp), ctrl(af, sq, mover), ctrl(af, sq, opp)
            if oa > ma and not ob > mb and af.piece_at(sq) is None:
                n = chess.square_name(sq)
                out.append({"sq": n, "kind": "king",
                            "text": "Weakens %s next to your king (they control it %d vs %d)." % (n, oa, ma)})
    return out[:4]


def classify(loss, brilliant):
    if brilliant:
        return "brilliant"
    if loss < 2:
        return "best"
    if loss < 5:
        return "good"
    if loss < 10:
        return "inaccuracy"
    if loss < 20:
        return "mistake"
    return "blunder"


def move_acc(loss):
    return max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * loss) - 3.1669))


def game_acc(wins, per_color):
    """Lichess-style: average of volatility-weighted mean and harmonic mean of per-move accuracy."""
    n = len(wins) - 1
    ws = max(2, min(8, n // 10))
    out = {}
    for color in ("white", "black"):
        accs, weights = [], []
        for i, (c, acc) in enumerate(per_color):
            if c != color:
                continue
            seg = wins[max(0, i - ws // 2): i + ws // 2 + 2]
            mu = sum(seg) / len(seg)
            sd = math.sqrt(sum((v - mu) ** 2 for v in seg) / len(seg))
            weights.append(max(0.5, min(12.0, sd)))
            accs.append(acc)
        if not accs:
            continue
        wm = sum(a * w for a, w in zip(accs, weights)) / sum(weights)
        hm = len(accs) / sum(1.0 / max(a, 0.01) for a in accs)
        out[color] = round((wm + hm) / 2)
    return out


def parse(text):
    text = text.strip()
    if not text:
        raise ValueError("Nothing pasted")
    if "[" in text or re.search(r"\b1\.", text):
        game = chess.pgn.read_game(io.StringIO(text))
        if game is None:
            raise ValueError("Could not read the PGN")
        start = game.board()
        moves = list(game.mainline_moves())
        if not moves and "FEN" not in game.headers:
            raise ValueError("The PGN has no moves")
        return game.headers, start, moves
    try:
        start = chess.Board(text)
    except ValueError:
        raise ValueError("Not a valid PGN or FEN")
    return {}, start, []


def run(job, headers, start, moves, text, lim):
    eng = None
    try:
        eng = chess.engine.SimpleEngine.popen_uci("stockfish")
        eng.configure({"Threads": 1, "Hash": 16})
        positions = [start.copy()]
        b = start.copy()
        for m in moves:
            b.push(m)
            positions.append(b.copy())
        job["total"] = len(positions)
        infos, seconds = [], []
        for i, bd in enumerate(positions):
            if bd.is_game_over():
                infos.append(None)
                seconds.append(None)
            else:
                lst = eng.analyse(bd, lim, multipv=2)
                infos.append(lst[0])
                seconds.append(lst[1] if len(lst) > 1 else None)
            job["done"] = i + 1
        out = []
        wins, per = [], []
        for i, m in enumerate(moves):
            bd, af = positions[i], positions[i + 1]
            mover = bd.turn
            inf, inf2 = infos[i], infos[i + 1]
            best = inf["pv"][0] if inf and inf.get("pv") else None
            wb = mover_wp(inf, bd)
            wa = 100 - mover_wp(inf2, af)
            loss = 0.0 if m == best else max(0.0, wb - wa)
            brill = loss < 2 and 25 <= wb <= 75 and wa >= 45 and is_sac(bd, m, af, mover)
            tag = classify(loss, brill)
            if tag == "best" and seconds[i] is not None and wb - mover_wp(seconds[i], bd) >= 15:
                tag = "great"
            msg = ""
            if tag in ("mistake", "blunder"):
                msg = roast(tier(loss))
            elif tag == "brilliant":
                msg = praise("brilliant")
            x = mover_wp(inf2, af)
            wpw = x if af.turn == chess.WHITE else 100 - x
            w0 = mover_wp(inf, bd)
            wins.append(w0 if bd.turn == chess.WHITE else 100 - w0)
            per.append(("white" if mover else "black", move_acc(loss)))
            out.append({
                "n": i + 1, "color": "white" if mover else "black", "num": bd.fullmove_number,
                "san": bd.san(m), "uci": m.uci(), "fen_before": bd.fen(), "fen_after": af.fen(),
                "best_san": bd.san(best) if best else "", "best_uci": best.uci() if best else "",
                "acc": round(move_acc(loss)), "wb": round(wb), "wa": round(wa), "loss": round(loss), "tag": tag, "msg": msg,
                "ev": ev_text(inf2, af), "wpw": round(wpw),
                "chk": chess.square_name(af.king(af.turn)) if af.is_check() else None, "mate": af.is_checkmate(),
                "why": explain(bd, m, af, mover),
                "key": key_squares(bd, af, mover) if loss >= 5 and not tactical_loss(af, (inf2 or {}).get("pv"), mover) else [],
                "after_pv": _steps(af, inf2["pv"][:4], mover) if inf2 and inf2.get("pv") else [],
                "best_pv": _steps(bd, inf["pv"][:5], mover) if inf and inf.get("pv") else [],
                "punish": _steps(af, inf2["pv"][:4], mover) if loss >= 15 and inf2 and inf2.get("pv") else [],
            })
        wins.append(wpw if moves else 50)
        r0 = infos[0]
        x0 = mover_wp(r0, positions[0])
        root = {"best_san": positions[0].san(r0["pv"][0]) if r0 and r0.get("pv") else "",
                "best_pv": _steps(positions[0], r0["pv"][:6], positions[0].turn) if r0 and r0.get("pv") else [],
                "wpw": round(x0 if positions[0].turn == chess.WHITE else 100 - x0),
                "ev": ev_text(r0, positions[0])}
        w, bl = headers.get("White", "White"), headers.get("Black", "Black")
        me = "white" if w.lower() == ME_USER else "black" if bl.lower() == ME_USER else None
        job["result"] = {"start": start.fen(), "moves": out, "root": root, "white": w, "black": bl,
                         "result": headers.get("Result", "*"), "date": headers.get("Date", ""),
                         "me": me, "pgn": text[:100000], "acc": game_acc(wins, per)}
        job["status"] = "done"
    except Exception as e:
        job["status"], job["error"] = "error", str(e)
    finally:
        if eng:
            try:
                eng.quit()
            except Exception:
                pass


def start(text, deep=False):
    try:
        headers, start_board, moves = parse(text)
    except ValueError as e:
        return {"error": str(e)}
    jid = uuid.uuid4().hex[:8]
    job = {"status": "running", "done": 0, "total": len(moves) + 1, "error": None, "result": None}
    JOBS[jid] = job
    threading.Thread(target=run, args=(job, headers, start_board, moves, text, LIM_DEEP if deep else LIM), daemon=True).start()
    return {"id": jid}


def status(jid):
    j = JOBS.get(jid)
    if not j:
        return {"error": "unknown job"}
    return {"status": j["status"], "done": j["done"], "total": j["total"], "error": j["error"]}


def game(jid):
    j = JOBS.get(jid)
    if not j or j["status"] != "done":
        return {"error": "not ready"}
    return j["result"]


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ChessLab/1.0 (personal use)"})
    return json.load(urllib.request.urlopen(req, timeout=20))


def user_games(user):
    user = user.strip().lower()
    if not user:
        return {"error": "Type a username"}
    try:
        arch = _get("https://api.chess.com/pub/player/%s/games/archives" % user)["archives"]
    except Exception as e:
        return {"error": "Could not fetch this user (%s)" % e}
    games = []
    for url in reversed(arch[-3:]):
        try:
            gl = _get(url)["games"]
        except Exception:
            continue
        for g in reversed(gl):
            if g.get("rules") != "chess" or not g.get("pgn"):
                continue
            wr, br = g["white"].get("result"), g["black"].get("result")
            res = "1-0" if wr == "win" else "0-1" if br == "win" else "1/2-1/2"
            games.append({"white": g["white"]["username"], "black": g["black"]["username"], "result": res,
                          "tc": g.get("time_class", ""), "date": time.strftime("%Y-%m-%d", time.gmtime(g.get("end_time", 0))),
                          "pgn": g["pgn"]})
            if len(games) >= 25:
                break
        if len(games) >= 25:
            break
    return {"games": games}


def _load_favs():
    return json.load(open(FAVS, encoding="utf-8")) if os.path.exists(FAVS) else []


def favs():
    return {"favs": _load_favs()}


def fav_add(pgn, label):
    f = _load_favs()
    f.append({"label": label, "pgn": pgn})
    json.dump(f, open(FAVS, "w", encoding="utf-8"))
    return {"ok": True, "count": len(f)}


def fav_del(idx):
    f = _load_favs()
    if 0 <= idx < len(f):
        f.pop(idx)
        json.dump(f, open(FAVS, "w", encoding="utf-8"))
    return {"favs": f}
