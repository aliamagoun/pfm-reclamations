# Réclamations citoyennes : système multi-agents

PFM « IA Générative & IA Agentique » (ENSA Béni Mellal, sujet 02). Prototype qui classe les réclamations
(FR / AR / Darija), détecte doublons et pics, rédige un brouillon et le fait **valider par un humain**.
MVP en 3 à 4 jours : la démo de bout en bout passe avant tout.

## Stack
- Python 3.12, uv, LangGraph synchrone (checkpointer Postgres, `interrupt()`), FastAPI
- PostgreSQL 16 + PostGIS + pgvector (Docker Compose)
- LLM `qwen2.5:7b` par Ollama, ou API compatible OpenAI via `.env` ; juge `llama3`
- Embeddings `intfloat/multilingual-e5-base` (préfixes `query: ` / `passage: ` obligatoires)
- Frontend : Next.js dans `frontend/`, sur Vercel ; backend local exposé par Cloudflare Tunnel

## Commandes
```
docker compose up -d --build --wait                        # base
uv sync                                                    # dépendances
uv run python -m reclamations.datagen --show 10            # données synthétiques
uv run python scripts/seed_db.py                           # charge la base (texte masqué)
uv run python -m reclamations.agents.classifier            # entraîne le classifieur
uv run python -m evaluation.preprocessing                  # langue, PII, géocodage
uv run python -m evaluation.classification --split val --tune   # réglage (jamais sur le gold)
uv run python -m evaluation.classification --split gold    # mesure finale, cache du LLM
uv run pytest -m "not llm and not db"                      # tests rapides
uv run pytest                                              # tous (base et Ollama requis)
uv run ruff check .
```
`db/init/` n'est exécuté qu'à la création du volume. Après un changement de schéma :
`docker compose down -v` (efface la base) puis `docker compose up -d --wait`.

## Conventions
- Commentaires et docs en français, noms de variables en anglais.
- Taxonomie : uniquement dans `src/reclamations/schemas.py`.
- Aucun secret dans le code ; `.env` est ignoré par git.
- Marqueurs pytest : `db`, `llm`.

## Règles à ne pas enfreindre
- **Texte brut** : masqué avant l'entrée dans le graphe ; jamais en base, dans l'état, les logs ou l'API.
- **Aucune réponse finalisée sans action humaine.**
- **Gold** (`data/generated/gold.jsonl`) : jamais en few-shot, ni en entraînement, ni en réglage.
  Seuils et poids se règlent sur `val`.
- **Split par concept** : un concept, toutes langues comprises, reste dans un seul split.
- Ne jamais écraser `gold_a_valider.csv` (corrections manuelles) ; ne jamais supprimer le modèle `llama3`.
- PyTorch reste en version CPU : la VRAM est réservée à Ollama.

## Trieur
- Français et arabe : reformulation en français, puis classement. Darija : classement direct.
- Fusion par champ : poids du LLM et probabilités du classifieur, par groupe de langues
  (`data/fusion_weights.json`). Le prompt reprend `docs/guide_annotation.md` : modifier les deux.
- **Ne jamais modifier le prompt après avoir lu les erreurs du gold** sans le signaler dans le rapport.

## Méthode
Étapes 1 à 8, avec arrêt et « go » des étudiants après chacune.
Hors périmètre : coffre PII, triggers SQL d'audit, DBSCAN, variation par LLM, kappa, A2A, Streamlit.
