"""Appel réel au modèle local : vérifie la connexion et le format, pas la qualité.

La qualité du classement, notamment en Darija, se mesure dans evaluation/ (étape 2).
"""

import pytest
from pydantic import BaseModel

from reclamations.llm.client import LLMClient
from reclamations.schemas import Theme

pytestmark = pytest.mark.llm


class ThemeAnswer(BaseModel):
    theme: Theme


def test_structured_answer_matches_schema():
    answer = LLMClient().generate_structured(
        [{"role": "user", "content":
          "Donne le thème de cette réclamation : les poubelles ne sont plus vidées."}],
        ThemeAnswer,
    )
    assert answer.theme is Theme.DECHETS
