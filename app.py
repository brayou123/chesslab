import chess, chess.engine, json, math, os, random, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from taunts import roast, praise
import vision
import review
import coach
import repertoire

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "analysis.jsonl")
PROG = os.path.join(BASE, "data", "progress.json")
PORT = 8000
MIN_LOSS, MIN_WP, ACCEPT, DEPTH = 30, 20, 10, 10
DAY = 86400
INTERVALS = [0, DAY, 3 * DAY, 7 * DAY, 21 * DAY]
LIM = chess.engine.Limit(depth=DEPTH, time=0.6)


def wp(cp):
    return 50 + 50 * (2 / (1 + math.exp(-0.00368 * cp)) - 1)


def tier(loss):
    return "huge" if loss >= 50 else "big" if loss >= 25 else "mild"


def load_puzzles():
    out = {}
    for line in open(DATA, encoding="utf-8"):
        g = json.loads(line)
        for r in g["moves"]:
            if r["loss"] < MIN_LOSS or r["wp_best"] < MIN_WP or not r["best"]:
                continue
            key = f'{g["link"]}#{r["i"]}'
            if key not in out:
                out[key] = {**r, "key": key, "link": g["link"], "me": g["me"]}
    return out


PUZ = load_puzzles()
DONE = set()
ENG = None


def engine():
    global ENG
    if ENG is None:
        ENG = chess.engine.SimpleEngine.popen_uci("stockfish")
        ENG.configure({"Threads": 1, "Hash": 32})
    return ENG


def load_prog():
    return json.load(open(PROG)) if os.path.exists(PROG) else {}


def save_prog(prog):
    json.dump(prog, open(PROG, "w"))


def score_wp(info, me):
    return wp(info["score"].pov(me).score(mate_score=10000))


def steps(board, moves, me):
    b, out = board.copy(), []
    for i, m in enumerate(moves):
        mine = b.turn == me
        san = b.san(m)
        cap = taken = None
        taken_mine = False
        if b.is_capture(m):
            csq = m.to_square
            if b.is_en_passant(m):
                csq = chess.square(chess.square_file(m.to_square), chess.square_rank(m.from_square))
            pc = b.piece_at(csq)
            if pc:
                cap = chess.square_name(csq)
                taken = chess.piece_name(pc.piece_type)
                taken_mine = pc.color == me
        b.push(m)
        chk = chess.square_name(b.king(b.turn)) if b.is_check() else None
        out.append({"n": i + 1, "san": san, "uci": m.uci(), "fen": b.fen(), "mine": mine,
                    "cap": cap, "taken": taken, "taken_mine": taken_mine,
                    "chk": chk, "mate": b.is_checkmate()})
    return out


def best_line(board, best, me):
    after = board.copy()
    after.push(best)
    pv = [] if after.is_game_over() else engine().analyse(after, LIM).get("pv", [])[:5]
    return steps(board, [best] + pv, me)


def choose_reply(infos, me, level):
    cands = [(i["pv"][0], score_wp(i, me)) for i in infos if i.get("pv")]
    if not cands:
        return None
    tol, k = {"perfect": (0, 1), "strong": (8, 2), "human": (20, 3)}.get(level, (8, 2))
    pool = [c for c in cands[:k] if c[1] - cands[0][1] <= tol]
    return random.choices([m for m, _ in pool], weights=[0.6, 0.3, 0.1][:len(pool)])[0]


def branches(fen, uci):
    b = chess.Board(fen)
    me = b.turn
    mv = chess.Move.from_uci(uci)
    if mv not in b.legal_moves:
        return {"error": "illegal move"}
    after = b.copy()
    after.push(mv)
    if after.is_game_over():
        return {"start": after.fen(), "branches": []}
    items = []
    for inf in engine().analyse(after, LIM, multipv=4):
        if inf.get("pv"):
            items.append((inf["pv"][0], score_wp(inf, me), inf["pv"], False))
    if not items:
        return {"start": after.fen(), "branches": []}
    listed = {m for m, _, _, _ in items}
    tempt = [m for m in after.legal_moves if m not in listed and (after.is_capture(m) or after.gives_check(m))]
    tempt.sort(key=lambda m: -(after.piece_at(m.to_square).piece_type if after.piece_at(m.to_square) else 0))
    for m in tempt[:3]:
        inf = engine().analyse(after, chess.engine.Limit(depth=8, time=0.3), root_moves=[m])
        if inf.get("pv"):
            items.append((m, score_wp(inf, me), inf["pv"], True))
    items.sort(key=lambda x: x[1])
    base = items[0][1]
    out = []
    for i, (m, w, pv, tempting) in enumerate(items):
        d = w - base
        if i == 0:
            label = "Best defense"
        elif d <= 6:
            label = "Also holds"
        elif d <= 15:
            label = "Inaccuracy"
        elif d <= 30:
            label = "Mistake"
        else:
            label = "Blunder"
        out.append({"san": after.san(m), "label": label, "wp": round(w), "tempting": tempting,
                    "line": steps(after, pv[:4], me)})
    return {"start": after.fen(), "branches": out}


def pick():
    prog, now = load_prog(), time.time()
    due = [p for k, p in PUZ.items() if k in prog and prog[k]["due"] <= now and k not in DONE]
    due.sort(key=lambda p: prog[p["key"]]["due"])
    new = [p for k, p in PUZ.items() if k not in prog and k not in DONE]
    new.sort(key=lambda p: -p["loss"])
    pool = due[:10] if due else new[:10]
    stats = {"due": len(due), "new": len(new), "total": len(PUZ)}
    return (random.choice(pool) if pool else None), stats


def legal_map(b):
    legal = {}
    for m in b.legal_moves:
        f, t = chess.square_name(m.from_square), chess.square_name(m.to_square)
        legal.setdefault(f, [])
        if t not in legal[f]:
            legal[f].append(t)
    return legal


def payload(p, stats):
    b = chess.Board(p["fen"])
    best = b.parse_san(p["best"])
    return {
        "key": p["key"], "fen": p["fen"], "me": p["me"], "legal": legal_map(b),
        "mate": "#" in p["best"],
        "hint_piece": chess.piece_name(b.piece_at(best.from_square).piece_type).capitalize(),
        "hint_from": chess.square_name(best.from_square),
        "real": p["san"], "real_loss": p["loss"], "link": p["link"], "stats": stats,
    }


def record(key, ok):
    prog = load_prog()
    e = prog.get(key, {"box": 0})
    e["box"] = min(e["box"] + 1, 4) if ok else 0
    e["due"] = time.time() + INTERVALS[e["box"]]
    prog[key] = e
    save_prog(prog)
    DONE.add(key)


