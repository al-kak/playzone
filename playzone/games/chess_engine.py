import copy
import random

import chess

from ..models import utcnow

VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

MAX_NODES = 60000


def new_board():
    return chess.Board()


def _center_bonus(square):
    file = chess.square_file(square)
    rank = chess.square_rank(square)
    return 3 - (abs(3.5 - file) + abs(3.5 - rank)) / 2


def evaluate(board):
    """Static evaluation in centipawns from White's point of view."""
    score = 0
    for square, piece in board.piece_map().items():
        value = VALUES[piece.piece_type]
        if piece.piece_type in (chess.KNIGHT, chess.BISHOP, chess.QUEEN):
            value += int(_center_bonus(square) * 12)
        elif piece.piece_type == chess.PAWN:
            value += (6 - chess.square_rank(square)) * 4 if piece.color == chess.WHITE else chess.square_rank(square) * 4
        score += value if piece.color == chess.WHITE else -value
    return score


def _ordered(board):
    def key(move):
        if board.is_capture(move):
            return 0
        if move.promotion:
            return 1
        return 2

    return sorted(board.legal_moves, key=key)


class _Budget:
    def __init__(self, limit=MAX_NODES):
        self.limit = limit
        self.nodes = 0

    def spend(self):
        self.nodes += 1
        return self.nodes < self.limit


def _negamax(board, depth, alpha, beta, budget):
    if not budget.spend():
        return 0
    if board.is_checkmate():
        return -100000 + (10 - depth)
    if board.is_stalemate() or board.is_insufficient_material():
        return 0
    if depth <= 0:
        return evaluate(board) if board.turn == chess.WHITE else -evaluate(board)

    best = -10**9
    for move in _ordered(board):
        board.push(move)
        score = -_negamax(board, depth - 1, -beta, -alpha, budget)
        board.pop()
        if score > best:
            best = score
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break
    return best


def ai_move(board, difficulty=1):
    depth = {1: 1, 2: 2, 3: 3}.get(difficulty, 1)
    budget = _Budget()
    best_score = -10**9
    best = []
    for move in _ordered(board):
        board.push(move)
        score = -_negamax(board, depth - 1, -10**9, 10**9, budget)
        board.pop()
        score += random.random() * 3
        if score > best_score + 0.01:
            best_score = score
            best = [move]
        elif abs(score - best_score) <= 0.01:
            best.append(move)
    if not best:
        return None
    return random.choice(best)


def status(board, player_color="w"):
    if board.is_checkmate():
        winner = "b" if board.turn == chess.WHITE else "w"
        return {
            "over": True,
            "result": "win" if winner == player_color else "loss",
            "reason": "checkmate",
            "winner": winner,
            "check": True,
        }
    if board.is_stalemate():
        return {"over": True, "result": "draw", "reason": "stalemate", "winner": None, "check": False}
    if board.is_insufficient_material():
        return {"over": True, "result": "draw", "reason": "insufficient", "winner": None, "check": False}
    if board.is_seventyfive_moves() or board.is_fivefold_repetition():
        return {"over": True, "result": "draw", "reason": "repetition", "winner": None, "check": False}
    return {
        "over": False,
        "result": None,
        "reason": "check" if board.is_check() else "ok",
        "winner": None,
        "check": board.is_check(),
    }


def _state(session):
    st = copy.deepcopy(session.state or {})
    st.setdefault("fen", chess.STARTING_FEN)
    st.setdefault("moves", [])
    st.setdefault("san", [])
    st.setdefault("player_color", "w")
    return st


def start(session, category=None):
    board = chess.Board()
    session.state = {
        "fen": board.fen(),
        "moves": [],
        "san": [],
        "player_color": "w",
    }
    return {
        "fen": board.fen(),
        "mode": session.mode,
        "player_color": "w",
        "turn": "w",
        "status": status(board),
    }


def event(session, data):
    st = _state(session)
    board = chess.Board(st["fen"])
    if board.is_game_over():
        raise ValueError("game_over")

    origin = str(data.get("from", ""))
    target = str(data.get("to", ""))
    promotion = str(data.get("promotion", "q") or "q").lower()
    if promotion not in ("q", "r", "b", "n"):
        raise ValueError("bad_promotion")
    uci = origin + target + (promotion if _is_promotion(board, origin, target) else "")
    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        raise ValueError("bad_move")
    if move not in board.legal_moves:
        raise ValueError("illegal_move")

    san = board.san(move)
    board.push(move)
    st["moves"].append(move.uci())
    st["san"].append(san)
    last = move.uci()
    ai_uci = None

    if session.mode == "cpu" and not board.is_game_over() and board.turn == chess.BLACK:
        reply = ai_move(board, session.difficulty)
        if reply is not None:
            ai_uci = reply.uci()
            st["moves"].append(ai_uci)
            st["san"].append(board.san(reply))
            board.push(reply)

    st["fen"] = board.fen()
    session.state = st
    return {
        "fen": st["fen"],
        "last": last,
        "ai": ai_uci,
        "turn": "w" if board.turn == chess.WHITE else "b",
        "status": status(board, st["player_color"]),
        "pgn": " ".join(st["san"]),
        "check": board.is_check(),
    }


def _is_promotion(board, origin, target):
    try:
        piece = board.piece_at(chess.parse_square(origin))
        target_rank = chess.square_rank(chess.parse_square(target))
    except (ValueError, AttributeError):
        return False
    return bool(
        piece
        and piece.piece_type == chess.PAWN
        and target_rank in (0, 7)
    )


def finish(session, data):
    st = _state(session)
    board = chess.Board(st["fen"])
    outcome = status(board, st["player_color"])
    if session.mode == "local":
        return {
            "score": 0,
            "result": "draw",
            "payload": {
                "practice": True,
                "reason": outcome["reason"],
                "winner": outcome.get("winner"),
                "moves": len(st["moves"]),
                "pgn": " ".join(st["san"]),
            },
        }
    if not outcome["over"]:
        return {"score": 0, "result": "loss", "payload": {"reason": "abandoned", "moves": len(st["moves"])}}
    if outcome["result"] == "win":
        score = 50 if session.mode == "cpu" else 20
    elif outcome["result"] == "draw":
        score = 10
    else:
        score = 5
    return {
        "score": score,
        "result": outcome["result"],
        "payload": {"reason": outcome["reason"], "moves": len(st["moves"]), "pgn": " ".join(st["san"])},
    }
