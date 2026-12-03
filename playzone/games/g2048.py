from .rng import mulberry32

SIZE = 4
MAX_MOVES = 20000


def _spawn(board, rand):
    empty = [(r, c) for r in range(SIZE) for c in range(SIZE) if not board[r][c]]
    if not empty:
        return None
    idx = int(rand() * len(empty))
    r, c = empty[idx]
    board[r][c] = 2 if rand() < 0.9 else 4
    return (r, c)


def _slide(board, move):
    """move: 0 left, 1 up, 2 right, 3 down. Returns (moved, gained)."""
    gained = 0
    moved = False

    def line(index):
        if move == 0:
            return [(index, i) for i in range(SIZE)]
        if move == 2:
            return [(index, SIZE - 1 - i) for i in range(SIZE)]
        if move == 1:
            return [(i, index) for i in range(SIZE)]
        return [(SIZE - 1 - i, index) for i in range(SIZE)]

    for index in range(SIZE):
        cells = line(index)
        values = [board[r][c] for r, c in cells if board[r][c]]
        merged = []
        i = 0
        while i < len(values):
            if i + 1 < len(values) and values[i] == values[i + 1]:
                merged.append(values[i] * 2)
                gained += values[i] * 2
                i += 2
            else:
                merged.append(values[i])
                i += 1
        merged += [0] * (SIZE - len(merged))
        for (r, c), value in zip(cells, merged):
            if board[r][c] != value:
                moved = True
                board[r][c] = value
    return moved, gained


def start(session, category=None):
    return {"seed": session.seed, "size": SIZE}


def event(session, data):
    raise ValueError("use_finish")


def finish(session, data):
    moves = data.get("moves")
    if not isinstance(moves, list) or not moves:
        raise ValueError("no_moves")
    if len(moves) > MAX_MOVES:
        raise ValueError("too_many_moves")
    try:
        moves = [int(m) for m in moves]
    except (TypeError, ValueError):
        raise ValueError("bad_moves")
    if any(m < 0 or m > 3 for m in moves):
        raise ValueError("bad_moves")

    rand = mulberry32(session.seed)
    board = [[0] * SIZE for _ in range(SIZE)]
    _spawn(board, rand)
    _spawn(board, rand)
    score = 0
    reached = False
    for m in moves:
        moved, gained = _slide(board, m)
        if not moved:
            raise ValueError("illegal_move")
        score += gained
        _spawn(board, rand)
        if any(2048 in row for row in board):
            reached = True
    return {
        "score": score,
        "result": "win" if reached else "loss",
        "payload": {"reached2048": reached, "moves": len(moves), "board": board},
    }
