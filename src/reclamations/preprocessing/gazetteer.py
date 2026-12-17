"""Lieux connus et géocodage hors ligne : aucune adresse n'est envoyée à un service externe."""

import csv
import math
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from reclamations.config import DATA_DIR


@dataclass(frozen=True)
class Place:
    commune: str
    commune_ar: str
    quartier: str
    quartier_ar: str
    lat: float
    lon: float


@dataclass(frozen=True)
class Location:
    commune: str
    quartier: str | None  # None : seule la commune a été reconnue
    lat: float
    lon: float


@lru_cache
def load_places() -> tuple[Place, ...]:
    with (DATA_DIR / "gazetteer.csv").open(encoding="utf-8", newline="") as file:
        return tuple(
            Place(**{**row, "lat": float(row["lat"]), "lon": float(row["lon"])})
            for row in csv.DictReader(file)
        )


def normalize(text: str) -> str:
    """Forme comparable : minuscules, sans accents, hamza et ta marbouta unifiées."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in decomposed if not unicodedata.combining(c))
    text = text.translate(str.maketrans("أإآىة", "ااايه"))
    return re.sub(r"[^\w]+", " ", text).strip()


def _contains(haystack: str, name: str) -> bool:
    needle = re.escape(normalize(name))
    if re.search(r"[a-z]", needle):
        return re.search(rf"\b{needle}\b", haystack) is not None
    # En arabe, une préposition d'une lettre (ب، ف، ل، و) peut être collée au nom.
    return re.search(rf"\b[بفلو]{{0,2}}{needle}\b", haystack) is not None


def geocode(text: str) -> Location | None:
    """Cherche la commune, puis le quartier au sein de cette commune."""
    haystack = normalize(text)
    places = load_places()
    in_commune = [p for p in places
                  if _contains(haystack, p.commune) or _contains(haystack, p.commune_ar)]
    if not in_commune or len({p.commune for p in in_commune}) > 1:
        return None  # absent ou ambigu : l'humain précisera
    for place in in_commune:
        if _contains(haystack, place.quartier) or _contains(haystack, place.quartier_ar):
            return Location(place.commune, place.quartier, place.lat, place.lon)
    center = in_commune[0]  # première ligne de chaque commune : le centre-ville
    return Location(center.commune, None, center.lat, center.lon)


def nearest_place(lat: float, lon: float, max_km: float = 5.0) -> Place | None:
    """Quartier connu le plus proche de coordonnées fournies par un formulaire."""
    def km(place: Place) -> float:
        dlat = (place.lat - lat) * 111.0
        dlon = (place.lon - lon) * 111.0 * math.cos(math.radians(lat))
        return math.hypot(dlat, dlon)

    best = min(load_places(), key=km)
    return best if km(best) <= max_km else None
