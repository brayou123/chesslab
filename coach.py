import chess, chess.engine, chess.pgn, json, os, random, time, uuid
import openings, review
from taunts import roast, praise

BASE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(BASE, "data", "coach.json")
ME_NAME = "SearchingForAnUnusedName"
GAMES = {}
_eng = None
_rng = [1320, 3190]


def eng():
    global _eng
    if _eng is None:
        _eng = chess.engine.SimpleEngine.popen_uci("stockfish")
        _eng.configure({"Threads": 1, "Hash": 16})
        o = _eng.options.get("UCI_Elo")
        if o is not None and o.min is not None and o.max is not None:
            _rng[0], _rng[1] = int(o.min), int(o.max)
    return _eng


def clamp(elo):
    eng()
    return int(max(_rng[0], min(_rng[1], round(elo))))


def set_strength(elo):
    e = eng()
    if "UCI_Elo" in e.options and "UCI_LimitStrength" in e.options:
        e.configure({"UCI_LimitStrength": True, "UCI_Elo": clamp(elo)})
    elif "Skill Level" in e.options:
        e.configure({"Skill Level": max(0, min(20, round((elo - 800) / 110)))})


def load():
    if os.path.exists(STORE):
        return json.load(open(STORE, encoding="utf-8"))
    return {"elo": 1000.0, "games": 0, "log": []}


def save(s):
    json.dump(s, open(STORE, "w", encoding="utf-8"))


def legal_map(b):
    out = {}
    for m in b.legal_moves:
        f, t = chess.square_name(m.from_square), chess.square_name(m.to_square)
        out.setdefault(f, [])
        if t not in out[f]:
            out[f].append(t)
    return out


def stats():
    s = load()
    eng()
    return {"elo": round(s["elo"]), "games": s["games"], "auto": clamp(round(s["elo"] / 10) * 10),
            "min": _rng[0], "max": _rng[1], "log": s["log"][-5:]}


def seed(elo):
    s = load()
    if s["games"] == 0:
        s["elo"] = float(max(400, min(2800, int(elo))))
        save(s)
    return stats()


def state(g, **extra):
    b = g["board"]
    out = {"id": g["id"], "fen": b.fen(), "me": "white" if g["me"] else "black", "opp": g["opp"],
           "last": b.move_stack[-1].uci() if b.move_stack else None,
           "chk": chess.square_name(b.king(b.turn)) if b.is_check() else None,
           "mate": b.is_checkmate(), "over": g["over"],
           "legal": {} if g["over"] else legal_map(b)}
    out.update(extra)
    return out


def engine_move(g):
    set_strength(g["opp"])
    res = eng().play(g["board"], chess.engine.Limit(time=0.5))
    mv = res.move
    san = g["board"].san(mv)
    g["board"].push(mv)
    return {"uci": mv.uci(), "san": san}


def new(color, delta):
    st = stats()
    opp = clamp(st["auto"] + int(delta))
    me = random.choice([True, False]) if color == "random" else (color == "white")
    g = {"id": uuid.uuid4().hex[:8], "board": chess.Board(), "me": me, "opp": opp, "over": False}
    GAMES[g["id"]] = g
    reply = None
    if not me:
        reply = engine_move(g)
    return state(g, reply=reply)


