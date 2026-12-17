# Traitement intelligent des réclamations citoyennes

Système multi-agents (Trieur, Enquêteur, Rédacteur, Superviseur) pour les réclamations en français,
en arabe et en Darija, avec validation humaine obligatoire. Projet de fin de module, ENSA Béni Mellal.

> Toutes les données et tous les règlements de ce dépôt sont **fictifs**.

## Démarrage
Prérequis : Docker Desktop, [uv](https://docs.astral.sh/uv/) et Ollama avec `qwen2.5:7b` et `llama3`.

```
copy .env.example .env        # puis choisir POSTGRES_PASSWORD
docker compose up -d --build --wait
uv sync
uv run python -m reclamations.datagen --show 10
uv run pytest
```

## Données synthétiques
| | Train | Val | Test | Total |
|---|---|---|---|---|
| Réclamations | 300 | 80 | 120 | 500 |

- Français 50 %, arabe 25 %, Darija 25 % ; environ 10 % de doublons et 2 pics injectés.
- 48 concepts, chacun dans un seul split, traductions comprises.
- Gold : 100 cas du test, à relire dans `data/generated/gold_a_valider.csv`.
- Coordonnées des quartiers approximatives, certains noms de quartiers inventés.

Limite : un score obtenu sur des données synthétiques ne garantit pas la performance réelle.

## Avancement
- [x] Étape 1 : fondations et données
- [x] Étape 2 : prétraitement et Trieur
- [ ] Étape 3 : Enquêteur et Rédacteur
- [ ] Étape 4 : graphe et boucle humaine
- [ ] Étape 5 : sécurité et traçabilité
- [ ] Étape 6 : API
- [ ] Étape 7 : frontend
- [ ] Étape 8 : évaluation et documentation
