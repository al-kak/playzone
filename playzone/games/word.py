import copy
import re
import unicodedata

from .rng import shuffled

MAX_WRONG = 6

WORDS = {
    "en": {
        "animals": ["ELEPHANT", "GIRAFFE", "DOLPHIN", "PENGUIN", "KANGAROO", "TIGER", "MONKEY", "RABBIT"],
        "food": ["PIZZA", "BANANA", "CHOCOLATE", "TOMATO", "CHEESE", "PASTA", "ORANGE", "BURGER"],
        "tech": ["KEYBOARD", "INTERNET", "COMPUTER", "BROWSER", "SCREEN", "PYTHON", "MONITOR", "NETWORK"],
    },
    "fr": {
        "animals": ["ELEPHANT", "GIRAFE", "DAUPHIN", "PINGOUIN", "KANGOUROU", "TIGRE", "SINGE", "LAPIN"],
        "food": ["FROMAGE", "BANANE", "CHOCOLAT", "TOMATE", "BAGUETTE", "POMME", "ORANGE", "BURGER"],
        "tech": ["CLAVIER", "INTERNET", "ORDINATEUR", "NAVIGATEUR", "ECRAN", "PYTHON", "MONITEUR", "RESEAU"],
    },
    "ar": {
        "animals": ["فيل", "زرافة", "دلفين", "بطريق", "حصان", "ثعلب", "قرد", "أرنب"],
        "food": ["تفاح", "موز", "جبن", "طماطم", "شوكولاتة", "خبز", "برتقال", "همبرغر"],
        "tech": ["حاسوب", "شاشة", "انترنت", "لوحة", "برنامج", "هاتف", "شبكة", "طابعة"],
    },
}

ARABIC_ALPHABET = "ابتثجحخدذرزسشصضطظعغفقكلمنهوية"
ARABIC_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
ARABIC_DIACRITICS = re.compile(r"[\u0640\u064b-\u0652]")


def normalize(value, locale):
    value = (value or "").strip()
    if locale == "ar":
        return ARABIC_DIACRITICS.sub("", value).translate(ARABIC_MAP)
    value = unicodedata.normalize("NFD", value)
    return "".join(c for c in value if not unicodedata.combining(c)).upper()


def alphabet(locale):
    if locale == "ar":
        return ARABIC_ALPHABET
    return "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def start(session, category=None):
    locale = (session.state or {}).get("locale", "en")
    bank = WORDS.get(locale, WORDS["en"])
    cat = category if category in bank else "animals"
    words = bank[cat]
    word = shuffled(words, session.seed or 0)[0]
    session.state = {
        "locale": locale,
        "word": word,
        "category": cat,
        "guessed": [],
        "wrong": 0,
        "done": False,
        "won": False,
    }
    return {
        "category": cat,
        "length": len(word),
        "categories": list(bank),
        "max_wrong": MAX_WRONG,
        "display": [None] * len(word),
    }


def event(session, data):
    st = copy.deepcopy(session.state)
    if st.get("done"):
        raise ValueError("round_finished")
    locale = st["locale"]
    letter = normalize(data.get("letter"), locale)
    if len(letter) != 1 or letter not in alphabet(locale):
        raise ValueError("bad_letter")
    if letter in st["guessed"]:
        raise ValueError("already_guessed")
    target = normalize(st["word"], locale)
    st["guessed"].append(letter)
    hit = letter in target
    if not hit:
        st["wrong"] += 1
    solved = all(ch in st["guessed"] for ch in set(target))
    if solved:
        st["done"] = True
        st["won"] = True
    elif st["wrong"] >= MAX_WRONG:
        st["done"] = True
        st["won"] = False
    session.state = st
    guessed_set = set(st["guessed"])
    display = [ch if normalize(ch, locale) in guessed_set else None for ch in st["word"]]
    return {
        "hit": hit,
        "wrong": st["wrong"],
        "done": st["done"],
        "won": st["won"],
        "word": st["word"] if st["done"] else None,
        "guessed": st["guessed"],
        "display": display,
    }


def finish(session, data):
    st = copy.deepcopy(session.state or {})
    if not st.get("won"):
        return {"score": 0, "result": "loss", "payload": {"word": st.get("word")}}
    score = 20 + 10 * (MAX_WRONG - int(st.get("wrong", 0)))
    return {"score": score, "result": "win", "payload": {"word": st.get("word")}}
