"""Idempotent seed data: games, achievements, challenges, quiz bank, admin."""

from .extensions import db
from .models import Achievement, Challenge, Game, QuizQuestion, User
from .security import hash_password

GAMES = [
    ("quiz", "edu", 1, 5, 0),
    ("memory", "memory", 1, 4, 1),
    ("2048", "puzzle", 2, 8, 2),
    ("chess", "strategy", 3, 15, 3),
    ("word", "word", 1, 5, 4),
]

ACHIEVEMENTS = [
    ("a1", "games", 1, 20, "medal", 1),
    ("a2", "games", 5, 50, "medal", 2),
    ("a3", "points", 500, 100, "star", 3),
    ("a4", "favorites", 3, 30, "star", 4),
    ("a5", "wins", 3, 75, "medal", 5),
    ("a6", "distinct_games", 5, 60, "star", 6),
    ("a7", "wins", 1, 25, "medal", 7),
    ("a8", "games", 25, 150, "medal", 8),
    ("a9", "points", 2000, 200, "star", 9),
    ("a10", "level", 5, 100, "star", 10),
    ("a11", "quiz_wins", 5, 80, "medal", 11),
    ("a12", "word_wins", 5, 80, "medal", 12),
    ("a13", "chess_wins", 1, 60, "medal", 13),
    ("a14", "daily_done", 10, 120, "star", 14),
]

CHALLENGES = [
    ("c1", "daily", "games", 3, 100, None, 1),
    ("c2", "daily", "wins", 1, 150, None, 2),
    ("c3", "daily", "points", 100, 50, None, 3),
    ("c4", "daily", "word_wins", 1, 60, "word", 4),
    ("w1", "weekly", "games", 10, 250, None, 5),
    ("w2", "weekly", "wins", 5, 300, None, 6),
    ("w3", "weekly", "points", 500, 200, None, 7),
    ("w4", "weekly", "distinct_games", 5, 150, None, 8),
]