def answer(key, uci, level="strong", retry=False):
    p = PUZ[key]
    b = chess.Board(p["fen"])
    best = b.parse_san(p["best"])
    me = chess.WHITE if p["me"] == "white" else chess.BLACK
    try:
        mv = chess.Move.from_uci(uci)
    except ValueError:
        return {"error": "bad move"}
    if mv not in b.legal_moves:
        return {"error": "illegal move"}
    mate = "#" in p["best"]
    after = b.copy()
    after.push(mv)
    over = after.is_game_over()
    infos = None if over else engine().analyse(after, LIM, multipv=3)
    info = infos[0] if infos else None
    res = {"your_san": b.san(mv), "after_fen": after.fen(), "best_san": p["best"],
           "real": p["san"], "real_loss": p["loss"], "link": p["link"], "loss": 0, "over": over}
    if mv == best:
        res["verdict"], res["msg"] = "best", praise("great" if mate else "good")
    elif after.is_checkmate():
        res["verdict"], res["msg"] = "mate", "Also checkmate! Different road, same destination \U0001F60E"
    else:
        w = 50.0 if over else score_wp(info, me)
        pv = [] if over else info.get("pv", [])[:5]
        loss = max(0.0, p["wp_best"] - w)
        res["loss"] = round(loss)
        if loss < ACCEPT:
            res["verdict"], res["msg"] = "also", "Different move, but also strong \U0001F44C"
        else:
            res["verdict"], res["msg"] = "wrong", roast(tier(loss))
            res["punish"] = steps(after, pv, me) if pv else []
    res["best_line"] = best_line(b, best, me)
    ok = res["verdict"] != "wrong"
    if not retry:
        record(key, ok)
    reply = choose_reply(infos, me, level) if ok and infos and not retry else None
    if reply:
        rb = after.copy()
        rb.push(reply)
        if not rb.is_game_over():
            res["cont"] = True
            res["reply"] = {"san": after.san(reply), "uci": reply.uci()}
            res["fen"] = rb.fen()
            res["legal"] = legal_map(rb)
    return res


def reveal(key):
    p = PUZ[key]
    b = chess.Board(p["fen"])
    best = b.parse_san(p["best"])
    me = chess.WHITE if p["me"] == "white" else chess.BLACK
    record(key, False)
    return {"verdict": "skip", "msg": "Skipped. Here is what you missed \U0001FAE1",
            "best_san": p["best"], "real": p["san"], "real_loss": p["loss"],
            "link": p["link"], "best_line": best_line(b, best, me), "after_fen": p["fen"],
            "your_san": "", "loss": 0}


def play(fen, uci, level="strong"):
    """One move of the play-it-out phase: check it, then let the engine answer."""
    b = chess.Board(fen)
    me = b.turn
    try:
        mv = chess.Move.from_uci(uci)
    except ValueError:
        return {"error": "bad move"}
    if mv not in b.legal_moves:
        return {"error": "illegal move"}
    before = engine().analyse(b, LIM)
    bpv = before.get("pv", [])
    best = bpv[0] if bpv else mv
    wb = score_wp(before, me)
    after = b.copy()
    after.push(mv)
    res = {"your_san": b.san(mv), "after_fen": after.fen(), "best_san": b.san(best), "loss": 0}
    if after.is_checkmate():
        res.update(verdict="mate", msg="CHECKMATE! You finished it \U0001F451\U0001F525", over=True)
        return res
    if after.is_game_over():
        res.update(verdict="draw", msg="The game ended in a draw. Not what we wanted \U0001FAE0", over=True)
        return res
    infos = engine().analyse(after, LIM, multipv=3)
    info = infos[0]
    loss = 0.0 if mv == best else max(0.0, wb - score_wp(info, me))
    if loss >= ACCEPT:
        res.update(verdict="wrong", msg=roast(tier(loss)), loss=round(loss), over=True,
                   punish=steps(after, info.get("pv", [])[:5], me),
                   best_line=steps(b, bpv[:6], me), best_start=fen)
        return res
    reply = choose_reply(infos, me, level) or info["pv"][0]
    rb = after.copy()
    rb.push(reply)
    res.update(verdict="ok", msg="Good move", reply={"san": after.san(reply), "uci": reply.uci()},
               fen=rb.fen(), legal=legal_map(rb), over=rb.is_game_over())
    return res


def best_from(fen):
    b = chess.Board(fen)
    pv = engine().analyse(b, LIM).get("pv", [])[:6]
    return {"best_line": steps(b, pv, b.turn), "best_start": fen}


