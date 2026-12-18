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
uv run python -m evaluation.investigation                  # RAG, doublons, signaux
uv run python -m evaluation.run_all                        # tous les KPI -> reports/synthese.md
uv run python scripts/demo.py --help                       # démo de bout en bout
uv run python scripts/verify_audit.py --anchor             # vérifie l'audit, ancre hors base
uv run python scripts/captures.py                          # captures du rapport (next start requis)
uv run python scripts/video_demo.py                        # vidéo -> rendu/ (next start ; soumet et valide 1 dossier fictif)
uv run uvicorn reclamations.api.main:app --host 127.0.0.1 --port 8000   # API (clé dans .env)
git config core.hooksPath .githooks                        # hook : bloque si un test échoue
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

## Graphe (LangGraph)
`preprocess → superviseur ⇄ trieur / enqueteur / redacteur → human_review [interrupt()] → finalize`
- État en dictionnaires JSON, texte masqué uniquement ; thread_id = identifiant du dossier.
- Aucun effet de bord dans `human_review` (réexécuté à la reprise) : écritures dans `finalize`.
- Règles du Superviseur codées (`SUP-*`, `FLAG-*`) et journalisées dans `audit_log` (chaîne SHA-256).
- Les dossiers corrigés par un humain occupent 2 places few-shot (`N_CORRECTIONS`).
- Seuils réglés hors gold : doublons (`data/duplicate_thresholds.json`, train+val), bonus de
  thème du RAG (val), poids de fusion (val + Darija de train par concept exclu).

## API et sécurité
- Toutes les routes `/v1/*` exigent `X-API-Key` ; `create_app()` refuse de démarrer sans clé.
- Toute nouvelle route renvoyant du texte libre doit passer par `views.safe()`.
- Frontend : le navigateur n'appelle que `/api/backend/*` (liste blanche dans
  `frontend/src/app/api/backend/[...path]/route.ts`) ; jamais de variable `NEXT_PUBLIC_` secrète.
  Next.js 16 : lire `frontend/node_modules/next/dist/docs/` avant d'écrire du code (`proxy.ts`
  remplace `middleware.ts`).
- Décisions et justifications : `docs/decisions.md` ; déploiement : `docs/deploiement.md`.
- Ne jamais commiter avec `--no-verify` : le hook bloque si ruff ou un test échoue.

## Méthode
Étapes 1 à 8, avec arrêt et « go » des étudiants après chacune.
Hors périmètre : coffre PII, triggers SQL d'audit, DBSCAN, variation par LLM, kappa, A2A, Streamlit.
