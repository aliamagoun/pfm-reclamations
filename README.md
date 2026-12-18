# Chikaya : traitement intelligent des réclamations citoyennes

Système multi-agents qui classe les réclamations citoyennes écrites en français, en arabe ou en
Darija, repère les doublons et les pics, rédige un brouillon de réponse et le soumet
**obligatoirement à la validation d'un agent humain**.

> **Prototype académique (ENSA Béni Mellal), données entièrement fictives, sans lien avec le
> portail national chikaya.ma.**

| | |
|---|---|
| Auteurs | AMAGOUN Ali et ABRID Chaimaa |
| Encadrant | Pr. SAADI Youssef |
| Module | IA Générative et IA Agentique (projet de fin de module, sujet 02), année 2026-2027 |
| Dépôt | https://github.com/aliamagoun/pfm-reclamations |
| Démo en ligne | https://pfm-reclamations.vercel.app (mot de passe communiqué au jury) |
| Rapport | [`rapport/AMAGOUN_ABRID_PFM_Rapport.pdf`](rapport/AMAGOUN_ABRID_PFM_Rapport.pdf) |

**La démo en ligne ne fonctionne que lorsque le backend local et le tunnel Cloudflare sont
lancés** sur le PC des auteurs : le site Vercel ne contient que l'interface, l'API, la base et
les modèles tournent en local. Sans eux, le site affiche la page de connexion mais aucune donnée.

## Architecture
```
Navigateur ─> Vercel (Next.js, mot de passe de démo) ─> tunnel Cloudflare ─> FastAPI (PC local)
                                                                              ├─ PostgreSQL + PostGIS + pgvector
                                                                              └─ Ollama (qwen2.5:7b, juge llama3)

Graphe LangGraph : preprocess → superviseur ⇄ trieur / enquêteur / rédacteur
                   → human_review [interrupt()] → finalize
```
- **Prétraitement** : détection de la langue, masquage des données personnelles ([NOM], [TEL],
  [CIN], [EMAIL]) **avant** l'entrée dans le graphe, géocodage, détection d'injection.
- **Trieur** : thème, urgence, service et sentiment, par fusion d'un LLM (few-shot) et d'un
  classifieur (régression logistique sur embeddings e5).
- **Enquêteur** : articles du règlement (RAG), doublons probables, signaux faibles.
- **Rédacteur** : brouillon de réponse dans la langue du citoyen, citant les articles.
- **Superviseur** : règles codées (`SUP-*`, `FLAG-*`) journalisées dans un audit chaîné SHA-256.
- **Validation humaine** : aucune réponse n'est finalisée sans décision d'un agent.

Détails : [`docs/architecture.md`](docs/architecture.md).

