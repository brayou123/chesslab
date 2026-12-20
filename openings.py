# Compact opening table: name -> SAN moves (no move numbers). Used by the trainer to name the line and show book moves.
RAW = [
 ("Italian Game", "e4 e5 Nf3 Nc6 Bc4"),
 ("Giuoco Piano", "e4 e5 Nf3 Nc6 Bc4 Bc5"),
 ("Evans Gambit", "e4 e5 Nf3 Nc6 Bc4 Bc5 b4"),
 ("Two Knights Defense", "e4 e5 Nf3 Nc6 Bc4 Nf6"),
 ("Fried Liver Attack (trap)", "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7"),
 ("Ruy Lopez", "e4 e5 Nf3 Nc6 Bb5"),
 ("Ruy Lopez: Morphy Defense", "e4 e5 Nf3 Nc6 Bb5 a6"),
 ("Berlin Defense", "e4 e5 Nf3 Nc6 Bb5 Nf6"),
 ("Scotch Game", "e4 e5 Nf3 Nc6 d4"),
 ("Petrov's Defense", "e4 e5 Nf3 Nf6"),
 ("Philidor Defense", "e4 e5 Nf3 d6"),
 ("King's Gambit", "e4 e5 f4"),
 ("Vienna Game", "e4 e5 Nc3"),
 ("Bishop's Opening", "e4 e5 Bc4"),
 ("Scholar's Mate attempt (trap)", "e4 e5 Bc4 Nc6 Qh5"),
 ("Center Game", "e4 e5 d4 exd4 Qxd4"),
 ("Danish Gambit", "e4 e5 d4 exd4 c3"),
 ("Sicilian Defense", "e4 c5"),
 ("Sicilian: Open", "e4 c5 Nf3 d6 d4 cxd4 Nxd4"),
 ("Sicilian: Najdorf", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6"),
 ("Sicilian: Dragon", "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6"),
 ("Sicilian: Alapin", "e4 c5 c3"),
 ("Sicilian: Closed", "e4 c5 Nc3"),
 ("French Defense", "e4 e6"),
 ("French: Advance", "e4 e6 d4 d5 e5"),
 ("French: Winawer", "e4 e6 d4 d5 Nc3 Bb4"),
 ("French: Tarrasch", "e4 e6 d4 d5 Nd2"),
 ("Caro-Kann Defense", "e4 c6"),
 ("Caro-Kann: Advance", "e4 c6 d4 d5 e5"),
 ("Caro-Kann: Classical", "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5"),
 ("Scandinavian Defense", "e4 d5"),
 ("Alekhine's Defense", "e4 Nf6"),
 ("Pirc Defense", "e4 d6 d4 Nf6 Nc3 g6"),
 ("Modern Defense", "e4 g6"),
 ("Queen's Gambit", "d4 d5 c4"),
 ("Queen's Gambit Accepted", "d4 d5 c4 dxc4"),
 ("Queen's Gambit Declined", "d4 d5 c4 e6"),
 ("Slav Defense", "d4 d5 c4 c6"),
 ("London System", "d4 d5 Nf3 Nf6 Bf4"),
 ("Indian Defenses", "d4 Nf6"),
 ("King's Indian Defense", "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6"),
 ("Grunfeld Defense", "d4 Nf6 c4 g6 Nc3 d5"),
 ("Nimzo-Indian Defense", "d4 Nf6 c4 e6 Nc3 Bb4"),
 ("Queen's Indian Defense", "d4 Nf6 c4 e6 Nf3 b6"),
 ("Catalan Opening", "d4 Nf6 c4 e6 g3"),
 ("Benoni Defense", "d4 Nf6 c4 c5 d5"),
 ("Budapest Gambit", "d4 Nf6 c4 e5"),
 ("Trompowsky Attack", "d4 Nf6 Bg5"),
 ("Dutch Defense", "d4 f5"),
 ("Englund Gambit (trap)", "d4 e5"),
 ("English Opening", "c4"),
 ("Reti Opening", "Nf3"),
 ("King's Indian Attack", "Nf3 d5 g3"),
 ("Bird's Opening", "f4"),
 ("Larsen's Opening", "b3"),
]


def _clean(t):
    return t.rstrip("+#!?")


TABLE = [(n, [_clean(t) for t in m.split()]) for n, m in RAW]


def lookup(sans):
    """sans: list of SAN moves played so far (both sides). Returns name, book continuations, in_book."""
    s = [_clean(t) for t in sans]
    best = None
    for name, toks in TABLE:
        if len(toks) <= len(s) and s[:len(toks)] == toks:
            if best is None or len(toks) > best[1]:
                best = (name, len(toks))
    book = []
    for name, toks in TABLE:
        if len(toks) > len(s) and toks[:len(s)] == s and toks[len(s)] not in book:
            book.append(toks[len(s)])
    return {"name": best[0] if best else None, "book": book[:5], "in_book": bool(best or book)}
