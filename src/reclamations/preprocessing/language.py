"""Détection de langue par règles : fr, ar, darija_ar, darija_latn.

Les détecteurs courants ne connaissent pas l'arabizi et confondent la Darija avec l'arabe
standard. On compare donc des mots-outils très fréquents de chaque variété.
"""

import re

from reclamations.schemas import Language

_DARIJA_AR = set(
    "ديال ديالي ديالنا ديالكم هاد هادشي هادي كاين كاينة كاينه بزاف واش حيت ملي دابا غير شي حتى "
    "اللي باش فين علاش راه عندي ماشي والو واخا غادي بغيت بغينا بغيناكم خاص خاصكم خاصني خاصو "
    "سميتي ليا لينا ليكم فيه مازال بلا واحد الما الطوموبيلات الزنقة الزنقه الحومة سلام صافي"
    .split()
)
_STANDARD_AR = set(
    "هذا هذه التي الذي الذين لا لم لن قد في من إلى الى على عن أن ان يوجد توجد هناك نرجو المرجو "
    "يجب تم ليس ليست منذ دون بسبب خلال نحن أنتم اسمي ولا ولم وقد عدم أي اي رغم بدون نطلب ونطلب"
    .split()
)
# Conjugaison du présent en Darija : ka-/ta- + verbe (كيدير, كتطيح, كنتسناو).
_DARIJA_AR_VERB = re.compile(r"^و?ك[ينت]\w{3,}$")
_DARIJA_AR_NEGATION = re.compile(r"^ما\w{2,}ش$")

_DARIJA_LATN = set(
    "dyal dyali dyalna dyalkom had hadchi hadshi hadi kayn kayna bzaf wach wash 7it hit mli daba "
    "ghir chi shi 7ta hta li bach fin 3lach rah 3ndi machi walo wakha ghadi bghit bghina khass "
    "khasskom smiti lia lina likom fih mazal bla wa7d wahd w f b l mn 3la salam slm chokran "
    "zen9a tri9 lma ma ana".split()
)
_FRENCH = set(
    "le la les un une des du de au aux et est sont dans sur pour par pas ne que qui ce cette il "
    "elle nous vous je mon ma mes notre votre avec sans plus depuis bonjour merci être a à en "
    "se sa son ses j'ai c'est n'est ns vs".split()
)
# Chiffre utilisé comme lettre à l'intérieur ou au début d'un mot (3la, wa7d, tri9).
_ARABIZI_DIGIT = re.compile(r"^(?=.*[a-z])[a-z]*[35679][a-z35679]*$")
_ARABIC_LETTER = re.compile(r"[\u0621-\u064a]")
_LATIN_LETTER = re.compile(r"[a-zà-ÿ]", re.IGNORECASE)
_TAG = re.compile(r"\[[A-Z]+\]")  # balises de masquage


def detect_language(text: str) -> Language:
    text = _TAG.sub(" ", text)
    if len(_ARABIC_LETTER.findall(text)) > len(_LATIN_LETTER.findall(text)):
        return _arabic_variety(text)
    return _latin_variety(text)


def _arabic_variety(text: str) -> Language:
    words = re.findall(r"[\u0621-\u064a]+", text)
    darija = sum(
        w in _DARIJA_AR or bool(_DARIJA_AR_VERB.match(w)) or bool(_DARIJA_AR_NEGATION.match(w))
        for w in words
    )
    standard = sum(w in _STANDARD_AR for w in words)
    return Language.DARIJA_AR if darija > standard else Language.AR


def _latin_variety(text: str) -> Language:
    words = re.findall(r"[\w'’]+", text.lower().replace("’", "'"))
    darija = sum(w in _DARIJA_LATN or bool(_ARABIZI_DIGIT.match(w)) for w in words)
    french = sum(w in _FRENCH or w[:2] in ("l'", "d'", "n'", "s'", "j'", "c'", "m'")
                 for w in words)
    return Language.DARIJA_LATN if darija > french else Language.FR
