from . import g2048, chess_engine, memory, quiz, word

MODULES = {
    "quiz": quiz,
    "memory": memory,
    "2048": g2048,
    "chess": chess_engine,
    "word": word,
}

DIFFICULTY_LIMITS = {1: 1, 2: 2, 3: 3}


def module_for(slug):
    return MODULES.get(slug)


def start(session, category=None):
    mod = MODULES[session.game_slug]
    return mod.start(session, category=category)


def event(session, data):
    mod = MODULES[session.game_slug]
    return mod.event(session, data)


def finish(session, data):
    mod = MODULES[session.game_slug]
    return mod.finish(session, data)
