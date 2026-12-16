"""Le bruit ne doit jamais abîmer les marqueurs, sinon le lieu serait perdu."""

import random

import pytest

from reclamations.datagen.noise import add_noise
from reclamations.schemas import Language


@pytest.mark.parametrize("language", list(Language))
def test_placeholder_survives(language):
    for seed in range(200):
        noisy = add_noise("Bonjour toujours khouribga {lieu} المدينة القديمة",
                          language, random.Random(seed))
        assert noisy.count("{lieu}") == 1
