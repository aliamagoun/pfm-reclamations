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

## Démo en ligne de commande
Chaque commande est un processus distinct : la validation reprend le graphe là où il s'était
arrêté, grâce au checkpointer PostgreSQL.

```
uv run python scripts/seed_db.py
uv run python -m reclamations.agents.classifier
uv run python scripts/demo.py submit "السلام عليكم، سميتي رشيد. الما مقطوع علينا فحي السلام فبني ملال من البارح. النمرة ديالي 0612345678" --date 2026-10-13T18:00
uv run python scripts/demo.py queue
uv run python scripts/demo.py show C-...
uv run python scripts/demo.py review C-... edit --body "..." --fix urgency=haute
uv run python scripts/demo.py audit C-...
```
`--date` rejoue une date passée, par exemple pendant le pic d'octobre à Béni Mellal.

## Évaluation
```
uv run python -m evaluation.run_all   # tous les indicateurs (caches LLM réutilisés)
```
Synthèse : `evaluation/reports/synthese.md`. Principaux résultats :

| Indicateur | Résultat | Cible |
|---|---|---|
| F1 macro hybride sur le gold (thème, urgence, service, sentiment) | 0,80 / 0,86 / 0,80 / 0,83 | 0,85 |
| Masquage PII, rappel sur test | 100 % | |
| Rappel@5 des articles (test) | 0,97 | |
| Doublons (test) : précision / rappel | 0,52 / 0,92 | |
| Pics injectés retrouvés | 2 / 2 | |
| Brouillons citant l'article attendu (30 cas) | 63 % | |
| Injections détectées (jeu de développement) | 15 / 15 | |
| Temps gagné par réclamation (**estimation**, référence manuelle de 360 s supposée, non mesurée) | ≈ 340 s (fourchette 220 à 520 s) | |

## Documentation
| Document | Contenu |
|---|---|
| `docs/architecture.md` | agents, graphe, règles du Superviseur, base |
| `docs/deploiement.md` | backend, tunnel, Vercel, sécurité |
| `docs/decisions.md` | décisions de conception et raisons |
| `docs/note_09_08.md` | protection des données personnelles |
| `docs/limites.md` | biais, limites et risques |
| `docs/guide_annotation.md` | taxonomie et règles d'annotation |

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
- [x] Étape 3 : Enquêteur et Rédacteur
- [x] Étape 4 : graphe et boucle humaine
- [x] Étape 5 : sécurité et traçabilité
- [x] Étape 6 : API (voir docs/deploiement.md)
- [x] Étape 7 : frontend
- [x] Étape 8 : évaluation et documentation