def finish(g, result=None, reason=None):
    b = g["board"]
    if result is None:
        oc = b.outcome(claim_draw=True)
        result = oc.result()
        reason = oc.termination.name.lower().replace("_", " ")
    g["over"] = True
    wins_for_white = {"1-0": 1.0, "0-1": 0.0}.get(result, 0.5)
    score = wins_for_white if g["me"] else 1.0 - wins_for_white
    s = load()
    before = s["elo"]
    k = 60 if s["games"] < 5 else 40 if s["games"] < 15 else 24
    ex = 1 / (1 + 10 ** ((g["opp"] - before) / 400))
    after = before + k * (score - ex)
    s["elo"], s["games"] = after, s["games"] + 1
    s["log"].append({"date": time.strftime("%Y-%m-%d"), "opp": g["opp"], "result": result,
                     "me": "white" if g["me"] else "black", "elo": round(after)})
    s["log"] = s["log"][-30:]
    save(s)
    game = chess.pgn.Game()
    coach = "Coach (%d)" % g["opp"]
    game.headers["White"], game.headers["Black"] = (ME_NAME, coach) if g["me"] else (coach, ME_NAME)
    game.headers["Date"] = time.strftime("%Y.%m.%d")
    game.headers["Result"] = result
    node = game
    for m in b.move_stack:
        node = node.add_variation(m)
    return {"result": result, "reason": reason, "score": score,
            "winner": "white" if result == "1-0" else "black" if result == "0-1" else None,
            "elo_before": round(before), "elo_after": round(after), "games": s["games"],
            "pgn": str(game)}


def move(gid, uci):
    g = GAMES.get(gid)
    if not g or g["over"]:
        return {"error": "no active game"}
    b = g["board"]
    if b.turn != g["me"]:
        return {"error": "not your move"}
    try:
        mv = chess.Move.from_uci(uci)
    except ValueError:
        return {"error": "bad move"}
    if mv not in b.legal_moves:
        return {"error": "illegal move"}
    your_san = b.san(mv)
    b.push(mv)
    after_fen = b.fen()
    if b.outcome(claim_draw=True):
        fin = finish(g)
        return state(g, your_san=your_san, after_fen=after_fen, final=fin)
    reply = engine_move(g)
    if b.outcome(claim_draw=True):
        fin = finish(g)
        return state(g, your_san=your_san, after_fen=after_fen, reply=reply, final=fin)
    return state(g, your_san=your_san, after_fen=after_fen, reply=reply)


def resign(gid):
    g = GAMES.get(gid)
    if not g or g["over"]:
        return {"error": "no active game"}
    result = "0-1" if g["me"] else "1-0"
    fin = finish(g, result, "resignation")
    return state(g, final=fin)


# ---------------- Trainer mode: the coach judges every move, undo allowed ----------------
NAMES = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
         chess.ROOK: "rook", chess.QUEEN: "queen", chess.KING: "king"}


def analyse_full(b):
    e = eng()
    if "UCI_LimitStrength" in e.options:
        e.configure({"UCI_LimitStrength": False})
    return e.analyse(b, chess.engine.Limit(depth=10, time=0.6))


def ev_of(b):
    if b.is_game_over():
        return None
    info = analyse_full(b)
    pv = info.get("pv") or []
    return {"wb": review.mover_wp(info, b), "uci": pv[0].uci() if pv else None,
            "san": b.san(pv[0]) if pv else None, "mate": info["score"].pov(b.turn).mate()}


def san_list(b):
    tmp, out = b.root(), []
    for m in b.move_stack:
        out.append(tmp.san(m))
        tmp.push(m)
    return out


def end_info(g):
    b = g["board"]
    oc = b.outcome(claim_draw=True)
    result = oc.result() if oc else "*"
    reason = oc.termination.name.lower().replace("_", " ") if oc else ""
    game = chess.pgn.Game()
    coach = "Coach (%d)" % g["opp"]
    game.headers["White"], game.headers["Black"] = (ME_NAME, coach) if g["me"] else (coach, ME_NAME)
    game.headers["Date"] = time.strftime("%Y.%m.%d")
    game.headers["Result"] = result
    game.setup(b.root())
    node = game
    for m in b.move_stack:
        node = node.add_variation(m)
    return {"result": result, "reason": reason,
            "winner": "white" if result == "1-0" else "black" if result == "0-1" else None,
            "pgn": str(game)}


def tstate(g, **extra):
    std = g["board"].root().fen().startswith("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w")
    op = openings.lookup(san_list(g["board"])) if std else {"name": None, "book": [], "in_book": False}
    out = state(g, opening=op, can_undo=bool(g["hist"]))
    ev, alert = g.get("ev"), None
    if ev and ev.get("mate") is not None and not g["over"]:
        mt = ev["mate"]
        alert = "for" if 0 < mt <= 10 else "against" if -10 <= mt < 0 else None
    out["alert"] = alert
    if g["over"]:
        out["final"] = end_info(g)
    out.update(extra)
    return out