## Prérequis
| Outil | Version | Installation |
|---|---|---|
| Python | 3.12 | installé automatiquement par uv |
| [uv](https://docs.astral.sh/uv/) | récent | `powershell -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| Docker Desktop | récent | docker.com (base PostgreSQL 16 + PostGIS + pgvector) |
| [Ollama](https://ollama.com) | récent | puis `ollama pull qwen2.5:7b` et `ollama pull llama3` |
| Node.js | 20 ou plus (testé avec 24) | nodejs.org (frontend) |
| cloudflared | récent | `winget install --id Cloudflare.cloudflared` (démo en ligne seulement) |

Les commandes ci-dessous sont écrites pour PowerShell sous Windows. Le premier lancement
télécharge le modèle d'embeddings `intfloat/multilingual-e5-base` (environ 1 Go).

## Installation et lancement
### 1. Configuration
```
git clone https://github.com/aliamagoun/pfm-reclamations.git
cd pfm-reclamations
copy .env.example .env
```
Dans `.env`, remplacer `POSTGRES_PASSWORD` et `API_KEY` (32 caractères ou plus) :
```
uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
```
`.env` est ignoré par git : ne jamais le commiter.

### 2. Base et données
```
docker compose up -d --build --wait                  # PostgreSQL sur 127.0.0.1:5432
uv sync                                              # dépendances Python
uv run python -m reclamations.datagen --show 2       # montre des exemples (données déjà générées)
uv run python scripts/seed_db.py                     # charge 500 réclamations masquées et 47 articles
uv run python -m reclamations.agents.classifier      # entraîne le classifieur (quelques secondes)
```
Les données synthétiques sont fournies dans `data/generated/`. `datagen` les régénère à
l'identique (graine fixe) sans jamais écraser la feuille gold corrigée.

### 3. Démo en ligne de commande (sans frontend)
Chaque commande est un processus distinct : la validation reprend le graphe là où il s'était
arrêté, grâce au checkpointer PostgreSQL.
```
uv run python scripts/demo.py submit "السلام عليكم، سميتي رشيد. الما مقطوع علينا فحي السلام فبني ملال من البارح. النمرة ديالي 0612345678" --date 2026-10-13T18:00
uv run python scripts/demo.py queue
uv run python scripts/demo.py show C-...
uv run python scripts/demo.py review C-... edit --body "..." --fix urgency=haute
uv run python scripts/demo.py audit C-...
```
`C-...` est l'identifiant affiché par `submit`. `--date` rejoue une date passée, ici pendant le
pic d'octobre à Béni Mellal.

### 4. API
```
uv run uvicorn reclamations.api.main:app --host 127.0.0.1 --port 8000
curl http://127.0.0.1:8000/health                    # {"status":"ok"}
```
Toutes les routes `/v1/*` exigent l'en-tête `X-API-Key` ; l'API refuse de démarrer sans clé.

### 5. Frontend (site local)
Dans un second terminal :
```
cd frontend
copy .env.example .env.local        # BACKEND_URL, API_KEY (celle du .env), DEMO_PASSWORD, SESSION_SECRET
npm ci
npm run build
npx next start -p 3000              # http://localhost:3000, mot de passe = DEMO_PASSWORD
```
Le navigateur n'appelle jamais l'API directement : un proxy côté serveur vérifie la session et
ajoute la clé.

### 6. Tunnel et site Vercel (démo en ligne)
```
powershell -ExecutionPolicy Bypass -File scripts/start_tunnel.ps1
```
L'URL `https://xxxx.trycloudflare.com` change à chaque lancement : la reporter dans la variable
`BACKEND_URL` du projet Vercel, puis redéployer. Procédure complète, variables et sécurité :
[`docs/deploiement.md`](docs/deploiement.md).

## Tests et évaluation
```
git config core.hooksPath .githooks                  # hook : bloque un commit si ruff ou un test échoue
uv run ruff check .
uv run pytest -m "not llm and not db"                # tests rapides, sans base ni Ollama
uv run pytest                                        # tous les tests (base et Ollama requis)
uv run python -m evaluation.run_all                  # tous les indicateurs -> evaluation/reports/synthese.md
uv run python scripts/verify_audit.py                # vérifie la chaîne d'audit
```
- `run_all` réutilise les réponses du LLM mises en cache dans `evaluation/reports/` : sur une
  installation neuve, il redonne les mêmes scores de classification, d'enquête et de brouillons.
  Les indicateurs d'exploitation (décisions, durées, temps gagné) dépendent de la base locale.
- `data/audit_anchors.jsonl` contient les ancres de la base des auteurs. Sur une nouvelle base,
  vider ce fichier, puis lancer `uv run python scripts/verify_audit.py --anchor`.

## Principaux résultats
Mesurés hors ligne ; aucun seuil ni poids n'a été réglé sur le gold. Détail et limites :
[`evaluation/reports/synthese.md`](evaluation/reports/synthese.md).

| Indicateur | Résultat | Cible |
|---|---|---|
| F1 macro hybride sur le gold de 100 cas (thème / urgence / service / sentiment) | 0,804 / 0,862 / 0,798 / 0,829 | 0,85 (atteinte pour l'urgence seulement) |
| Masquage des données personnelles, rappel sur le jeu de test | 100 % | |
| Rappel@5 des articles du règlement (test) | 0,97 | |
| Doublons (test) : précision / rappel | 0,52 / 0,92 | |
| Pics injectés retrouvés | 2 / 2 | |
| Brouillons citant l'article attendu (30 cas) | 63 % | |
| Juge llama3 : brouillons acceptables / articles inventés acceptés à tort | 100 % / 80 % (juge trop indulgent) | |
| Injections détectées (jeu de développement) | 15 / 15 | |
| Temps gagné par réclamation (**estimation** : référence manuelle de 360 s supposée, non mesurée) | ≈ 340 s (fourchette 220 à 520 s) | |

Gold vérifié avec l'assistance d'un LLM (2 corrections d'urgence : R-0008, R-0204). Un score
obtenu sur des données synthétiques ne garantit pas la performance réelle.

## Arborescence
```
├─ src/reclamations/          code Python
│  ├─ preprocessing/          langue, masquage PII, géocodage, injection
│  ├─ agents/                 Trieur, Enquêteur, Rédacteur, classifieur
│  ├─ graph/                  graphe LangGraph, Superviseur, validation humaine
│  ├─ signals/                détection des signaux faibles
│  ├─ datagen/                générateur de réclamations synthétiques
│  ├─ llm/                    client Ollama ou API compatible OpenAI
│  ├─ api/                    API FastAPI (clé, limites de débit, vues masquées)
│  ├─ schemas.py              taxonomie (seule source)
│  ├─ audit.py                journal d'audit chaîné SHA-256
│  └─ time_saved.py           estimation du temps gagné
├─ frontend/                  site Next.js (Validation, Soumettre, Carte, Tableau de bord, Audit)
├─ data/
│  ├─ generated/              500 réclamations (train / val / test) et gold de 100 cas
│  ├─ regulations/            règlements municipaux fictifs (47 articles)
│  ├─ templates/              gabarits du générateur
│  └─ security/               jeu d'attaques par injection
├─ evaluation/                scripts d'évaluation et rapports (reports/synthese.md)
├─ scripts/                   chargement, démo, audit, tunnel, captures et vidéo de démonstration
├─ tests/                     tests unitaires et d'intégration (marqueurs db et llm)
├─ db/init/                   schéma SQL (exécuté à la création du volume)
├─ docker/                    image PostgreSQL 16 + PostGIS + pgvector
├─ docs/                      documentation (ci-dessous)
└─ rapport/                   rapport PDF et figures
```

## Documentation
| Document | Contenu |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | agents, graphe, règles du Superviseur, base |
| [`docs/deploiement.md`](docs/deploiement.md) | backend, tunnel, Vercel, sécurité |
| [`evaluation/reports/synthese.md`](evaluation/reports/synthese.md) | évaluation : tous les indicateurs |
| [`docs/note_09_08.md`](docs/note_09_08.md) | protection des données personnelles (loi 09-08) |
| [`docs/limites.md`](docs/limites.md) | biais, limites et risques |
| [`docs/decisions.md`](docs/decisions.md) | décisions de conception et raisons |
| [`docs/guide_annotation.md`](docs/guide_annotation.md) | taxonomie et règles d'annotation |
| [`rapport/AMAGOUN_ABRID_PFM_Rapport.pdf`](rapport/AMAGOUN_ABRID_PFM_Rapport.pdf) | rapport du projet |

## Données synthétiques
| | Train | Val | Test | Total |
|---|---|---|---|---|
| Réclamations | 300 | 80 | 120 | 500 |

- Français 50 %, arabe 25 %, Darija 25 % (lettres arabes ou latines) ; environ 10 % de doublons
  et 2 pics injectés.
- 48 concepts, chacun dans un seul split, traductions comprises.
- Gold : 100 cas du jeu de test, jamais utilisés pour l'entraînement, les exemples ou le réglage.
- Noms, téléphones, CIN, adresses et règlements sont inventés ; coordonnées des quartiers
  approximatives.
