import copy
from datetime import datetime

from ..models import utcnow
from .rng import shuffled

GRIDS = {1: (4, 3), 2: (4, 4), 3: (5, 4)}


def _deck(pairs, seed):
    cards = []
    for k in range(pairs):
        cards.extend([k, k])
    return shuffled(cards, seed)


def start(session, category=None):
    cols, rows = GRIDS.get(session.difficulty, (4, 4))
    pairs = cols * rows // 2
    deck = _deck(pairs, session.seed)
    session.state = {
        "deck": deck,
        "cols": cols,
        "rows": rows,
        "matched": [],
        "open": [],
        "moves": 0,
        "pairs": pairs,
    }
    return {"cols": cols, "rows": rows, "pairs": pairs, "count": len(deck)}


def event(session, data):
    st = copy.deepcopy(session.state)
    deck = st["deck"]
    try:
        index = int(data.get("index"))
    except (TypeError, ValueError):
        raise ValueError("bad_index")
    if index < 0 or index >= len(deck):
        raise ValueError("bad_index")
    if index in st["matched"] or index in st["open"]:
        raise ValueError("bad_index")

    st["open"] = list(st["open"]) + [index]
    result = {"index": index, "value": deck[index], "match": None, "moves": st["moves"]}
    if len(st["open"]) == 2:
        a, b = st["open"]
        st["moves"] = int(st["moves"]) + 1
        result["moves"] = st["moves"]
        if deck[a] == deck[b]:
            st["matched"] = list(st["matched"]) + [a, b]
            st["open"] = []
            result["match"] = True
        else:
            st["open"] = []
            result["match"] = False
        result["matched"] = len(st["matched"])
        result["done"] = len(st["matched"]) >= len(deck)
    else:
        result["matched"] = len(st["matched"])
        result["done"] = False
    session.state = st
    return result


def finish(session, data):
    st = copy.deepcopy(session.state or {})
    deck = st.get("deck", [])
    matched = len(st.get("matched", []))
    moves = int(st.get("moves", 0))
    if not deck or matched < len(deck):
        return {"score": 0, "result": "loss", "payload": {"matched": matched}}
    elapsed = 0
    if session.started_at:
        elapsed = max(0, int((utcnow() - session.started_at).total_seconds()))
    if elapsed > 3600:
        raise ValueError("too_slow")
    raw = matched * 100 - moves * 5
    return {
        "score": max(10, round(raw / 4)),
        "result": "win",
        "payload": {"moves": moves, "seconds": elapsed, "pairs": len(deck) // 2},
    }