def tnew(color, level, fen=None):
    st = stats()
    delta = {"easy": -300, "hard": 300}.get(level, 0)
    opp = clamp(st["auto"] + delta)
    me = random.choice([True, False]) if color == "random" else (color == "white")
    board = chess.Board(fen) if fen else chess.Board()
    g = {"id": uuid.uuid4().hex[:8], "board": board, "me": me, "opp": opp, "over": False,
         "trainer": True, "hist": [], "ev": None}
    GAMES[g["id"]] = g
    reply = engine_move(g) if board.turn != me and not board.is_game_over() else None
    g["ev"] = ev_of(g["board"])
    return tstate(g, reply=reply)


def tmove(gid, uci):
    g = GAMES.get(gid)
    if not g or g["over"]:
        return {"error": "no active game"}
    b = g["board"]
    if b.turn != g["me"]:
        return {"error": "not your move"}
    try:
        mv = chess.Move.from_uci(uci)
    except ValueError:
        return {"error": "bad move"}
    if mv not in b.legal_moves:
        return {"error": "illegal move"}
    ev = g["ev"] or {"wb": 50.0, "uci": None, "san": None}
    g["hist"].append({"n": len(b.move_stack), "ev": g["ev"]})
    your_san = b.san(mv)
    b.push(mv)
    after_fen = b.fen()
    if b.is_checkmate():
        wa = 100.0
    elif b.is_game_over():
        wa = 50.0
    else:
        info2 = analyse_full(b)
        wa = 100 - review.mover_wp(info2, b)
    loss = 0.0 if mv.uci() == ev["uci"] else max(0.0, ev["wb"] - wa)
    tag = review.classify(loss, False)
    if tag in ("mistake", "blunder"):
        msg = roast(review.tier(loss))
    elif tag == "best":
        msg = praise("good")
    elif tag == "inaccuracy":
        msg = "Slightly inaccurate."
    else:
        msg = "Fine move."
    key = []
    if loss >= 5 and not b.is_game_over() and not review.tactical_loss(b, info2.get("pv"), g["me"]):
        bd_before = b.copy()
        bd_before.pop()
        key = review.key_squares(bd_before, b, g["me"])
    verdict = {"key": key, "tag": tag, "loss": round(loss), "wb": round(ev["wb"]), "wa": round(wa), "msg": msg,
               "best_san": ev["san"] if tag != "best" else None}
    reply = None
    if not b.outcome(claim_draw=True):
        reply = engine_move(g)
    if b.outcome(claim_draw=True):
        g["over"], g["ev"] = True, None
    else:
        g["ev"] = ev_of(b)
    return tstate(g, your_san=your_san, after_fen=after_fen, reply=reply, verdict=verdict)


def tundo(gid):
    g = GAMES.get(gid)
    if not g or not g["hist"]:
        return {"error": "nothing to undo"}
    h = g["hist"].pop()
    b = g["board"]
    while len(b.move_stack) > h["n"]:
        b.pop()
    g["over"], g["ev"] = False, h["ev"]
    return tstate(g, undone=True)


def thint(gid, level):
    g = GAMES.get(gid)
    if not g or g["over"] or not g["ev"] or not g["ev"]["uci"]:
        return {"error": "no hint available"}
    if level == "mate":
        mt = g["ev"].get("mate")
        if mt is None:
            return {"error": "no forced mate here"}
        return {"mate": mt}
    mv = chess.Move.from_uci(g["ev"]["uci"])
    pc = g["board"].piece_at(mv.from_square)
    out = {"piece": NAMES[pc.piece_type], "from": chess.square_name(mv.from_square)}
    if int(level) >= 2:
        out.update(uci=g["ev"]["uci"], san=g["ev"]["san"])
    return out