QUIZ = [
    {
        "cat": "math", "diff": 1, "answer": 1,
        "q": {"en": "What is 2 + 2 × 3?", "fr": "Combien font 2 + 2 × 3 ?", "ar": "ما ناتج 2 + 2 × 3؟"},
        "o": ["6", "8", "10", "12"],
        "e": {"en": "Multiplication comes before addition: 2 + 6 = 8.", "fr": "La multiplication passe avant l'addition : 2 + 6 = 8.", "ar": "الضرب قبل الجمع: 2 + 6 = 8."},
    },
    {
        "cat": "geography", "diff": 1, "answer": 0,
        "q": {"en": "What is the capital of France?", "fr": "Quelle est la capitale de la France ?", "ar": "ما عاصمة فرنسا؟"},
        "o": {"en": ["Paris", "Rome", "Madrid", "Berlin"], "fr": ["Paris", "Rome", "Madrid", "Berlin"], "ar": ["باريس", "روما", "مدريد", "برلين"]},
        "e": {"en": "Paris has been the French capital since 987.", "fr": "Paris est la capitale de la France depuis 987.", "ar": "باريس هي عاصمة فرنسا منذ عام 987."},
    },
    {
        "cat": "science", "diff": 1, "answer": 1,
        "q": {"en": "Which planet is called the Red Planet?", "fr": "Quelle planète est appelée la planète rouge ?", "ar": "أي كوكب يُعرف بالكوكب الأحمر؟"},
        "o": {"en": ["Venus", "Mars", "Jupiter", "Saturn"], "fr": ["Vénus", "Mars", "Jupiter", "Saturne"], "ar": ["الزهرة", "المريخ", "المشتري", "زحل"]},
        "e": {"en": "Iron oxide gives Mars its reddish colour.", "fr": "L'oxyde de fer donne sa couleur rouge à Mars.", "ar": "أكسيد الحديد يمنح المريخ لونه الأحمر."},
    },
    {
        "cat": "geography", "diff": 1, "answer": 2,
        "q": {"en": "Which is the largest ocean?", "fr": "Quel est le plus grand océan ?", "ar": "ما أكبر محيط في العالم؟"},
        "o": {"en": ["Atlantic", "Indian", "Pacific", "Arctic"], "fr": ["Atlantique", "Indien", "Pacifique", "Arctique"], "ar": ["الأطلسي", "الهندي", "الهادئ", "المتجمد الشمالي"]},
        "e": {"en": "The Pacific covers about a third of the planet.", "fr": "Le Pacifique couvre environ un tiers de la planète.", "ar": "المحيط الهادئ يغطي نحو ثلث الكوكب."},
    },
    {
        "cat": "geography", "diff": 1, "answer": 2,
        "q": {"en": "How many continents are there?", "fr": "Combien y a-t-il de continents ?", "ar": "كم عدد القارات؟"},
        "o": ["5", "6", "7", "8"],
        "e": {"en": "Africa, Antarctica, Asia, Europe, North America, Oceania, South America.", "fr": "Afrique, Antarctique, Asie, Europe, Amérique du Nord, Océanie, Amérique du Sud.", "ar": "إفريقيا وأنتاركتيكا وآسيا وأوروبا وأمريكا الشمالية وأوقيانوسيا وأمريكا الجنوبية."},
    },
    {
        "cat": "science", "diff": 1, "answer": 1,
        "q": {"en": "What is the chemical formula of water?", "fr": "Quelle est la formule chimique de l'eau ?", "ar": "ما الصيغة الكيميائية للماء؟"},
        "o": ["CO2", "H2O", "O2", "NaCl"],
        "e": {"en": "Two hydrogen atoms bond with one oxygen atom.", "fr": "Deux atomes d'hydrogène se lient à un atome d'oxygène.", "ar": "ذرتا هيدروجين ترتبطان بذرة أكسجين واحدة."},
    },
    {
        "cat": "history", "diff": 1, "answer": 1,
        "q": {"en": "Who painted the Mona Lisa?", "fr": "Qui a peint la Joconde ?", "ar": "من رسم لوحة الموناليزا؟"},
        "o": {"en": ["Van Gogh", "Da Vinci", "Picasso", "Monet"], "fr": ["Van Gogh", "De Vinci", "Picasso", "Monet"], "ar": ["فان جوخ", "دا فينشي", "بيكاسو", "مونيه"]},
        "e": {"en": "Leonardo da Vinci painted it around 1503.", "fr": "Léonard de Vinci l'a peinte vers 1503.", "ar": "رسمها ليوناردو دا فينشي حوالي عام 1503."},
    },
    {
        "cat": "math", "diff": 1, "answer": 2,
        "q": {"en": "What is the square root of 144?", "fr": "Quelle est la racine carrée de 144 ?", "ar": "ما الجذر التربيعي للعدد 144؟"},
        "o": ["10", "11", "12", "14"],
        "e": {"en": "12 × 12 = 144.", "fr": "12 × 12 = 144.", "ar": "12 × 12 = 144."},
    },
    {
        "cat": "science", "diff": 2, "answer": 1,
        "q": {"en": "Which is the largest planet in the solar system?", "fr": "Quelle est la plus grande planète du système solaire ?", "ar": "ما أكبر كوكب في المجموعة الشمسية؟"},
        "o": {"en": ["Earth", "Jupiter", "Neptune", "Mars"], "fr": ["Terre", "Jupiter", "Neptune", "Mars"], "ar": ["الأرض", "المشتري", "نبتون", "المريخ"]},
        "e": {"en": "Jupiter is more massive than all other planets combined.", "fr": "Jupiter est plus massive que toutes les autres planètes réunies.", "ar": "المشتري أضخم من كل الكواكب الأخرى مجتمعة."},
    },
    {
        "cat": "science", "diff": 2, "answer": 1,
        "q": {"en": "What is the chemical symbol for gold?", "fr": "Quel est le symbole chimique de l'or ?", "ar": "ما الرمز الكيميائي للذهب؟"},
        "o": ["Ag", "Au", "Gd", "Go"],
        "e": {"en": "Au comes from the Latin word aurum.", "fr": "Au vient du latin aurum.", "ar": "Au مشتق من الكلمة اللاتينية aurum."},
    },
    {
        "cat": "history", "diff": 2, "answer": 0,
        "q": {"en": "Who wrote Hamlet?", "fr": "Qui a écrit Hamlet ?", "ar": "من كتب مسرحية هاملت؟"},
        "o": {"en": ["Shakespeare", "Dickens", "Hugo", "Tolstoy"], "fr": ["Shakespeare", "Dickens", "Hugo", "Tolstoï"], "ar": ["شكسبير", "ديكنز", "هوجو", "تولستوي"]},
        "e": {"en": "William Shakespeare wrote it around 1600.", "fr": "William Shakespeare l'a écrite vers 1600.", "ar": "كتبها وليام شكسبير حوالي عام 1600."},
    },
    {
        "cat": "sport", "diff": 2, "answer": 2,
        "q": {"en": "How many players from one football team are on the pitch?", "fr": "Combien de joueurs d'une équipe de football sont sur le terrain ?", "ar": "كم عدد لاعبي فريق كرة القدم على الملعب؟"},
        "o": ["9", "10", "11", "12"],
        "e": {"en": "Eleven players, including the goalkeeper.", "fr": "Onze joueurs, gardien compris.", "ar": "أحد عشر لاعباً بما فيهم حارس المرمى."},
    },
    {
        "cat": "math", "diff": 2, "answer": 1,
        "q": {"en": "What is 5 in binary?", "fr": "Comment s'écrit 5 en binaire ?", "ar": "كيف يُكتب العدد 5 بالنظام الثنائي؟"},
        "o": ["100", "101", "110", "111"],
        "e": {"en": "4 + 1 = 101 in binary.", "fr": "4 + 1 = 101 en binaire.", "ar": "4 + 1 = 101 في النظام الثنائي."},
    },
    {
        "cat": "geography", "diff": 2, "answer": 2,
        "q": {"en": "What is the currency of Japan?", "fr": "Quelle est la monnaie du Japon ?", "ar": "ما عملة اليابان؟"},
        "o": {"en": ["Yuan", "Won", "Yen", "Baht"], "fr": ["Yuan", "Won", "Yen", "Baht"], "ar": ["اليوان", "الوون", "الين", "البات"]},
        "e": {"en": "The yen is Japan's official currency.", "fr": "Le yen est la monnaie officielle du Japon.", "ar": "الين هو العملة الرسمية لليابان."},
    },
    {
        "cat": "math", "diff": 2, "answer": 2,
        "q": {"en": "What is 15% of 200?", "fr": "Combien font 15 % de 200 ?", "ar": "كم يساوي 15% من 200؟"},
        "o": ["15", "25", "30", "45"],
        "e": {"en": "200 × 0.15 = 30.", "fr": "200 × 0,15 = 30.", "ar": "200 × 0.15 = 30."},
    },
    {
        "cat": "science", "diff": 3, "answer": 1,
        "q": {"en": "What is the largest organ of the human body?", "fr": "Quel est le plus grand organe du corps humain ?", "ar": "ما أكبر عضو في جسم الإنسان؟"},
        "o": {"en": ["Liver", "Skin", "Lungs", "Heart"], "fr": ["Foie", "Peau", "Poumons", "Cœur"], "ar": ["الكبد", "الجلد", "الرئتان", "القلب"]},
        "e": {"en": "The skin is the body's largest organ.", "fr": "La peau est le plus grand organe du corps.", "ar": "الجلد هو أكبر عضو في الجسم."},
    },
    {
        "cat": "history", "diff": 3, "answer": 2,
        "q": {"en": "In which year did World War II end?", "fr": "En quelle année la Seconde Guerre mondiale a-t-elle pris fin ?", "ar": "في أي عام انتهت الحرب العالمية الثانية؟"},
        "o": ["1918", "1939", "1945", "1950"],
        "e": {"en": "It ended in 1945.", "fr": "Elle s'est terminée en 1945.", "ar": "انتهت عام 1945."},
    },
    {
        "cat": "science", "diff": 3, "answer": 2,
        "q": {"en": "What is the approximate speed of light?", "fr": "Quelle est la vitesse approximative de la lumière ?", "ar": "ما السرعة التقريبية للضوء؟"},
        "o": {"en": ["300 km/s", "3,000 km/s", "300,000 km/s", "3,000,000 km/s"], "fr": ["300 km/s", "3 000 km/s", "300 000 km/s", "3 000 000 km/s"], "ar": ["300 كم/ث", "3,000 كم/ث", "300,000 كم/ث", "3,000,000 كم/ث"]},
        "e": {"en": "Light travels at about 299,792 km/s in a vacuum.", "fr": "La lumière se déplace à environ 299 792 km/s dans le vide.", "ar": "ينتقل الضوء بسرعة نحو 299,792 كم/ث في الفراغ."},
    },
]


