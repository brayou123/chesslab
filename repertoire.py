"""ChessLab openings: loads rep_*.txt, verifies every move with python-chess, builds the variation tree, keeps spaced-repetition progress."""
import chess, glob, hashlib, json, os, re, time

BASE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(BASE, "data", "rep.json")
INTERVALS = [0, 1, 3, 7, 14, 30]          # days per Leitner box
KINDS = ("main", "side", "trap", "deviation", "transposition")
TOKEN = re.compile(r"\{[^}]*\}|\[[a-z]+\]|[^\s{}\[\]]+")
NUMPFX = re.compile(r"^\d+\.+")
RESULTS = {"1-0", "0-1", "1/2-1/2", "*"}
LIST_SECTIONS = ("plans", "structure", "keysquares", "endgames", "mistakes", "motifs")

# Planned curriculum (from the spec). "ready" means a rep_<id>.txt exists and loads.
CURRICULUM = [
    ("italian", "white", "Italian Game", ["Giuoco Piano", "Giuoco Pianissimo", "Two Knights Defense", "Evans Gambit", "Fried Liver Attack", "Italian Gambit", "Hungarian Defense"]),
    ("alapin", "white", "Sicilian Alapin", ["2...Nf6", "2...d5", "2...d6", "2...Nc6", "Main central lines"]),
    ("frenchadv", "white", "French Advance", ["3...c5", "3...Nc6", "3...Qb6", "Central pressure and pawn-chain plans"]),
    ("ckadv", "white", "Caro-Kann Advance", ["3...Bf5", "3...c5", "3...e6", "Short Variation", "Tal Variation"]),
    ("scandi", "white", "Scandinavian", ["2...Qxd5", "2...Nf6", "Qa5 systems", "Icelandic Gambit", "Portuguese Variation"]),
    ("caro", "black", "Caro-Kann", ["Classical", "Advance", "Exchange", "Panov-Botvinnik", "Two Knights Attack", "Fantasy"]),
    ("qgd", "black", "Queen's Gambit Declined", ["Orthodox", "Tartakower", "Lasker", "Exchange", "Ragozin", "Cambridge Springs"]),
    ("kid", "black", "King's Indian", ["Classical", "Samisch", "Fianchetto", "Four Pawns", "Averbakh", "Mar del Plata plans"]),
    ("slav", "black", "Slav", ["Main Line", "Exchange", "Semi-Slav", "Meran", "Botvinnik", "Moscow"]),
    ("english", "black", "English vs Black systems", ["Symmetrical", "Reversed Sicilian structures", "...e5 systems", "...Nf6/...e6/...d5 setups", "Four Knights English"]),
    ("alekhine", "white", "Alekhine Defense", ["Classical", "Four Pawns Attack", "Exchange Variation"]),
    ("pirc", "white", "Pirc Defense", ["Austrian Attack", "Classical System", "150 Attack"]),
    ("modern", "white", "Modern Defense", ["Be3/Qd2 setup", "Nf3 setup", "f4 setup"]),
    ("nf3", "black", "1.Nf3 Systems", ["Réti ...d5 setup", "Symmetrical English", "Queen's Gambit transposition", "Nimzo-Indian transposition"]),
]

_CACHE = {}


# ------------------------------------------------------------------ parsing
def _tokens(body):
    """-> list of [san, comment, flags]"""
    out = []
    for t in TOKEN.findall(body):
        if t[0] == "{":
            if out:
                c = " ".join(t[1:-1].split())
                out[-1][1] = (out[-1][1] + " " + c).strip()
            continue
        if t[0] == "[":
            if out:
                out[-1][2].append(t[1:-1])
            continue
        t = NUMPFX.sub("", t).rstrip("!?")
        if not t or t in RESULTS:
            continue
        out.append([t, "", []])
    return out


