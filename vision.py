import chess, json, os, random

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}
NAMES = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
         chess.ROOK: "rook", chess.QUEEN: "queen"}
_CACHE = []


def _caps(b, sq):
    moves = b.legal_moves if b.is_valid() else b.pseudo_legal_moves
    return [m for m in moves if m.to_square == sq]


def _see(b, sq):
    """Static exchange: best material gain for the side to move by capturing on sq (never below 0)."""
    victim = b.piece_type_at(sq)
    if victim is None or victim == chess.KING:
        return 0
    caps = _caps(b, sq)
    if not caps:
        return 0
    caps.sort(key=lambda m: VAL[b.piece_type_at(m.from_square)])
    m = caps[0]
    gain = VAL[victim]
    b.push(m)
    score = gain - _see(b, sq)
    b.pop()
    return max(0, score)


def gain_on(board, sq, by_color):
    b = board.copy(stack=False)
    b.turn = by_color
    b.ep_square = None
    return _see(b, sq)


def hanging(board):
    """Pieces that lose material if the other side starts capturing (whole exchange counted)."""
    out = []
    for sq, pc in board.piece_map().items():
        if pc.piece_type == chess.KING:
            continue
        g = gain_on(board, sq, not pc.color)
        if g <= 0:
            continue
        atk = board.attackers(not pc.color, sq)
        dfn = board.attackers(pc.color, sq)
        low = min(VAL[board.piece_type_at(a)] for a in atk) if atk else 0
        if not dfn:
            why = "undefended, it can just be taken"
        elif low < VAL[pc.piece_type]:
            why = "attacked by a cheaper piece, so the trade costs you"
        else:
            why = "more attackers than defenders, the exchange loses material"
        out.append({"sq": chess.square_name(sq), "name": NAMES[pc.piece_type],
                    "color": "white" if pc.color else "black",
                    "why": why + " (net +" + str(g) + ")"})
    return out


def _load(path):
    if _CACHE or not os.path.exists(path):
        return
    seen = set()
    for line in open(path, encoding="utf-8"):
        g = json.loads(line)
        for r in g["moves"]:
            parts = r["fen"].split(" ")
            if (parts[1] == "w") != (g["me"] == "white"):
                continue
            if parts[0] not in seen:
                seen.add(parts[0])
                _CACHE.append(r["fen"])


def _random_pos():
    b = chess.Board()
    for _ in range(random.randint(14, 40)):
        ms = list(b.legal_moves)
        if not ms or b.is_game_over():
            break
        b.push(random.choice(ms))
    return b.fen()


def prise(path):
    _load(path)
    for _ in range(300):
        fen = random.choice(_CACHE) if _CACHE else _random_pos()
        b = chess.Board(fen)
        h = hanging(b)
        if 1 <= len(h) <= 4:
            return {"fen": fen, "me": "white" if b.turn else "black", "targets": h}
    fen = _random_pos()
    b = chess.Board(fen)
    return {"fen": fen, "me": "white" if b.turn else "black", "targets": hanging(b)}
