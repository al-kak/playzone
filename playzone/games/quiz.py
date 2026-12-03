import copy
import math
import secrets
import time

from ..models import QuizQuestion
from .rng import shuffled

SECS = {1: 20, 2: 15, 3: 10}
COUNT = 8


def _pool(locale, difficulty):
    rows = QuizQuestion.query.filter_by(locale=locale, active=True).all()
    if not rows:
        rows = QuizQuestion.query.filter_by(locale="en", active=True).all()
    exact = [q for q in rows if q.difficulty == difficulty]
    if len(exact) >= COUNT:
        return exact
    return rows


def start(session, category=None):
    pool = _pool(session.state.get("locale", "en") if session.state else "en", session.difficulty)
    if not pool:
        raise ValueError("no_questions")
    seed = session.seed or secrets.randbelow(2**31)
    picked = shuffled(pool, seed)[:COUNT]
    limit = SECS.get(session.difficulty, 15)
    session.state = {
        "qids": [q.id for q in picked],
        "idx": 0,
        "answers": [],
        "score": 0,
        "secs": limit,
        "q_started": time.time(),
        "ready_idx": -1,
    }
    return {
        "questions": [
            {"id": q.id, "prompt": q.prompt, "options": q.options, "category": q.category}
            for q in picked
        ],
        "seconds": limit,
    }


def event(session, data):
    st = copy.deepcopy(session.state)
    idx = st["idx"]
    if data.get("ready"):
        # The client signals that a question is now on screen. This starts the
        # server-side clock after the feedback delay, and is accepted once per
        # question so it cannot be used to extend the timer.
        if st.get("ready_idx") != idx:
            st["q_started"] = time.time()
            st["ready_idx"] = idx
            session.state = st
        return {"ready": True, "index": idx}
    questions = {q.id: q for q in QuizQuestion.query.filter(QuizQuestion.id.in_(st["qids"])).all()}
    if idx >= len(st["qids"]):
        raise ValueError("quiz_complete")
    question = questions.get(st["qids"][idx])
    if question is None:
        raise ValueError("question_missing")
    try:
        choice = int(data.get("choice"))
    except (TypeError, ValueError):
        raise ValueError("bad_choice")
    timed_out_choice = choice == -1 and bool(data.get("timeout"))
    if not timed_out_choice and (choice < 0 or choice >= len(question.options)):
        raise ValueError("bad_choice")

    elapsed = max(0.0, time.time() - float(st.get("q_started", time.time())))
    timed_out = elapsed > st["secs"] + 1.5
    correct = (not timed_out) and choice == question.answer
    gained = 0
    if correct:
        gained = 10 + max(0, st["secs"] - int(elapsed))

    st["answers"].append(
        {
            "qid": question.id,
            "choice": choice,
            "correct": correct,
            "ms": int(elapsed * 1000),
        }
    )
    st["score"] = int(st.get("score", 0)) + gained
    st["idx"] = idx + 1
    st["q_started"] = time.time()
    session.state = st
    return {
        "correct": correct,
        "answer": question.answer,
        "explanation": question.explanation,
        "gained": gained,
        "score": st["score"],
        "index": st["idx"],
        "done": st["idx"] >= len(st["qids"]),
        "timed_out": timed_out,
    }


def finish(session, data):
    st = copy.deepcopy(session.state or {})
    total = len(st.get("qids", []))
    correct = sum(1 for a in st.get("answers", []) if a["correct"])
    score = int(st.get("score", 0))
    answered_all = len(st.get("answers", [])) >= total and total > 0
    win = answered_all and correct >= math.ceil(total / 2)
    return {
        "score": score,
        "result": "win" if win else "loss",
        "payload": {"correct": correct, "total": total, "answered": len(st.get("answers", []))},
    }