def _upsert_game(slug, category, difficulty, time_min, sort):
    game = db.session.get(Game, slug)
    if game is None:
        game = Game(slug=slug)
        db.session.add(game)
    game.category = category
    game.difficulty = difficulty
    game.time_min = time_min
    game.sort = sort
    game.enabled = True


def seed_all():
    for row in GAMES:
        _upsert_game(*row)

    for slug, metric, goal, points, icon, sort in ACHIEVEMENTS:
        ach = db.session.get(Achievement, slug)
        if ach is None:
            ach = Achievement(slug=slug)
            db.session.add(ach)
        ach.metric, ach.goal, ach.points, ach.icon, ach.sort = metric, goal, points, icon, sort

    for slug, period, metric, goal, reward, game_slug, sort in CHALLENGES:
        ch = db.session.get(Challenge, slug)
        if ch is None:
            ch = Challenge(slug=slug)
            db.session.add(ch)
        ch.period, ch.metric, ch.goal = period, metric, goal
        ch.reward, ch.game_slug, ch.sort = reward, game_slug, sort

    if QuizQuestion.query.count() == 0:
        for item in QUIZ:
            for locale in ("en", "fr", "ar"):
                options = item["o"]
                if isinstance(options, dict):
                    options = options[locale]
                db.session.add(
                    QuizQuestion(
                        locale=locale,
                        category=item["cat"],
                        difficulty=item["diff"],
                        prompt=item["q"][locale],
                        options=options,
                        answer=item["answer"],
                        explanation=item["e"][locale],
                    )
                )

    db.session.commit()


def ensure_admin(app):
    email = (app.config.get("ADMIN_EMAIL") or "").strip().lower()
    password = app.config.get("ADMIN_PASSWORD")
    if not email or not password:
        return None
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(
            email=email,
            username="admin",
            password_hash=hash_password(password),
            role="admin",
            email_verified=True,
        )
        db.session.add(user)
    else:
        user.role = "admin"
        user.status = "active"
    db.session.commit()
    return user