def _parse_file(text):
    op = {"id": "", "name": "", "color": "white", "text": {}, "lists": {}, "themes": [], "lines": []}
    sec, buf, cur = None, [], None

    def flush():
        nonlocal buf
        if sec is None:
            buf = []
            return
        raw = "\n".join(buf).strip()
        if sec == "line":
            cur["body"] = raw
        elif sec in LIST_SECTIONS:
            items = []
            for ln in buf:
                if ln.startswith("- "):
                    items.append(ln[2:].strip())
                elif ln.strip() and items:
                    items[-1] += " " + ln.strip()
            op["lists"][sec] = items
        elif sec == "themes":
            for ln in buf:
                if ln.strip():
                    p = [x.strip() for x in ln.split("|")]
                    op["themes"].append({"key": p[0], "label": p[1] if len(p) > 1 else p[0], "why": p[2] if len(p) > 2 else ""})
        else:
            op["text"][sec] = raw
        buf = []

    for ln in text.splitlines():
        if ln.startswith("@"):
            flush()
            head, _, rest = ln[1:].partition(" ")
            sec = head.strip()
            if sec == "opening":
                p = [x.strip() for x in rest.split("|")]
                op["id"], op["color"], op["name"] = p[0], p[1], p[2]
                sec = None
            elif sec == "line":
                p = [x.strip() for x in rest.split("|")]
                cur = {"id": p[0], "kind": p[1], "name": p[2], "tags": [x.strip() for x in p[3].split(",") if x.strip()] if len(p) > 3 else [],
                       "summary": p[4] if len(p) > 4 else "", "when": p[5] if len(p) > 5 else "", "body": ""}
                op["lines"].append(cur)
        else:
            buf.append(ln)
    flush()
    return op


# ------------------------------------------------------------------ tree
def _nkey(sans):
    return hashlib.md5(" ".join(sans).encode()).hexdigest()[:8]


def _build(op):
    color_white = op["color"] == "white"
    start = chess.Board().fen()
    nodes = [{"i": 0, "p": -1, "s": "", "u": "", "f": start, "c": "", "k": [], "h": [], "m": 0, "y": _nkey([])}]
    lines, broken, warnings = [], [], []
    seen_ids = set()
    for L in op["lines"]:
        lid = L["id"]
        if lid in seen_ids:
            broken.append({"id": lid, "name": L["name"], "error": "duplicate line id"})
            continue
        seen_ids.add(lid)
        toks = _tokens(L["body"])
        board = chess.Board()
        steps, err = [], None
        for n, (san, com, flags) in enumerate(toks, 1):
            try:
                mv = board.parse_san(san)
            except ValueError:
                err = "ply %d: '%s' is not legal here" % (n, san)
                break
            mine = 1 if board.turn == color_white else 0
            ssan = board.san(mv)
            uci = mv.uci()
            board.push(mv)
            steps.append((ssan, uci, board.fen(), com, flags, mine))
        if err is None and not steps:
            err = "empty line"
        if err is None and L["kind"] not in KINDS:
            err = "unknown kind '%s'" % L["kind"]
        if err:
            broken.append({"id": lid, "name": L["name"], "error": err})
            continue
        cur, path, sans = 0, [], []
        for ssan, uci, fen, com, flags, mine in steps:
            sans.append(ssan)
            nxt = next((c for c in nodes[cur]["h"] if nodes[c]["s"] == ssan), None)
            if nxt is None:
                nxt = len(nodes)
                nodes.append({"i": nxt, "p": cur, "s": ssan, "u": uci, "f": fen, "c": "", "k": [], "h": [], "m": mine, "y": _nkey(sans)})
                nodes[cur]["h"].append(nxt)
            nd = nodes[nxt]
            if com:
                if nd["c"] and nd["c"] != com:
                    warnings.append("%s: conflicting comments at '%s' (line %s)" % (op["id"], " ".join(sans), lid))
                elif not nd["c"]:
                    nd["c"] = com
            for f in flags:
                if f not in nd["k"]:
                    nd["k"].append(f)
            cur = nxt
            path.append(nxt)
        lines.append({"id": lid, "name": L["name"], "kind": L["kind"], "tags": L["tags"], "summary": L["summary"], "when": L["when"], "path": path, "plies": len(path)})
    for nd in nodes[1:]:
        if nd["m"] and not nd["c"]:
            warnings.append("%s: no explanation for my move '%s' after %s" % (op["id"], nd["s"], _path_text(nodes, nd["i"])))
    for ln in lines:
        last = nodes[ln["path"][-1]]
        if not last["c"]:
            warnings.append("%s: line '%s' ends without a plan comment" % (op["id"], ln["id"]))
    return {"id": op["id"], "name": op["name"], "color": op["color"], "text": op["text"], "lists": op["lists"], "themes": op["themes"],
            "nodes": nodes, "lines": lines, "broken": broken, "warnings": warnings}


def _path_text(nodes, i):
    sans = []
    while i > 0:
        sans.append(nodes[i]["s"])
        i = nodes[i]["p"]
    return " ".join(reversed(sans))


