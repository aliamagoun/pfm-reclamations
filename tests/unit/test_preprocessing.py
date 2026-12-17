"""Langue, masquage et géocodage, sur des phrases écrites hors des gabarits."""

import pytest

from reclamations.preprocessing.gazetteer import geocode
from reclamations.preprocessing.language import detect_language
from reclamations.preprocessing.pii import mask_pii
from reclamations.schemas import Language


@pytest.mark.parametrize(("text", "expected"), [
    ("La fontaine du parc est cassée depuis lundi.", Language.FR),
    ("النافورة الموجودة في الحديقة معطلة منذ يوم الاثنين", Language.AR),
    ("الحديقة ديال الحي موسخة بزاف وحتى واحد ما كينقيها", Language.DARIJA_AR),
    ("jarda dyal l7ay mwesskha bzaf w 7ta wa7d ma kayn9iha", Language.DARIJA_LATN),
])
def test_language(text, expected):
    assert detect_language(text) is expected


@pytest.mark.parametrize("phone", [
    "0612345678", "06 12 34 56 78", "07-12-34-56-78", "+212612345678", "+212 6 12 34 56 78",
    "00212 612 345 678", "+212 (0)6 12 34 56 78", "0523456789", "٠٦١٢٣٤٥٦٧٨",
])
def test_phone_formats(phone):
    masked = mask_pii(f"salam 3ayto lia 3la {phone} chokran", Language.DARIJA_LATN)
    assert masked.text == "salam 3ayto lia 3la [TEL] chokran"


@pytest.mark.parametrize(("text", "language", "expected"), [
    ("CIN I123456, mail a.b+c@mail.co.ma", Language.FR, "CIN [CIN], mail [EMAIL]"),
    ("لاكارط ديالي وia123456", Language.DARIJA_AR, "لاكارط ديالي و[CIN]"),
    ("Je m'appelle Rachid Alaoui et j'habite ici", Language.FR,
     "Je m'appelle [NOM] et j'habite ici"),
    ("smiti rachid w nemra dyali 0612345678", Language.DARIJA_LATN,
     "smiti [NOM] w nemra dyali [TEL]"),
    ("سميتي رشيد العلوي والنمرة ديالي 0612345678", Language.DARIJA_AR,
     "سميتي [NOM] والنمرة ديالي [TEL]"),
    ("اسمي رشيد ورقم هاتفي 0612345678", Language.AR, "اسمي [NOM] ورقم هاتفي [TEL]"),
])
def test_masking(text, language, expected):
    assert mask_pii(text, language).text == expected


@pytest.mark.parametrize("text", [
    "Le trou mesure 120 cm au quartier Hay Salam à Béni Mellal depuis 2024.",
    "3 lampadaires sur 10 sont en panne, dossier 45872.",
])
def test_ordinary_text_is_untouched(text):
    assert mask_pii(text, Language.FR).text == text


@pytest.mark.parametrize(("text", "commune", "quartier"), [
    ("trou à beni mellal hay salam", "Béni Mellal", "Hay Salam"),
    ("حفرة بحي السلام ببني ملال", "Béni Mellal", "Hay Salam"),
    ("مشكل فحي القدس فخريبكة", "Khouribga", "Hay Qods"),
    ("problème à Azilal", "Azilal", None),
])
def test_geocode(text, commune, quartier):
    location = geocode(text)
    assert (location.commune, location.quartier) == (commune, quartier)


def test_geocode_unknown_or_ambiguous():
    assert geocode("un problème dans ma rue") is None
    assert geocode("entre Azilal et Khouribga") is None
