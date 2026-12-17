"""Classifieur léger du Trieur : une régression logistique par champ, sur les embeddings e5.

Entraînement : uv run python -m reclamations.agents.classifier
"""

from functools import lru_cache

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression

from reclamations.config import DATA_DIR
from reclamations.db import connect
from reclamations.schemas import Labels

MODEL_PATH = DATA_DIR / "models" / "classifier.joblib"
FIELDS = tuple(Labels.model_fields)


class ComplaintClassifier:
    def __init__(self, alpha: float = 0.1) -> None:
        self.models = {
            f: LogisticRegression(alpha=alpha, class_weight="balanced", max_iter=2000)
            for f in FIELDS}

    def fit(self, vectors: np.ndarray, labels: list[Labels]) -> "ComplaintClassifier":
        for field, model in self.models.items():
            model.fit(vectors, [getattr(item, field).value for item in labels])
        return self

    def predict_proba(self, vectors: np.ndarray) -> list[dict[str, dict[str, float]]]:
        """Pour chaque texte : {champ: {valeur: probabilité}}."""
        results: list[dict] = [{} for _ in vectors]
        for field, model in self.models.items():
            for result, row in zip(results, model.predict_proba(vectors), strict=True):
                result[field] = {str(k): float(p) for k, p in zip(model.classes_, row, strict=True)}
        return results


@lru_cache
def load_classifier() -> ComplaintClassifier:
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            "Classifieur absent : uv run python -m reclamations.agents.classifier")
    return joblib.load(MODEL_PATH)


def load_training_set() -> tuple[np.ndarray, list[Labels]]:
    """Lit le split train en base : uniquement du texte masqué."""
    with connect() as conn:
        rows = conn.execute(
            """SELECT c.embedding::text AS vector, k.theme, k.urgency, k.service, k.sentiment
               FROM complaints c JOIN classifications k ON k.complaint_id = c.id
               WHERE c.split = 'train' AND k.source = 'reference' ORDER BY c.id"""
        ).fetchall()
    vectors = np.array([np.fromstring(r.pop("vector")[1:-1], sep=",") for r in rows])
    return vectors, [Labels(**r) for r in rows]


def main() -> None:
    # Import explicite : le pickle doit référencer le module, et non __main__.
    from reclamations.agents.classifier import ComplaintClassifier as Classifier

    vectors, labels = load_training_set()
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(Classifier().fit(vectors, labels), MODEL_PATH)
    print(f"Classifieur entraîné sur {len(labels)} réclamations : {MODEL_PATH.name}")


if __name__ == "__main__":
    main()