def load(force=False):
    if _CACHE and not force:
        return _CACHE
    _CACHE.clear()
    for fn in sorted(glob.glob(os.path.join(BASE, "rep_*.txt"))):
        try:
            op = _parse_file(open(fn, encoding="utf-8").read())
            if op["id"]:
                _CACHE[op["id"]] = _build(op)
        except Exception as e:  # a bad file must never take the server down
            _CACHE["_err_" + os.path.basename(fn)] = {"id": "_err", "error": "%s: %s" % (fn, e)}
    return _CACHE


# ------------------------------------------------------------------ progress
def _store():
    try:
        return json.load(open(STORE, encoding="utf-8"))
    except Exception:
        return {"lines": {}, "nodes": {}}


def _save(s):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    json.dump(s, open(STORE, "w", encoding="utf-8"))


def _weak(n):
    return n.get("err", 0) > 0 and n.get("streak", 0) < 3


def _stats(op, st, now):
    due = new = learned = weak = 0
    for ln in op["lines"]:
        p = st["lines"].get(op["id"] + "/" + ln["id"])
        if not p or p.get("box") is None:
            new += 1
        else:
            if p["due"] <= now:
                due += 1
            if p["box"] >= 4:
                learned += 1
    for nd in op["nodes"][1:]:
        if nd["m"] and _weak(st["nodes"].get(op["id"] + "/" + nd["y"], {})):
            weak += 1
    return {"lines": len(op["lines"]), "new": new, "due": due, "learned": learned, "weak": weak}


def list_openings():
    ops = load()
    st, now = _store(), time.time()
    out = []
    ready = set()
    for oid, op in ops.items():
        if oid.startswith("_err_"):
            continue
        ready.add(oid)
        out.append({"id": oid, "name": op["name"], "color": op["color"], "ready": True, "stats": _stats(op, st, now),
                    "broken": len(op["broken"]), "warnings": len(op["warnings"])})
    for oid, color, name, subs in CURRICULUM:
        if oid not in ready:
            out.append({"id": oid, "name": name, "color": color, "ready": False, "subs": subs})
    errs = [v["error"] for k, v in ops.items() if k.startswith("_err_")]
    return {"openings": out, "errors": errs}


def open_opening(oid):
    op = load().get(oid)
    if not op:
        return {"error": "unknown opening"}
    st, now = _store(), time.time()
    lp = {ln["id"]: st["lines"].get(oid + "/" + ln["id"]) for ln in op["lines"]}
    npg = {}
    for nd in op["nodes"][1:]:
        r = st["nodes"].get(oid + "/" + nd["y"])
        if r:
            npg[nd["i"]] = {"err": r.get("err", 0), "streak": r.get("streak", 0), "weak": _weak(r)}
    out = dict(op)
    out["progress"] = {"lines": lp, "nodes": npg}
    out["stats"] = _stats(op, st, now)
    out["now"] = now
    return out


def record(oid, lid, errs, oks, mode, full):
    op = load().get(oid)
    if not op:
        return {"error": "unknown opening"}
    st, now = _store(), time.time()
    nodes = op["nodes"]
    for i in errs:
        if 0 < i < len(nodes):
            r = st["nodes"].setdefault(oid + "/" + nodes[i]["y"], {"err": 0, "streak": 0})
            r["err"] = r.get("err", 0) + 1
            r["streak"] = 0
    for i in oks:
        if 0 < i < len(nodes) and i not in errs:
            r = st["nodes"].get(oid + "/" + nodes[i]["y"])
            if r:
                r["streak"] = r.get("streak", 0) + 1
    if not lid:
        _save(st)
        return {"line": None, "stats": _stats(op, st, now), "now": now}
    key = oid + "/" + lid
    p = st["lines"].get(key) or {"box": None, "due": 0, "seen": 0, "pass": 0, "fail": 0}
    p["seen"] = p.get("seen", 0) + 1
    if mode == "test" and full:
        if errs:
            p["box"], p["fail"] = 0, p.get("fail", 0) + 1
        else:
            p["box"] = 1 if p.get("box") is None else min(5, p["box"] + 1)
            p["pass"] = p.get("pass", 0) + 1
        p["due"] = now + INTERVALS[p["box"]] * 86400
    st["lines"][key] = p
    _save(st)
    return {"line": p, "stats": _stats(op, st, now), "now": now}
