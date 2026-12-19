"""What narrate.py needs to know per language (2026-12-19). English is read by IndexTTS-2.5 (narrate.py's own settings);
French, Spanish, Italian and Russian by Chatterbox Multilingual (Resemble AI, MIT licence, 23 languages, emotion
"exaggeration" dial), installed in C:/Users/arkvi/AI/chatterbox/.venv. Latvian has no good open model yet that may be
used commercially (OmniVoice speaks it but its weights are non-commercial), so Latvian pages keep the device voice.

The storyteller's voice per language (2026-12-19 tests, Whisper heard every word): French, Spanish and Italian clone a
native speaker (voice_<lang>.wav, ten seconds made with Kokoro's ff_siwis / ef_dora / if_sara voices, Apache-2.0),
because the English reference made the French sound English. Russian clones the English narrator (voice.wav,
af_heart): it reads Russian cleanly and stays the same woman's voice (Chatterbox's own voice came out low and male).

Per language:
  voice      the reference clip in tools/narrate/
  stand_in   the stand-in name recorded in every page and cut out later (short, not a word in that language)
  lines      the reader's own lines, the same words as tools/i18n/ui_<lang>.json shows on screen
  carrier    a sentence with the name twice: once with words after it (clip m) and once at the very end (clip f)
  moods      [(mood, regex on the lower-cased sentence)], first match wins (stems, no word boundaries)
"""

ENGINE = {"en": "indextts", "fr": "chatterbox", "es": "chatterbox", "it": "chatterbox", "ru": "chatterbox"}

# Chatterbox: (exaggeration, cfg_weight, temperature). Higher exaggeration = more feeling and faster speech, so a
# lower cfg_weight slows it back down (Resemble's advice).
CBX_MOODS = {
    "warm": (0.5, 0.4, 0.7),
    "excited": (0.75, 0.35, 0.8),
    "surprised": (0.7, 0.35, 0.8),
    "curious": (0.55, 0.4, 0.75),
    "scared": (0.65, 0.4, 0.75),
    "sad": (0.45, 0.4, 0.7),
    "cross": (0.7, 0.35, 0.8),
    "sleepy": (0.35, 0.45, 0.65),
    "joyful": (0.8, 0.3, 0.8),
}

LANGS = {
    "fr": {
        "voice": "voice_fr.wav",
        "stand_in": "Kit",
        "lines": {
            "belongs": "Ce livre appartient à {name}.",
            "dedication": "Pour {name}, le héros de cette histoire, avec tout notre amour.",
            "dedication_generic": "Pour notre petit héros, avec tout notre amour.",
            "end": "Fin.",
            "goodnight": "Bonne nuit, {name}. Dors bien, petit héros.",
        },
        "carrier": "Ce jour-là, {n} a souri, et tout le monde a applaudi {n}.",
        "moods": [
            ("scared", r"peur|effray|trembl|frisson|loup|sombre|cach[ae]"),
            ("sad", r"triste|pleur|larme|tout seul|toute seule|perdu|désolé|sanglot"),
            ("cross", r"colère|fâch|grogn|rugi|troll|tapa du pied|hurl|ronchon"),
            ("sleepy", r"dort|dorm|sommeil|endormi|câlin|bonne nuit|bâill|chuchot|doucement|rêv|sieste|silence"),
            ("joyful", r"\brit\b|rire|rirent|gloussa|hourra|dans[ae]|fête|meilleurs amis|heureu|joie|on a réussi"),
        ],
    },
    "es": {
        "voice": "voice_es.wav",
        "stand_in": "Kit",
        "lines": {
            "belongs": "Este libro pertenece a {name}.",
            "dedication": "Para {name}, protagonista de este cuento, con todo nuestro amor.",
            "dedication_generic": "Para nuestro pequeño héroe, con todo nuestro amor.",
            "end": "Fin.",
            "goodnight": "Buenas noches, {name}. Dulces sueños, pequeño héroe.",
        },
        "carrier": "Ese día, {n} sonrió, y todos aplaudieron a {n}.",
        "moods": [
            ("scared", r"miedo|asust|tembl|escalofr|lobo|oscur|escond"),
            ("sad", r"triste|llor|lágrima|solito|solita|perdid|lo siento|sollo"),
            ("cross", r"enfad|enoj|gruñ|rugi|trol|pisote|grit"),
            ("sleepy", r"duerm|dorm|sueño|abraz|buenas noches|bostez|susurr|suavemente|soñ|siesta|silencio"),
            ("joyful", r"\brió|\breí|risa|carcaj|hurra|bail|fiesta|mejores amigos|feliz|alegr|lo logramos"),
        ],
    },
    "it": {
        "voice": "voice_it.wav",
        "stand_in": "Kit",
        "lines": {
            "belongs": "Questo libro appartiene a {name}.",
            "dedication": "Per {name}, l’eroe di questa storia, con tutto il nostro amore.",
            "dedication_generic": "Per il nostro piccolo eroe, con tutto il nostro amore.",
            "end": "Fine.",
            "goodnight": "Buonanotte, {name}. Sogni d’oro, piccolo eroe.",
        },
        "carrier": "Quel giorno {n} ha sorriso, e tutti hanno applaudito {n}.",
        "moods": [
            ("scared", r"paura|spavent|tremav|brivid|lupo|buio|nascos"),
            ("sad", r"triste|piang|pianse|lacrim|tutto solo|tutta sola|pers[oa]\b|mi dispiace|singhiozz"),
            ("cross", r"arrabbi|brontol|ruggi|troll|pestò|gridò|urlò"),
            ("sleepy", r"dorm|sonno|addorment|coccol|buonanotte|sbadigl|sussurr|piano piano|dolcemente|sogn|pisolino|silenzio"),
            ("joyful", r"\brise\b|rider|risat|evviva|urrà|ballav|ballar|festa|migliori amici|felic|allegr|ce l’abbiamo fatta"),
        ],
    },
    "ru": {
        "voice": "voice.wav",
        "take": 2,              # v2: calmer (it babbled extra syllables on the lively settings)
        "calm": (0.6, 0.6),     # caps on exaggeration and temperature
        "stand_in": "Тим",
        "lines": {
            "belongs": "Эта книга принадлежит {name}.",
            "dedication": "{name}, герою этой сказки, с любовью.",
            "dedication_generic": "Нашему маленькому герою, с любовью.",
            "end": "Конец.",
            "goodnight": "Спокойной ночи, {name}. Спокойной ночи, маленький герой.",
        },
        "carrier": "Сегодня {n} улыбается, и все кричат: ура, {n}!",
        "moods": [
            ("scared", r"страш|испуг|боит|боял|дрож|волк|тёмн|спрята"),
            ("sad", r"грус|плак|плач|слёз|одинок|потерял|всхлип"),
            ("cross", r"сердит|злой|злит|рыч|тролл|топнул|крикнул|ворч"),
            ("sleepy", r"спит|спать|уснул|засып|сонн|обнял|спокойной ночи|зева|шёпот|шепч|тихонько|сладко"),
            ("joyful", r"смех|смеёт|смеял|хохо|ура|танц|праздн|лучшие друзья|счаст|радост|получилось"),
        ],
    },
}

CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя",
               ["a", "b", "v", "g", "d", "e", "yo", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u",
                "f", "kh", "ts", "ch", "sh", "shch", "", "y", "", "e", "yu", "ya"]))


def roman(text):
    """Latin letters for the forced aligner (MMS_FA knows a-z and ')."""
    return "".join(CYR.get(c, CYR.get(c.lower(), c)) for c in text)
