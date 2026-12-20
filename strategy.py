"""ChessLab Strategic Lab.

Generates interactive positional exercises from the user's analysed game positions.
The heuristics are instructional signals, not a replacement for engine analysis.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
from collections import defaultdict
from typing import Any

import chess

_VERSION = 1
_CATALOG: list[dict[str, Any]] | None = None
_BY_ID: dict[str, dict[str, Any]] = {}
_DATA_PATH: str | None = None

THEMES = {
    "outpost": "Knight outposts",
    "weak_square": "Weak squares",
    "rook_file": "Open files",
    "piece_activity": "Piece improvement",
}


def _stable_id(kind: str, fen: str, salt: str) -> str:
    raw = f"{_VERSION}|{kind}|{fen}|{salt}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:14]


def _pawn_attackers(board: chess.Board, square: chess.Square, color: chess.Color) -> list[chess.Square]:
    return [s for s in board.attackers(color, square)
            if board.piece_at(s) and board.piece_at(s).piece_type == chess.PAWN]


def _pawn_can_challenge(board: chess.Board, square: chess.Square, pawn_color: chess.Color) -> bool:
    """Can an enemy pawn attack this square now or after one clear pawn push?"""
    if _pawn_attackers(board, square, pawn_color):
        return True
    f = chess.square_file(square)
    r = chess.square_rank(square)
    direction = 1 if pawn_color == chess.WHITE else -1
    source_rank = r - 2 * direction
    landing_rank = r - direction
    if not (0 <= source_rank < 8 and 0 <= landing_rank < 8):
        return False
    for source_file in (f - 1, f + 1):
        if not 0 <= source_file < 8:
            continue
        source = chess.square(source_file, source_rank)
        landing = chess.square(source_file, landing_rank)
        piece = board.piece_at(source)
        if (piece and piece.color == pawn_color and piece.piece_type == chess.PAWN
                and board.piece_at(landing) is None):
            # A one-square push is enough to create the pawn attack.
            return True
    return False


def _center_score(square: chess.Square) -> float:
    f, r = chess.square_file(square), chess.square_rank(square)
    return 4.0 - 0.55 * (abs(f - 3.5) + abs(r - 3.5))


def _advance_score(square: chess.Square, color: chess.Color) -> float:
    r = chess.square_rank(square)
    advance = r if color == chess.WHITE else 7 - r
    return advance / 7.0


def _square_features(board: chess.Board, square: chess.Square, color: chess.Color) -> dict[str, Any]:
    friendly = list(board.attackers(color, square))
    enemy = list(board.attackers(not color, square))
    friendly_pawns = [s for s in friendly if board.piece_at(s).piece_type == chess.PAWN]
    enemy_pawn_now = _pawn_attackers(board, square, not color)
    enemy_can_challenge = _pawn_can_challenge(board, square, not color)
    return {
        "center": round(_center_score(square), 2),
        "advance": round(_advance_score(square, color), 2),
        "friendly_attackers": len(friendly),
        "enemy_attackers": len(enemy),
        "pawn_support": bool(friendly_pawns),
        "enemy_pawn_attack": bool(enemy_pawn_now),
        "enemy_pawn_can_challenge": bool(enemy_can_challenge),
    }


def _piece_move_score(board: chess.Board, move: chess.Move, color: chess.Color,
                      piece_type: int, outpost_mode: bool) -> tuple[float, dict[str, Any]]:
    after = board.copy(stack=False)
    after.push(move)
    sq = move.to_square
    ft = _square_features(after, sq, color)
    mobility = len(after.attacks(sq))
    score = ft["center"] * 0.42 + ft["advance"] * 1.5 + min(mobility, 8) * 0.18
    reasons = []
    if ft["center"] >= 2.5:
        score += 0.65
        reasons.append("central influence")
    if ft["pawn_support"]:
        score += 1.45
        reasons.append("supported by a friendly pawn")
    if not ft["enemy_pawn_can_challenge"]:
        score += 1.1
        reasons.append("enemy pawns cannot readily drive it away")
    else:
        score -= 1.35
        reasons.append("enemy pawns can challenge the square")
    if ft["enemy_pawn_attack"]:
        score -= 2.4
        reasons.append("currently attacked by an enemy pawn")
    if ft["enemy_attackers"] > ft["friendly_attackers"]:
        score -= 1.0 * (ft["enemy_attackers"] - ft["friendly_attackers"])
        reasons.append("piece-safety needs attention")
    elif ft["enemy_attackers"] and ft["friendly_attackers"]:
        reasons.append("defended against enemy pressure")
    if piece_type == chess.KNIGHT and outpost_mode:
        rank = chess.square_rank(sq)
        advanced = rank >= 4 if color == chess.WHITE else rank <= 3
        if advanced and not ft["enemy_pawn_can_challenge"]:
            score += 2.0
            reasons.append("advanced, stable knight outpost")
    if not reasons:
        reasons.append("improves the piece's central reach and mobility")
    return score, {**ft, "mobility": mobility, "reasons": reasons}


def _make_move_tasks(board: chess.Board, fen: str) -> list[dict[str, Any]]:
    color = board.turn
    grouped: dict[chess.Square, list[chess.Move]] = defaultdict(list)
    for move in board.legal_moves:
        piece = board.piece_at(move.from_square)
        if not piece or piece.color != color or piece.piece_type not in (chess.KNIGHT, chess.BISHOP):
            continue
        if board.is_capture(move) or board.gives_check(move) or move.promotion:
            continue
        grouped[move.from_square].append(move)

    out: list[dict[str, Any]] = []
    for source, moves in grouped.items():
        if len(moves) < 3:
            continue
        piece = board.piece_at(source)
        is_knight = piece.piece_type == chess.KNIGHT
        kind = "outpost" if is_knight else "piece_activity"
        scored = []
        for move in moves:
            score, features = _piece_move_score(board, move, color, piece.piece_type, is_knight)
            scored.append((score, move, features))
        scored.sort(key=lambda x: x[0], reverse=True)
        chosen = scored[:4]
        if len(chosen) < 3 or chosen[0][0] - chosen[1][0] < 0.45:
            continue
        best_score, best_move, best_features = chosen[0]
        acceptable = [m.uci() for sc, m, _ in chosen if best_score - sc <= 0.35]
        candidates = []
        for sc, move, features in chosen:
            candidates.append({
                "uci": move.uci(),
                "from": chess.square_name(move.from_square),
                "to": chess.square_name(move.to_square),
                "score": round(sc, 2),
                "features": features,
            })
        p_name = chess.piece_name(piece.piece_type).capitalize()
        theme_title = "Find the strongest knight outpost" if is_knight else "Improve your bishop's position"
        prompt = (f"Move your {p_name.lower()} from {chess.square_name(source)} to its strongest stable square."
                  if is_knight else f"Improve your bishop from {chess.square_name(source)}. Choose the most useful quiet move.")
        best_to = chess.square_name(best_move.to_square)
        best_reason = "; ".join(best_features["reasons"][:3])
        explanation = (
            f"{best_to} scores highest because it offers {best_reason}. "
            "A good piece square is not just central: it must also be useful, sufficiently safe, "
            "and difficult for the opponent's pawns to challenge."
        )
        plan = (
            "After placing the knight, reinforce its support and improve the remaining pieces. "
            "If the opponent cannot exchange or chase it with a pawn, use the outpost to restrict their position."
            if is_knight else
            "After improving the bishop, check which diagonal it now controls and whether a pawn break can open that diagonal. "
            "Do not spend tempi moving the bishop again without a concrete improvement."
        )
        salt = f"{source}|{best_move.uci()}|" + ",".join(c["uci"] for c in candidates)
        out.append({
            "id": _stable_id(kind, fen, salt), "kind": kind,
            "theme": "outpost" if is_knight else "piece_activity", "fen": fen,
            "me": "white" if color == chess.WHITE else "black",
            "prompt": prompt,
            "subtitle": "Choose on the board: select the piece, then its destination.",
            "piece_square": chess.square_name(source), "piece": p_name,
            "candidates": candidates, "acceptable": acceptable,
            "solution": best_move.uci(), "solution_square": best_to,
            "hint": "Compare pawn support, enemy pawn challenges, piece safety, central influence, and the activity gained after the move.",
            "explanation": explanation, "plan": plan,
            "principle": "A strong outpost (مربع ارتكاز) is advanced, useful, supported, and hard to challenge with pawns." if is_knight
                         else "Piece improvement (تحسين القطعة) means increasing activity without creating a new weakness.",
        })
    return out


def _make_weak_square_task(board: chess.Board, fen: str) -> dict[str, Any] | None:
    color = board.turn
    enemy = not color
    ranks = (range(4, 7) if color == chess.WHITE else range(1, 4))
    scored = []
    for rank in ranks:
        for file_ in range(2, 6):
            sq = chess.square(file_, rank)
            if board.piece_at(sq) is not None:
                continue
            ft = _square_features(board, sq, color)
            if ft["friendly_attackers"] == 0:
                continue
            score = ft["center"] * 0.35 + ft["advance"] * 0.7
            score += 2.4 if not ft["enemy_pawn_can_challenge"] else -1.8
            score += 1.25 if ft["pawn_support"] else 0.0
            score += min(ft["friendly_attackers"], 3) * 0.38
            score -= min(ft["enemy_attackers"], 3) * 0.42
            scored.append((score, sq, ft))
    scored.sort(key=lambda x: x[0], reverse=True)
    if len(scored) < 4 or scored[0][0] - scored[1][0] < 0.32:
        return None
    choices = scored[:4]
    best_score, best_sq, best_ft = choices[0]
    accepted = [chess.square_name(sq) for sc, sq, _ in choices if best_score - sc <= 0.28]
    candidates = [{"square": chess.square_name(sq), "score": round(sc, 2), "features": ft}
                  for sc, sq, ft in choices]
    answer = chess.square_name(best_sq)
    explanation = (
        f"{answer} is the strongest candidate because the opponent's pawns cannot readily challenge it, "
        f"while your side controls it with {best_ft['friendly_attackers']} piece(s) and "
        f"{'has pawn support' if best_ft['pawn_support'] else 'has no direct pawn support'}. "
        "That combination makes it a potential long-term weakness in the opponent's camp."
    )
    plan = (
        "A practical plan is to place a piece on or near the square, support the occupant, and avoid exchanging "
        "the piece that controls it unless the exchange wins something concrete. Then use the space or target it creates."
    )
    salt = ",".join(c["square"] for c in candidates)
    return {
        "id": _stable_id("weak_square", fen, salt), "kind": "square", "theme": "weak_square", "fen": fen,
        "me": "white" if color == chess.WHITE else "black",
        "prompt": "Find the most exploitable weak square in the opponent's camp.",
        "subtitle": "Tap one of the candidate squares on the board.",
        "candidates": candidates, "acceptable": accepted, "solution": answer,
        "hint": "Start with pawn structure: which central square cannot be challenged by an enemy pawn? Then check whether your pieces can use it.",
        "explanation": explanation, "plan": plan,
        "principle": "A weak square (مربع ضعيف) is hard for the opponent to defend or challenge with pawns; it becomes useful when your pieces can occupy or control it.",
    }


def _make_rook_file_task(board: chess.Board, fen: str) -> dict[str, Any] | None:
    color = board.turn
    scored = []
    for file_ in range(8):
        own_pawns = sum(1 for r in range(8)
                        if (p := board.piece_at(chess.square(file_, r)))
                        and p.color == color and p.piece_type == chess.PAWN)
        enemy_pawns = sum(1 for r in range(8)
                          if (p := board.piece_at(chess.square(file_, r)))
                          and p.color != color and p.piece_type == chess.PAWN)
        if own_pawns:
            continue
        rooks = [chess.square_name(s) for s in board.pieces(chess.ROOK, color)
                 if chess.square_file(s) == file_]
        score = 4.2 if enemy_pawns == 0 else 2.65
        if file_ in (3, 4):
            score += 0.55
        score += min(1.4, len(rooks) * 0.7)
        enemy_king = board.king(not color)
        if enemy_king is not None and chess.square_file(enemy_king) == file_:
            score += 0.5
        status = "open" if enemy_pawns == 0 else "semi-open"
        scored.append((score, file_, status, enemy_pawns, rooks))
    scored.sort(key=lambda x: x[0], reverse=True)
    if len(scored) < 3:
        return None
    choices = scored[:4]
    best_score, best_file, best_status, best_enemy_pawns, best_rooks = choices[0]
    if len(choices) > 1 and best_score - choices[1][0] < 0.25:
        # Near-equal files are genuinely comparable; still accept them all.
        pass
    candidates = [{"file": "abcdefgh"[f], "square": "abcdefgh"[f] + "4",
                   "status": status, "enemy_pawns": n, "score": round(sc, 2), "rooks": rooks}
                  for sc, f, status, n, rooks in choices]
    accepted = [c["file"] for c in candidates if best_score - c["score"] <= 0.28]
    answer = "abcdefgh"[best_file]
    description = "fully open" if best_status == "open" else "semi-open"
    explanation = (
        f"The {answer}-file is the strongest candidate: it is {description} for your side "
        f"({'no pawns on either side' if best_status == 'open' else 'you have no pawn there, while the opponent still has a pawn'}). "
        "A rook can use the file to pressure pawns, invade, or reach the seventh rank."
    )
    plan = (
        "Bring a rook to the file, then look for a safe entry square. If the file is blocked by an enemy pawn, "
        "attack it with a second rook or a minor piece before forcing an exchange."
    )
    salt = ",".join(c["file"] for c in candidates)
    return {
        "id": _stable_id("rook_file", fen, salt), "kind": "file", "theme": "rook_file", "fen": fen,
        "me": "white" if color == chess.WHITE else "black",
        "prompt": "Which file should you aim to occupy with a rook?",
        "subtitle": "Tap the marked square on the file you would activate.",
        "candidates": candidates, "acceptable": accepted, "solution": answer,
        "hint": "A rook usually becomes more powerful on an open file, or a semi-open file where only the opponent has pawns.",
        "explanation": explanation, "plan": plan,
        "principle": "Open file (عمود مفتوح): no pawns remain on the file. Semi-open file (عمود نصف مفتوح): your pawns are absent, while enemy pawns remain as targets.",
    }


def _load_positions(data_path: str) -> list[str]:
    positions: list[str] = []
    seen: set[str] = set()
    if not os.path.exists(data_path):
        return positions
    with open(data_path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                game = json.loads(line)
            except Exception:
                continue
            for record in game.get("moves", []):
                fen = record.get("fen")
                if not fen or fen in seen:
                    continue
                try:
                    board = chess.Board(fen)
                    if not board.is_valid() or board.is_game_over() or len(board.piece_map()) < 10:
                        continue
                except Exception:
                    continue
                seen.add(fen)
                positions.append(fen)
    return positions


def _build_catalog(data_path: str) -> list[dict[str, Any]]:
    positions = _load_positions(data_path)
    catalog: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for fen in positions:
        try:
            board = chess.Board(fen)
            tasks = _make_move_tasks(board, fen)
            weak = _make_weak_square_task(board, fen)
            rook = _make_rook_file_task(board, fen)
            if weak:
                tasks.append(weak)
            if rook:
                tasks.append(rook)
            for task in tasks:
                if task["id"] not in seen_ids:
                    seen_ids.add(task["id"])
                    catalog.append(task)
        except Exception:
            # One malformed or unusual position must never prevent the rest of the bank loading.
            continue
    return catalog


def _progress_path(data_path: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(data_path)), "strategy_progress.json")


def _read_progress(data_path: str) -> dict[str, Any]:
    path = _progress_path(data_path)
    if not os.path.exists(path):
        return {"version": _VERSION, "tasks": {}}
    try:
        data = json.load(open(path, encoding="utf-8"))
        if data.get("version") != _VERSION or not isinstance(data.get("tasks"), dict):
            return {"version": _VERSION, "tasks": {}}
        return data
    except Exception:
        return {"version": _VERSION, "tasks": {}}


def _write_progress(data_path: str, progress: dict[str, Any]) -> None:
    path = _progress_path(data_path)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(progress, handle, ensure_ascii=False)
    os.replace(temp, path)


def _catalog(data_path: str) -> list[dict[str, Any]]:
    global _CATALOG, _BY_ID, _DATA_PATH
    abs_path = os.path.abspath(data_path)
    if _CATALOG is None or _DATA_PATH != abs_path:
        _CATALOG = _build_catalog(abs_path)
        _BY_ID = {item["id"]: item for item in _CATALOG}
        _DATA_PATH = abs_path
    return _CATALOG


def stats(data_path: str) -> dict[str, Any]:
    catalog = _catalog(data_path)
    progress = _read_progress(data_path).get("tasks", {})
    by_theme = {}
    for theme in THEMES:
        items = [t for t in catalog if t["theme"] == theme]
        mastered = sum(1 for t in items if progress.get(t["id"], {}).get("mastered"))
        by_theme[theme] = {"total": len(items), "mastered": mastered}
    return {"total": len(catalog), "mastered": sum(x["mastered"] for x in by_theme.values()),
            "themes": by_theme}


def next_task(data_path: str, theme: str = "all") -> dict[str, Any]:
    catalog = _catalog(data_path)
    if theme not in ("all", *THEMES.keys()):
        theme = "all"
    pool = [t for t in catalog if theme == "all" or t["theme"] == theme]
    if not pool:
        return {"done": True, "stats": stats(data_path),
                "message": "No qualifying positions for this theme were found in the current game archive. Try All exercises or another theme."}
    progress = _read_progress(data_path)
    records = progress["tasks"]
    remaining = [t for t in pool if not records.get(t["id"], {}).get("mastered")]
    if not remaining:
        st = stats(data_path)
        return {"done": True, "stats": st, "message": "This set is mastered. Switch to another theme or reset your practice set."}
    fresh = [t for t in remaining if records.get(t["id"], {}).get("seen", 0) == 0]
    chosen = random.choice(fresh if fresh else remaining)
    rec = records.setdefault(chosen["id"], {"seen": 0, "attempts": 0, "mastered": False})
    rec["seen"] = int(rec.get("seen", 0)) + 1
    _write_progress(data_path, progress)

    hidden_fields = ("solution", "solution_square", "acceptable", "candidates", "hint", "explanation", "plan", "principle")
    public = {k: v for k, v in chosen.items() if k not in hidden_fields}
    public["candidates"] = []
    if chosen["kind"] in ("outpost", "piece_activity"):
        public["candidates"] = [{"from": c["from"], "to": c["to"]} for c in chosen["candidates"]]
        public["legal"] = {chosen["piece_square"]: [c["to"] for c in chosen["candidates"]]}
        public["targets"] = [c["to"] for c in chosen["candidates"]]
    elif chosen["kind"] == "square":
        public["candidates"] = [{"square": c["square"]} for c in chosen["candidates"]]
        public["targets"] = [c["square"] for c in chosen["candidates"]]
        public["legal"] = {}
    else:
        public["candidates"] = [{"square": c["square"], "file": c["file"]} for c in chosen["candidates"]]
        public["targets"] = [c["square"] for c in chosen["candidates"]]
        public["legal"] = {}
    public["stats"] = stats(data_path)
    return public


def hint(data_path: str, task_id: str) -> dict[str, Any]:
    task = _BY_ID.get(task_id)
    if not task:
        return {"error": "unknown task"}
    return {"hint": task["hint"]}


def answer(data_path: str, task_id: str, choice: str) -> dict[str, Any]:
    task = _BY_ID.get(task_id)
    if not task:
        return {"error": "unknown task"}
    choice = str(choice or "")
    if task["kind"] in ("outpost", "piece_activity"):
        selected = next((c for c in task["candidates"] if c["uci"] == choice), None)
        if selected is None:
            return {"error": "Choose one of the highlighted legal destinations."}
        correct = choice in task["acceptable"]
        chosen_label = f"{selected['from']}–{selected['to']}"
        answer_label = f"{task['piece_square']}–{task['solution_square']}"
        chosen_reason = "; ".join(selected["features"]["reasons"][:3])
    elif task["kind"] == "square":
        selected = next((c for c in task["candidates"] if c["square"] == choice), None)
        if selected is None:
            return {"error": "Choose one of the marked candidate squares."}
        correct = choice in task["acceptable"]
        chosen_label = choice
        answer_label = task["solution"]
        ft = selected["features"]
        chosen_reason = ("enemy pawns can challenge it" if ft["enemy_pawn_can_challenge"]
                         else "enemy pawns cannot readily challenge it") + "; " + \
                        ("your pieces control it" if ft["friendly_attackers"] else "your pieces do not control it")
    else:
        selected = next((c for c in task["candidates"] if c["file"] == choice or c["square"] == choice), None)
        if selected is None:
            return {"error": "Choose one of the marked files."}
        correct = selected["file"] in task["acceptable"]
        chosen_label = selected["file"] + "-file"
        answer_label = task["solution"] + "-file"
        chosen_reason = selected["status"] + " file; " + str(selected["enemy_pawns"]) + " enemy pawn(s) remain"

    progress = _read_progress(data_path)
    rec = progress["tasks"].setdefault(task_id, {"seen": 1, "attempts": 0, "mastered": False})
    rec["attempts"] = int(rec.get("attempts", 0)) + 1
    if correct:
        rec["mastered"] = True
    _write_progress(data_path, progress)
    return {
        "correct": bool(correct), "selected": chosen_label, "answer": answer_label,
        "answer_to": task.get("solution_square"),
        "chosen_reason": chosen_reason, "explanation": task["explanation"],
        "plan": task["plan"], "principle": task["principle"],
        "stats": stats(data_path),
    }