review.init(steps, engine, legal_map)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, body, ctype="application/json"):
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.startswith("/api/next"):
            p, stats = pick()
            self.reply(json.dumps({"none": True, "stats": stats} if p is None else payload(p, stats)))
        elif self.path.startswith("/coach.js"):
            self.reply(open(os.path.join(BASE, "coach.js"), encoding="utf-8").read(), "application/javascript")
        elif self.path.startswith("/hard.js"):
            self.reply(open(os.path.join(BASE, "hard.js"), encoding="utf-8").read(), "application/javascript")
        elif self.path.startswith("/rep.js"):
            self.reply(open(os.path.join(BASE, "rep.js"), encoding="utf-8").read(), "application/javascript")
        elif self.path.startswith("/review.js"):
            self.reply(open(os.path.join(BASE, "review.js"), encoding="utf-8").read(), "application/javascript")
        elif self.path.startswith("/vision.js"):
            self.reply(open(os.path.join(BASE, "vision.js"), encoding="utf-8").read(), "application/javascript")
        else:
            self.reply(PAGE, "text/html")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/api/answer":
                out = answer(data["key"], data["uci"], data.get("level", "strong"), data.get("retry", False))
            elif self.path == "/api/play":
                out = play(data["fen"], data["uci"], data.get("level", "strong"))
            elif self.path == "/api/branches":
                out = branches(data["fen"], data["uci"])
            elif self.path == "/api/best":
                out = best_from(data["fen"])
            elif self.path == "/api/review/start":
                out = review.start(data["text"], bool(data.get("deep")))
            elif self.path == "/api/review/status":
                out = review.status(data["id"])
            elif self.path == "/api/review/game":
                out = review.game(data["id"])
            elif self.path == "/api/coach/stats":
                out = coach.stats()
            elif self.path == "/api/coach/seed":
                out = coach.seed(data["elo"])
            elif self.path == "/api/coach/new":
                out = coach.new(data.get("color", "random"), data.get("delta", 0))
            elif self.path == "/api/coach/move":
                out = coach.move(data["id"], data["uci"])
            elif self.path == "/api/coach/resign":
                out = coach.resign(data["id"])
            elif self.path == "/api/coach/tnew":
                out = coach.tnew(data.get("color", "random"), data.get("level", "normal"), data.get("fen"))
            elif self.path == "/api/coach/tmove":
                out = coach.tmove(data["id"], data["uci"])
            elif self.path == "/api/coach/tundo":
                out = coach.tundo(data["id"])
            elif self.path == "/api/coach/thint":
                out = coach.thint(data["id"], data.get("level", 1))
            elif self.path == "/api/rep/list":
                out = repertoire.list_openings()
            elif self.path == "/api/rep/open":
                out = repertoire.open_opening(data["id"])
            elif self.path == "/api/rep/record":
                out = repertoire.record(data["op"], data.get("line", ""), data.get("errs", []), data.get("oks", []), data.get("mode", "practice"), bool(data.get("full")))
            elif self.path == "/api/review/legal":
                out = review.legal(data["fen"])
            elif self.path == "/api/review/check":
                out = review.check_move(data["fen"], data["uci"], data["wb"])
            elif self.path == "/api/review/user":
                out = review.user_games(data["user"])
            elif self.path == "/api/review/favs":
                out = review.favs()
            elif self.path == "/api/review/favadd":
                out = review.fav_add(data["pgn"], data["label"])
            elif self.path == "/api/review/favdel":
                out = review.fav_del(int(data["idx"]))
            elif self.path == "/api/prise":
                out = vision.prise(DATA)
            elif self.path == "/api/reveal":
                out = reveal(data["key"])
            else:
                out = {"error": "unknown request"}
        except Exception as e:
            out = {"error": str(e)}
        self.reply(json.dumps(out))


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<meta name="theme-color" content="#14161a">
<title>ChessLab</title>
<style>
:root{--bg:#14161a;--card:#1e2128;--tx:#e8e9ec;--mut:#8d93a1;--ok:#3fb27f;--bad:#e5534b;--acc:#6aa8ff;--light:#ecd9b8;--dark:#a67c52}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:var(--bg);color:var(--tx);font-family:system-ui,sans-serif;touch-action:manipulation}
.wrap{max-width:520px;margin:0 auto;padding:10px}
.top{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:var(--mut);margin-bottom:8px}
.top b{color:var(--tx)}
#status{font-size:15px;margin:6px 2px 8px;min-height:22px}
#bw{position:relative}
#board{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));width:100%;border-radius:6px;overflow:hidden;user-select:none}
#arrows{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none}
.sq{position:relative;display:flex;align-items:center;justify-content:center;aspect-ratio:1/1;min-width:0;overflow:hidden}
.sq.light{background:var(--light)}.sq.dark{background:var(--dark)}
.pc{font-size:min(10.5vw,52px);line-height:1;font-family:"Segoe UI Symbol","Noto Sans Symbols 2","DejaVu Sans",sans-serif;pointer-events:none}
.pc.w{color:#fff;text-shadow:0 0 2px #000,0 0 2px #000,0 0 1px #000}
.pc.b{color:#16161a;text-shadow:0 0 1px #fff}
.sq.sel{box-shadow:inset 0 0 0 100px rgba(255,235,59,.55)}
.sq.last{box-shadow:inset 0 0 0 100px rgba(106,168,255,.35)}
.sq.hint{box-shadow:inset 0 0 0 100px rgba(106,168,255,.7)}
.sq.danger{outline:4px solid #e5534b;outline-offset:-4px;background-image:linear-gradient(rgba(229,83,75,.35),rgba(229,83,75,.35))}
.sq.tgt::after{content:"";width:28%;height:28%;border-radius:50%;background:rgba(20,20,20,.35);position:absolute}
.sq.cap{box-shadow:inset 0 0 0 4px rgba(229,83,75,.8)}
.lbl{position:absolute;font-size:9px;font-weight:700;opacity:.6;color:#222;pointer-events:none}
.lbl.r{top:2px;left:3px}.lbl.f{bottom:1px;right:3px}
.badge{position:absolute;top:2px;right:2px;min-width:18px;height:18px;border-radius:9px;background:var(--acc);color:#000;font-size:12px;font-weight:800;display:flex;align-items:center;justify-content:center;pointer-events:none}
.row{display:flex;gap:8px;margin-top:10px}
button{flex:1;padding:13px 8px;border:0;border-radius:10px;background:var(--card);color:var(--tx);font-size:15px;font-weight:600}
button:active{filter:brightness(1.3)}
button.pri{background:var(--acc);color:#001}
button:disabled{opacity:.4}
.card{background:var(--card);border-radius:12px;padding:12px 14px;margin-top:10px;line-height:1.45}
.card.ok{border-left:4px solid var(--ok)}.card.bad{border-left:4px solid var(--bad)}.card.info{border-left:4px solid var(--acc)}
.msg{font-size:17px;font-weight:700;margin-bottom:4px}
.small{font-size:13px;color:var(--mut)}
.small a{color:var(--acc)}
#cap{font-size:15px;margin-top:6px;word-spacing:4px}
#cap b{color:var(--acc)}
#note{font-size:15px;font-weight:600;min-height:40px;margin-top:8px;padding-top:8px;border-top:1px solid #2c303a}
.opt{display:flex;justify-content:space-between;text-align:left;margin-top:6px;background:#262a33;font-size:14px}
.opt.g{border-left:4px solid var(--ok)}.opt.r{border-left:4px solid var(--bad)}
.lv{cursor:pointer;text-decoration:underline dotted}
.hidden{display:none}
.sq.pick{box-shadow:inset 0 0 0 100px rgba(255,235,59,.6)}
.sq.goodsq{box-shadow:inset 0 0 0 100px rgba(63,178,127,.65)}
.sq.wrongsq{box-shadow:inset 0 0 0 100px rgba(229,83,75,.7)}
.sq.misssq{outline:4px solid #ffb020;outline-offset:-4px}
.mbtn{display:block;width:100%;text-align:left;margin-top:10px;padding:16px 14px;font-size:17px}
.mbtn.dim{opacity:.45}
.mbtn small{display:block;font-weight:400;color:var(--mut);font-size:13px;margin-top:3px}
.soon{color:var(--mut);font-size:14px;margin:14px 4px;line-height:1.7}
button.sm{flex:0 0 auto;padding:8px 14px;font-size:14px}
#vq{font-size:15px;margin-top:8px;color:var(--mut)}
@keyframes drawl{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes fadein{from{opacity:0}to{opacity:1}}
.an line{stroke-dasharray:1;stroke-dashoffset:1;animation:drawl .45s ease-out forwards}
.sq.mate{background-image:linear-gradient(rgba(220,0,0,.8),rgba(220,0,0,.8))!important;outline:4px solid #ff2a2a;outline-offset:-4px}
.an polygon,.an circle,.an text{opacity:0;animation:fadein .25s ease-out .35s forwards}
textarea,input{width:100%;margin-top:8px;padding:10px;border:0;border-radius:8px;background:#262a33;color:var(--tx);font-size:15px}
textarea{height:90px;resize:vertical}
#rvBar{height:12px;background:#222;border-radius:6px;overflow:hidden;margin-bottom:8px;border:1px solid #444}
#rvBarIn{height:100%;background:#f2f2f2;width:50%;transition:width .3s}
#rvMoves{line-height:2;word-spacing:2px}
.mv{cursor:pointer;padding:2px 3px;border-radius:4px}
.mv.cur{background:var(--acc);color:#001}
.tg-great{color:#5aa0ff;font-weight:700}
.tg{display:inline-block;font-size:11px;padding:2px 7px;border-radius:9px;background:#2c3a55;margin:0 4px 3px 0}
.tg.k-main{background:#2f6f4f}.tg.k-trap{background:#8a3a34}.tg.k-side{background:#3a4f7a}.tg.k-deviation{background:#6a5a2a}.tg.k-transposition{background:#4a3a6a}
.tg.s-due{background:#b8741a}.tg.s-ok{background:#2f6f4f}.tg.s-lrn{background:#3a4f7a}.tg.s-new{background:#444}
table.cmp{border-collapse:collapse;font-size:13px;min-width:100%}table.cmp td,table.cmp th{border-bottom:1px solid #333;padding:6px;vertical-align:top;text-align:left}
details summary{cursor:pointer}
button.flash{outline:3px solid #fff;filter:brightness(1.5)}
button.sel{outline:3px solid var(--acc);background:#2c3a55}
button.pri.sel{background:var(--acc)}
.bigres{font-size:44px;font-weight:800;text-align:center;margin:4px 0}
.tg-brilliant{color:#26c9c3;font-weight:700}.tg-blunder{color:#e5534b;font-weight:700}.tg-mistake{color:#ef8b3a}.tg-inaccuracy{color:#e3c34a}
</style></head><body>
<div class="wrap">
  <div id="hdr" class="top hidden"><button id="bHome" class="sm">&#9664; Menu</button><span id="st"></span></div>
  <div id="home">
    <div class="msg" style="font-size:22px;margin:14px 4px 4px">ChessLab</div>
    <div class="small" style="margin:0 4px">Pick a training mode</div>
    <button class="mbtn" id="mRescue">&#9876; Blunder Rescue<small>Your own mistakes, spaced repetition</small></button>
    <button class="mbtn" id="mPrise">&#128065; Vision: En prise<small>Spot every hanging piece on your own game positions</small></button>
    <button class="mbtn" id="mCoords">&#9638; Vision: Squares<small>30 seconds, find the named square fast</small></button>
    <button class="mbtn" id="mReview">&#128196; Game Review<small>Paste a PGN/FEN, or load any chess.com player's games</small></button>
    <button class="mbtn" id="mStudy">&#127891; Study<small>Train with the coach, play the coach, and more</small></button>
    <div class="small" style="margin:18px 4px 0">Coming soon</div>
    <button class="mbtn dim" disabled>&#128202; My Profile<small>Your stats and charts</small></button>
    <button class="mbtn dim" disabled>&#128266; Sounds &amp; board themes<small>Move sounds, colors, piece sets</small></button>
  </div>
  <div id="studyHome" class="hidden">
    <div class="msg" style="font-size:22px;margin:14px 4px 4px">Study</div>
    <div class="small" style="margin:0 4px">Learn with the coach</div>
    <button class="mbtn" id="sTrain">&#127891; Train with the Coach<small>You play, the coach judges every move, names the opening, lets you undo</small></button>
    <button class="mbtn" id="sPlay">&#9823; Play the Coach<small>A real game against an adaptive opponent, estimates your level</small></button>
    <button class="mbtn" id="sHard">&#9201; Hard Training<small>Timed games: Rapid 10, Blitz 3, Bullet 1. Play or learn speed with your opening book</small></button>
    <div class="small" style="margin:18px 4px 0">Coming soon</div>
    <button class="mbtn dim" disabled>&#128273; Key squares<small>Spot positional mistakes: giving up an important square</small></button>
    <button class="mbtn dim" disabled>&#9889; Mates &amp; Tactics<small>Puzzles by theme</small></button>
    <button class="mbtn" id="sOpen">&#128214; Openings<small>Learn, practise and memorise your repertoire with spaced repetition</small></button>
    <button class="mbtn dim" disabled>&#128260; Convert-the-Win &amp; Woodpecker sets<small>Repeated training sets</small></button>
  </div>
  <div id="stage" class="hidden">
    <div id="ptop"><div class="top"><span>Session <b id="sc">0/0</b> &middot; Converted <b id="cv">0</b></span></div>
    <div class="top"><span>Opponent (tap to change): <b id="lv" class="lv">Strong</b></span></div></div>
    <div id="status">Loading...</div>
    <div id="bw"><div id="board"></div><svg id="arrows" viewBox="0 0 8 8" preserveAspectRatio="none"></svg></div>
    <div id="train">
      <div id="ctl" class="row"><button id="bHint">Hint</button><button id="bSkip">Skip</button></div>
      <div id="ctl2" class="row hidden"><button id="bShow">Show best move</button><button id="bStop">Stop here</button></div>
      <div id="result" class="card hidden"></div>
      <div id="rev" class="hidden">
        <div class="card info"><div id="cap"></div><div id="note"></div></div>
        <div class="row"><button id="rPrev">&#9664;</button><button id="rPlay" class="pri">&#9654; Play</button><button id="rNext">&#9654;&#9654;</button><button id="rSpeed">Normal</button></div>
      </div>
      <div id="opts" class="hidden"></div>
      <div id="after" class="hidden">
        <div class="row"><button id="bRetry" class="pri">&#8635; Try again</button></div>
        <div class="row"><button id="bBest">Best line</button><button id="bOpt">Options</button><button id="bPun">Punishment</button></div>
        <div class="row"><button id="bNext">Next &#10140;</button></div>
      </div>
    </div>
    <div id="rvw" class="hidden">
      <div id="rvIn">
        <div class="card info"><div class="msg">Game Review</div>
          <textarea id="rvText" placeholder="Paste a PGN or a FEN here"></textarea>
          <div class="row"><button id="rvGo" class="pri">Analyze</button><button id="rvDeep">Deep (slower)</button></div></div>
        <div class="card info"><div class="msg">Player games</div>
          <input id="rvUser" placeholder="chess.com username" autocapitalize="off" autocomplete="off">
          <div class="row"><button id="rvFetch">Fetch games</button><button id="rvFavs">&#9733; Favorites</button></div></div>
        <div id="rvMsg" class="small" style="margin:10px 4px"></div>
        <div id="rvList"></div>
      </div>
      <div id="gmBox" class="hidden">
        <div id="gmCard" class="card info"></div>
        <div class="row"><button id="gmSkip">Skip</button><button id="gmNext" class="pri hidden">Next &#10140;</button><button id="gmQuit">Back to review</button></div>
        <div id="gmRow2" class="row hidden"><button id="gmIdea">See the idea</button><button id="gmPlay">Play on vs coach</button></div>
      </div>
      <div id="rvMain" class="hidden">
        <div id="rvBar"><div id="rvBarIn"></div></div>
        <div id="rvCard" class="card info"></div>
        <div class="row"><button id="rvF">&#9198;</button><button id="rvP">&#9664;</button><button id="rvN">&#9654;</button><button id="rvL">&#9197;</button></div>
        <div class="row"><button id="rvBest">Best</button><button id="rvPun">Why it hurts</button><button id="rvFlip">Flip</button></div>
        <div class="row"><button id="rvGuess">&#127919; Guess the move</button></div>
        <div class="row"><button id="rvSave">&#9733; Save</button><button id="rvShare">Share &#10024;</button><button id="rvNew">New</button></div>
        <div id="rvSum" class="card"></div>
        <div id="rvMoves" class="card"></div>
      </div>
    </div>
    <div id="trw" class="hidden">
      <div id="trSetup">
        <div class="card info"><div class="msg">Train with the Coach</div>
          <div class="small" style="line-height:1.6;margin-top:6px">You play and the coach judges every move right away. It names the opening and shows the book moves. Any move can be taken back with Undo.</div>
          <div class="small" style="margin-top:10px">Opponent strength</div>
          <div class="row"><button id="trL1">Easy</button><button id="trL2" class="sel">Normal</button><button id="trL3">Hard</button></div>
        </div>
        <div class="row"><button id="trW" class="pri">White</button><button id="trB" class="pri">Black</button><button id="trR">Random</button></div>
      </div>
      <div id="trPlay" class="hidden">
        <div id="trOpen" class="card hidden"></div>
        <div id="trAlert" class="card bad hidden"></div>
        <div id="trVerdict" class="card info"></div>
        <div class="row"><button id="trUndo">&#8617; Undo</button><button id="trHint">Hint</button><button id="trBest">Show best</button></div>
        <div class="row"><button id="trMate" class="hidden">Mate hint (move count)</button></div>
        <div class="row"><button id="trReview" class="hidden">Review game</button><button id="trQuit">Quit</button></div>
      </div>
    </div>
    <div id="opw" class="hidden"><div id="opBody"></div></div>
    <div id="hdw" class="hidden"><div id="hdBody"></div></div>
    <div id="coachw" class="hidden">
      <div id="cpSetup">
        <div class="card info"><div class="msg">Play the Coach</div>
          <div id="cpInfo" class="small" style="margin-top:6px;line-height:1.6"></div>
          <div class="row"><button id="cpMinus">- 100</button><button id="cpElo" disabled>Coach</button><button id="cpPlus">+ 100</button></div>
          <div id="cpSeeds" class="hidden"><div class="small" style="margin-top:10px">First time? Pick a starting guess for your level:</div>
            <div class="row"><button id="cpS1">800</button><button id="cpS2">1200</button><button id="cpS3">1600</button><button id="cpS4">2000</button></div></div>
        </div>
        <div class="row"><button id="cpW" class="pri">White</button><button id="cpB" class="pri">Black</button><button id="cpR">Random</button></div>
      </div>
      <div id="cpPlay" class="hidden"><div class="row"><button id="cpResign">Resign</button><button id="cpQuit">Quit</button></div></div>
      <div id="cpEnd" class="hidden">
        <div id="cpResult" class="card info"></div>
        <div id="cpCounts"></div>
        <div class="row"><button id="cpOpenRv" disabled>Open review</button><button id="cpAgain" class="pri">Play again</button></div>
      </div>
    </div>
    <div id="viz" class="hidden">
      <div class="card info"><div class="msg" id="vhead"></div><div id="vq"></div></div>
      <div class="row"><button id="bV1">Done</button><button id="bV2">Skip</button></div>
      <div id="vres" class="card hidden"></div>
    </div>
  </div>
</div>
<script>
// ---pure---
const GLYPH={k:"♚",q:"♛",r:"♜",b:"♝",n:"♞",p:"♟"};
function parseFEN(fen){const sq={};const rows=fen.split(" ")[0].split("/");for(let r=0;r<8;r++){let f=0;for(const ch of rows[r]){if(/\d/.test(ch)){f+=+ch;}else{sq["abcdefgh"[f]+(8-r)]=ch;f++;}}}return sq;}
function order(me){const files=me==="white"?[0,1,2,3,4,5,6,7]:[7,6,5,4,3,2,1,0];const ranks=me==="white"?[8,7,6,5,4,3,2,1]:[1,2,3,4,5,6,7,8];const out=[];for(const r of ranks)for(const f of files)out.push("abcdefgh"[f]+r);return out;}
function isMine(me,p){return !!p&&((me==="white")===(p===p.toUpperCase()));}
function center(me,name){const i=order(me).indexOf(name);return[(i%8)+0.5,Math.floor(i/8)+0.5];}
function arrowSvg(me,a,op,anim){
  const p1=center(me,a.from),p2=center(me,a.to);
  const x1=p1[0],y1=p1[1],x2=p2[0],y2=p2[1];
  const dx=x2-x1,dy=y2-y1,len=Math.hypot(dx,dy)||1,ux=dx/len,uy=dy/len,px=-uy,py=ux;
  const sx=x1+ux*0.28,sy=y1+uy*0.28,bx=x2-ux*0.36,by=y2-uy*0.36,tx=x2-ux*0.06,ty=y2-uy*0.06;
  const col=a.mine?"#3fb27f":"#e5534b";
  const mx=x1+dx*0.45,my=y1+dy*0.45;
  return '<g class="'+(anim?"an":"")+'" opacity="'+op+'"><line pathLength="1" x1="'+sx+'" y1="'+sy+'" x2="'+bx+'" y2="'+by+'" stroke="'+col+'" stroke-width="0.13" stroke-linecap="round"/>'
   +'<polygon points="'+tx+','+ty+' '+(bx+px*0.2)+','+(by+py*0.2)+' '+(bx-px*0.2)+','+(by-py*0.2)+'" fill="'+col+'"/>'
   +'<circle cx="'+mx+'" cy="'+my+'" r="0.19" fill="#14161a" stroke="'+col+'" stroke-width="0.04"/>'
   +'<text x="'+mx+'" y="'+(my+0.07)+'" font-size="0.22" text-anchor="middle" fill="#fff" font-weight="700">'+a.n+'</text></g>';
}
// ---end pure---

const $=id=>document.getElementById(id);
const CONT_MAX=12;
const SPEEDS=[[3500,"Slow"],[2600,"Normal"],[1500,"Fast"]];let spd=1;
const LEVELS=["perfect","strong","human"],LV_NAMES=["Perfect","Strong","Human"];let lv=1;
let S={puz:null,fen:"",me:"white",legal:{},sel:null,targets:[],last:null,badge:null,hintSq:null,hintLvl:0,danger:[],arrows:[],mode:"idle",res:null,rev:null,timer:null,auto:null,delay:2600,ok:0,tot:0,conv:0,contN:0,rtimer:null,retry:false,streak:0,picked:[],good:[],miss:[],wrongSq:[],hideLbl:false};

async function api(path,body){
  const opt=body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{};
  const r=await fetch(path,opt);return r.json();
}
function setStatus(t){$("status").textContent=t;}
function show(id,on){$(id).classList.toggle("hidden",!on);}

function render(){
  const sq=parseFEN(S.fen),el=$("board");el.innerHTML="";
  order(S.me).forEach((name,i)=>{
    const d=document.createElement("div"),f="abcdefgh".indexOf(name[0]),r=+name[1];
    d.className="sq "+(((f+r)%2===1)?"dark":"light");
    const p=sq[name];
    if(p){const s=document.createElement("span");s.className="pc "+(p===p.toUpperCase()?"w":"b");s.textContent=GLYPH[p.toLowerCase()]+"︎";d.appendChild(s);}
    if(!S.hideLbl&&i%8===0){const l=document.createElement("span");l.className="lbl r";l.textContent=r;d.appendChild(l);}
    if(!S.hideLbl&&i>=56){const l=document.createElement("span");l.className="lbl f";l.textContent=name[0];d.appendChild(l);}
    if(S.sel===name)d.classList.add("sel");
    if(S.targets.includes(name))d.classList.add(p?"cap":"tgt");
    if(S.last&&(S.last[0]===name||S.last[1]===name))d.classList.add("last");
    if(S.hintSq===name)d.classList.add("hint");
    if(S.danger.includes(name))d.classList.add("danger");
    if((S.mateSq||[]).includes(name))d.classList.add("mate");
    if(S.picked.includes(name))d.classList.add("pick");
    if(S.good.includes(name))d.classList.add("goodsq");
    if(S.wrongSq.includes(name))d.classList.add("wrongsq");
    if(S.miss.includes(name))d.classList.add("misssq");
    if(S.badge&&S.badge.sq===name){const b=document.createElement("span");b.className="badge";b.textContent=S.badge.n;d.appendChild(b);}
    d.onclick=()=>tap(name);
    el.appendChild(d);
  });
  $("arrows").innerHTML=S.arrows.map(x=>arrowSvg(S.me,x.a,x.op)).join("");
}

function tap(name){
  if(S.mode==="rep")return rpTap(name);
  if(S.mode==="hard")return hdTap(name);
  if(S.mode==="trainer")return trTap(name);
  if(S.mode==="coach")return cpTap(name);
  if(S.mode==="gmg")return gmTap(name);
  if(S.mode==="prise")return priseTap(name);
  if(S.mode==="coords")return coordTap(name);
  if(S.mode!=="solve"&&S.mode!=="cont")return;
  const sq=parseFEN(S.fen);
  if(S.sel&&S.legal[S.sel]&&S.legal[S.sel].includes(name)){move(S.sel,name);return;}
  if(isMine(S.me,sq[name])){S.sel=name;S.targets=S.legal[name]||[];}else{S.sel=null;S.targets=[];}
  render();
}

async function move(from,to){
  const piece=parseFEN(S.fen)[from];
  let uci=from+to;
  if(piece&&piece.toLowerCase()==="p"&&(to[1]==="8"||to[1]==="1"))uci+="q";
  const cont=S.mode==="cont",before=S.fen;
  S.mode="busy";S.sel=null;S.targets=[];S.hintSq=null;setStatus("Checking with the engine...");
  let res;
  try{res=cont?await api("/api/play",{fen:before,uci:uci,level:LEVELS[lv]}):await api("/api/answer",{key:S.puz.key,uci:uci,level:LEVELS[lv],retry:S.retry});}catch(e){res={error:String(e)};}
  if(res.error){setStatus("Error: "+res.error);S.mode=cont?"cont":"solve";render();return;}
  S.fen=res.after_fen;S.last=[from,to];
  if(cont)contResult(res);else firstResult(res);
}

function setCard(cls,msg,html){
  const card=$("result");card.className="card "+cls;
  card.innerHTML='<div class="msg"></div>'+(html||"");
  card.querySelector(".msg").textContent=msg;show("result",true);
}

function showCard(res,cls){
  let h="";
  if(res.your_san)h+='<div>You played <b>'+res.your_san+'</b>'+(res.verdict==="wrong"?' and lose '+res.loss+'% win chance':'')+'. Best: <b>'+res.best_san+'</b></div>';
  else h+='<div>Best: <b>'+res.best_san+'</b></div>';
  if(res.real!==undefined)h+='<div class="small">In the real game you played '+res.real+' (-'+Math.round(res.real_loss)+'%) &middot; <a href="'+res.link+'" target="_blank">game</a></div>';
  setCard(cls,res.msg,h);
}

function endPuzzle(wrongPun){
  S.mode="done";show("ctl",false);show("ctl2",false);show("after",true);
  $("opts").classList.add("hidden");
  const r=S.res||{};
  $("bRetry").style.display=S.puz?"":"none";
  $("bPun").style.display=(r.punish&&r.punish.length)?"":"none";
  $("bBest").style.display=(r.best_line&&r.best_line.length)?"":"none";
  $("bOpt").style.display=(r.best_line&&r.best_line.length)?"":"none";
  render();
  if(wrongPun&&r.punish&&r.punish.length)startReview("pun",true);
}

function firstResult(res){
  S.res=res;
  const good=res.verdict!=="wrong";
  if(S.retry){
    S.streak=good?S.streak+1:0;
    showCard(res,good?"ok":"bad");
    if(good){
      setCard("ok",S.streak>=2?"Locked in: "+S.streak+" in a row \u{1F512}\u{1F525}":"Correct. Do it once more to make sure it sticks.",'<div>Best: <b>'+res.best_san+'</b></div>');
      setStatus("Retry streak: "+S.streak);endPuzzle(false);return;
    }
    setStatus("Wrong again. Watch how it hurts:");endPuzzle(true);return;
  }
  S.tot++;
  if(good)S.ok++;
  $("sc").textContent=S.ok+"/"+S.tot;
  showCard(res,good?"ok":"bad");
  if(!good){setStatus("Watch how it hurts:");endPuzzle(true);return;}
  if(res.cont){startCont(res);return;}
  setStatus("Nice.");endPuzzle(false);
}

function startCont(res){
  S.mode="busy";S.contN=0;show("ctl",false);show("ctl2",true);
  setStatus("Good. Now play it out against the engine...");
  render();
  setTimeout(()=>applyReply(res),800);
}

function applyReply(res){
  const u=res.reply.uci;
  S.fen=res.fen;S.last=[u.slice(0,2),u.slice(2,4)];S.legal=res.legal||{};S.mode="cont";
  setStatus("Opponent played "+res.reply.san+". Your move"+(S.contN?" (move "+(S.contN+1)+")":"")+".");
  render();
}

function finishCont(msg,good){
  S.mode="done";
  if(good){S.conv++;$("cv").textContent=S.conv;}
  setCard(good?"ok":"info",msg,'<div class="small">Moves played after the puzzle: '+S.contN+'</div>');
  S.res={};endPuzzle(false);setStatus(good?"Converted.":"Stopped.");
}

function contResult(res){
  if(res.verdict==="wrong"){
    S.res=res;showCard(res,"bad");setStatus("Watch how it hurts:");endPuzzle(true);return;
  }
  if(res.verdict==="mate"){S.contN++;finishCont(res.msg,true);return;}
  if(res.verdict==="draw"){S.contN++;finishCont(res.msg,false);return;}
  S.contN++;
  if(res.over){finishCont("The game ended here.",false);return;}
  if(S.contN>=CONT_MAX){finishCont("Enough! You found "+S.contN+" best moves in a row. That is how you convert a win 🔥",true);return;}
  S.mode="busy";render();setTimeout(()=>applyReply(res),600);
}

async function stopCont(){
  if(S.mode!=="cont")return;
  finishCont("Stopped. "+S.contN+" good moves played after the puzzle.",false);
}

async function showBest(){
  if(S.mode!=="cont")return;
  S.mode="busy";setStatus("Asking the engine...");
  let res;
  try{res=await api("/api/best",{fen:S.fen});}catch(e){res={error:String(e)};}
  if(res.error){setStatus("Error: "+res.error);S.mode="cont";return;}
  S.res=res;setCard("info","Here is the best continuation",'<div class="small">Study it, then go to the next puzzle.</div>');
  endPuzzle(false);startReview("best",true);
}

async function skip(){
  if(S.mode!=="solve")return;
  S.mode="busy";setStatus("Loading the solution...");
  let res;
  try{res=await api("/api/reveal",{key:S.puz.key});}catch(e){res={error:String(e)};}
  if(res.error){setStatus("Error: "+res.error);S.mode="solve";return;}
  S.res=res;S.tot++;$("sc").textContent=S.ok+"/"+S.tot;
  showCard(res,"info");setStatus("Study it, then move on.");endPuzzle(false);startReview("best",true);
}

function retry(){
  if(!S.puz)return;
  stopPlay();S.rev=null;S.res=null;S.retry=true;
  S.fen=S.puz.fen;S.me=S.puz.me;S.legal=S.puz.legal;
  S.sel=null;S.targets=[];S.last=null;S.badge=null;S.hintSq=null;S.hintLvl=0;S.danger=[];S.arrows=[];S.contN=0;
  show("result",false);show("rev",false);show("after",false);show("ctl2",false);show("ctl",true);
  $("opts").classList.add("hidden");$("opts").innerHTML="";
  S.mode="solve";setStatus("Again, from scratch. Find it."+(S.streak?" Streak: "+S.streak:""));render();
}

function noteFor(st){
  let t=st.n+". "+st.san+" — "+(st.mine?"you":"opponent");
  if(st.cap){t+=st.taken_mine?" takes YOUR "+st.taken+"!":" — you win their "+st.taken;}
  if(st.mate)t+=" — MATE!";else if(st.chk)t+=" — CHECK!";
  return t;
}

function revealArrows(list,done){
  let k=0;
  const tick=()=>{
    S.rtimer=null;
    if(!S.rev||S.rev.i!==0)return;
    if(k>=list.length){S.rtimer=setTimeout(done,1300);return;}
    const st=list[k++];
    const x={a:{from:st.uci.slice(0,2),to:st.uci.slice(2,4),mine:st.mine,n:st.n},op:0.9};
    S.arrows.push(x);
    $("arrows").insertAdjacentHTML("beforeend",arrowSvg(S.me,x.a,x.op,true));
    $("note").textContent=noteFor(st);
    S.rtimer=setTimeout(tick,900);
  };
  S.rtimer=setTimeout(tick,500);
}

function openReview(start,list,title,auto,msg,wait){
  stopPlay();
  S.rev={start,list,i:0,title};show("rev",true);goStep(0,auto);
  if(auto){
    setStatus(msg);
    revealArrows(list,()=>{S.rtimer=null;if(S.rev&&S.rev.i===0)togglePlay();});
  }
}

function startReview(kind,auto){
  const res=S.res;
  const start=kind==="best"?(res.best_start||(S.puz&&S.puz.fen)):res.after_fen;
  const list=kind==="best"?res.best_line:res.punish;
  if(!list||!list.length||!start)return;
  openReview(start,list,kind==="best"?"Best line: ":"Punishment: ",auto,
    kind==="pun"?"First, the whole punishment as arrows. Memorize it. Then watch it unfold.":"First, the whole line as arrows. Then watch it unfold.",3500);
}

async function showOptions(){
  const r=S.res||{},list=r.best_line;
  if(!list||!list.length)return;
  const box=$("opts");box.classList.remove("hidden");box.innerHTML="";
  const wait=document.createElement("div");wait.className="card info";wait.textContent="Thinking about every reply...";box.appendChild(wait);
  let res;
  try{res=await api("/api/branches",{fen:r.best_start||S.puz.fen,uci:list[0].uci});}catch(e){res={error:String(e)};}
  box.innerHTML="";
  if(res.error||!res.branches||!res.branches.length){wait.textContent=res.error?"Error: "+res.error:"No replies: the game is over after this move.";box.appendChild(wait);return;}
  const head=document.createElement("div");head.className="small";head.style.margin="10px 2px 0";
  head.textContent="After "+list[0].san+", the opponent can play (tap one to see it):";box.appendChild(head);
  res.branches.forEach(b=>{
    const btn=document.createElement("button");
    btn.className="opt "+((b.label==="Best defense"||b.label==="Also holds")?"r":"g");
    const l=document.createElement("span"),rr=document.createElement("span");
    l.textContent=b.san+(b.tempting?" (tempting)":"");rr.textContent=b.label+" \u00B7 you "+b.wp+"%";
    btn.appendChild(l);btn.appendChild(rr);
    btn.onclick=()=>openReview(res.start,b.line,"If "+b.san+": ",true,"If the opponent plays "+b.san+" ("+b.label.toLowerCase()+")...",1500);
    box.appendChild(btn);
  });
}

function goStep(i,reveal){
  const R=S.rev;if(!R)return;
  R.i=Math.max(0,Math.min(R.list.length,i));
  S.danger=[];S.mateSq=[];
  const arr=(st,op)=>({a:{from:st.uci.slice(0,2),to:st.uci.slice(2,4),mine:st.mine,n:st.n},op:op});
  if(R.i===0){
    S.fen=R.start;S.last=null;S.badge=null;
    S.arrows=reveal?[]:R.list.map(st=>arr(st,0.9));
    $("note").textContent=(reveal?"Arrows coming one by one... ":"")+"Whole line: "+R.list.length+" moves. Green = you, red = opponent.";
  }else{
    const st=R.list[R.i-1];
    S.fen=st.fen;S.last=[st.uci.slice(0,2),st.uci.slice(2,4)];S.badge={sq:st.uci.slice(2,4),n:st.n};
    S.arrows=R.list.slice(0,R.i).map((s,k)=>arr(s,k===R.i-1?1:0.3));
    if(st.cap)S.danger.push(st.cap);
    if(st.chk)S.danger.push(st.chk);
    S.mateSq=(st.mate&&st.chk)?[st.chk]:[];
    $("note").textContent=noteFor(st);
  }
  const parts=R.list.map((st,k)=>(k+1===R.i?"<b>":"")+st.n+" "+st.san+(k+1===R.i?"</b>":""));
  $("cap").innerHTML=R.title+parts.join(" ");
  render();
}

function stopPlay(){
  if(S.auto){clearTimeout(S.auto);S.auto=null;}
  if(S.rtimer){clearTimeout(S.rtimer);S.rtimer=null;}
  if(S.timer){clearInterval(S.timer);S.timer=null;}
  $("rPlay").innerHTML="&#9654; Play";
}
function togglePlay(){
  if(!S.rev)return;
  if(S.timer){stopPlay();return;}
  if(S.auto){clearTimeout(S.auto);S.auto=null;}
  if(S.rtimer){clearTimeout(S.rtimer);S.rtimer=null;}
  if(S.rev.i>=S.rev.list.length)goStep(0);
  $("rPlay").innerHTML="&#10074;&#10074; Pause";
  S.timer=setInterval(()=>{if(S.rev.i>=S.rev.list.length){stopPlay();return;}goStep(S.rev.i+1);},S.delay);
}
function cycleSpeed(){
  spd=(spd+1)%3;S.delay=SPEEDS[spd][0];$("rSpeed").textContent=SPEEDS[spd][1];
  if(S.timer){stopPlay();togglePlay();}
}

function hint(){
  if(S.mode!=="solve")return;
  S.hintLvl++;
  if(S.hintLvl===1)setStatus("Hint: move your "+S.puz.hint_piece+"."+(S.puz.mate?" There is a forced MATE.":""));
  else{S.hintSq=S.puz.hint_from;setStatus("The piece is highlighted. Where should it go?");render();}
}

async function next(){
  stopPlay();S.retry=false;S.streak=0;S.mateSq=[];S.rev=null;S.res=null;S.sel=null;S.targets=[];S.last=null;S.badge=null;S.hintSq=null;S.hintLvl=0;S.danger=[];S.arrows=[];S.contN=0;
  show("result",false);show("rev",false);show("after",false);show("ctl2",false);show("ctl",true);$("opts").classList.add("hidden");$("opts").innerHTML="";
  setStatus("Loading...");
  let p;
  try{p=await api("/api/next");}catch(e){setStatus("Server error: "+e);return;}
  if(p.stats&&S.mode!=="prise")$("st").innerHTML="Due <b>"+p.stats.due+"</b> &middot; New <b>"+p.stats.new+"</b>";
  if(p.none){S.mode="idle";S.fen="8/8/8/8/8/8/8/8 w - - 0 1";render();setStatus("Nothing left for now. Come back later.");show("ctl",false);return;}
  S.puz=p;S.fen=p.fen;S.me=p.me;S.legal=p.legal;S.mode="solve";
  setStatus("You are "+(p.me==="white"?"White":"Black")+". Find the best move.");
  render();
}

function goHome(){
  stopPlay();if(typeof vstop==="function")vstop();if(typeof rvStop==="function")rvStop();if(typeof cpStop==="function")cpStop();if(typeof rpStop==="function")rpStop();show("opw",false);show("hdw",false);if(typeof hdStop==="function")hdStop();show("rvw",false);show("coachw",false);show("trw",false);show("studyHome",false);
  S.mode="idle";S.retry=false;S.hideLbl=false;S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];
  show("home",true);show("stage",false);show("hdr",false);
}
function openMode(m){
  show("home",false);show("stage",true);show("hdr",true);
  S.mateSq=[];show("studyHome",false);show("trw",false);show("coachw",false);show("opw",false);show("hdw",false);if(typeof hdStop==="function")hdStop();if(typeof rpStop==="function")rpStop();if(typeof cpStop==="function")cpStop();show("rvw",false);show("bw",true);show("status",true);if(typeof rvStop==="function")rvStop();
  S.hideLbl=false;S.picked=[];S.good=[];S.miss=[];S.wrongSq=[];S.arrows=[];
  if(m==="rescue"){show("train",true);show("viz",false);show("ptop",true);next();}
  else if(m==="trainer"){show("train",false);show("viz",false);show("ptop",false);trOpen();}
  else if(m==="coach"){show("train",false);show("viz",false);show("ptop",false);cpOpen();}
  else if(m==="review"){show("train",false);show("viz",false);show("ptop",false);rvOpen();}
  else if(m==="openings"){show("train",false);show("viz",false);show("ptop",false);rpOpen();}
  else if(m==="hard"){show("train",false);show("viz",false);show("ptop",false);hdOpen();}
  else if(m==="prise")startPrise();
  else startCoords();
}
$("bHome").onclick=goHome;
$("mRescue").onclick=()=>openMode("rescue");
$("mPrise").onclick=()=>openMode("prise");
$("mCoords").onclick=()=>openMode("coords");
$("mReview").onclick=()=>openMode("review");
function openStudy(){
  stopPlay();show("home",false);show("stage",false);show("hdr",true);show("studyHome",true);
}
$("mStudy").onclick=openStudy;
$("sTrain").onclick=()=>openMode("trainer");
$("sPlay").onclick=()=>openMode("coach");
$("sOpen").onclick=()=>openMode("openings");
$("sHard").onclick=()=>openMode("hard");
$("bRetry").onclick=retry;
$("bHint").onclick=hint;$("bSkip").onclick=skip;$("bNext").onclick=next;
$("bShow").onclick=showBest;$("bStop").onclick=stopCont;
$("bBest").onclick=()=>startReview("best",true);$("bPun").onclick=()=>startReview("pun",true);
$("bOpt").onclick=showOptions;$("lv").onclick=()=>{lv=(lv+1)%3;$("lv").textContent=LV_NAMES[lv];};
$("rPrev").onclick=()=>{stopPlay();goStep(S.rev.i-1);};
$("rNext").onclick=()=>{stopPlay();goStep(S.rev.i+1);};
$("rPlay").onclick=togglePlay;$("rSpeed").onclick=cycleSpeed;
</script>
<script src="/vision.js"></script>
<script src="/review.js"></script>
<script src="/coach.js"></script>
<script src="/rep.js"></script>
<script src="/hard.js"></script>
<script>goHome();</script></body></html>
"""


if __name__ == "__main__":
    print(f"{len(PUZ)} puzzles loaded. Open http://localhost:{PORT} in your phone browser. Ctrl+C to stop.")
    try:
        HTTPServer(("127.0.0.1", PORT), H).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if ENG:
            ENG.quit()
