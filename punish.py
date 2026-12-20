from taunts import roast
import chess, chess.engine, json, random

DEPTH = 12
PV_LEN = 6
TOP_N = 8  # worst mistakes only

TAUNTS = {
    "huge": ["OH NO NO NO... you are about to be DESTROYED!",
             "Pray for your king. This is going to hurt.",
             "Disaster! Watch how you get flogged:"],
    "big":  ["Ooooh no... you will be punished!",
             "That move has consequences. Look:",
             "Bad news: your opponent could have punished you like this:"],
    "mild": ["Hmm... not great. Here is the sting:",
             "A small slip, but it will cost you:"],
}

def tier(loss):
    return "huge" if loss >= 50 else "big" if loss >= 25 else "mild"

def san_line(board, moves):
    b = board.copy()
    out = []
    for i, m in enumerate(moves):
        if b.turn == chess.WHITE:
            prefix = f"{b.fullmove_number}."
        else:
            prefix = f"{b.fullmove_number}..." if i == 0 else ""
        out.append(prefix + b.san(m))
        b.push(m)
    return " ".join(out)

mistakes = sorted(json.load(open("data/mistakes.json")), key=lambda m: -m["loss"])[:TOP_N]
eng = chess.engine.SimpleEngine.popen_uci("stockfish")
eng.configure({"Threads": 1, "Hash": 32})
lim = chess.engine.Limit(depth=DEPTH)

for i, m in enumerate(mistakes, 1):
    board = chess.Board(m["fen"])
    played = board.parse_san(m["move"])
    best_pv = eng.analyse(board, lim).get("pv", [])[:PV_LEN]
    after = board.copy()
    after.push(played)
    if after.is_game_over():
        continue
    pun_pv = eng.analyse(after, lim).get("pv", [])[:PV_LEN]
    print(f"\n#{i}  -{m['loss']:.0f}%   {m['game']}")
    print(roast(tier(m['loss'])))
    print(f"You played : {board.san(played)}")
    print(f"Best was   : {san_line(board, best_pv)}")
    print(f"Punishment : {san_line(after, pun_pv)}")
    print(f"FEN        : {m['fen']}")

eng.quit()
