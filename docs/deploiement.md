# Guide de déploiement

Architecture : la base, Ollama et l'API tournent sur le PC ; seule l'API est exposée sur
Internet, par un tunnel Cloudflare ; l'interface Next.js est hébergée sur Vercel et appelle
l'API depuis ses route handlers (côté serveur), si bien que la clé n'atteint jamais le navigateur.

```
Navigateur ──HTTPS──> Vercel (Next.js, mot de passe de démo)
                          │  X-API-Key (variable serveur)
                          ▼
              https://xxxx.trycloudflare.com ──tunnel──> 127.0.0.1:8000 (FastAPI)
                                                              ├─ PostgreSQL (127.0.0.1:5432)
                                                              └─ Ollama (127.0.0.1:11434)
```

## 1. Prérequis (une fois)
| Outil | Installation |
|---|---|
| Docker Desktop | docker.com |
| uv | `powershell -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| Ollama | ollama.com, puis `ollama pull qwen2.5:7b` et `ollama pull llama3` |
| cloudflared | `winget install --id Cloudflare.cloudflared` |
| Hook git | `git config core.hooksPath .githooks` (bloque un commit si un test échoue) |

## 2. Configuration
```
copy .env.example .env
```
Puis, dans `.env` :
- `POSTGRES_PASSWORD` : mot de passe aléatoire ;
- `API_KEY` : `uv run python -c "import secrets; print(secrets.token_urlsafe(32))"` ;
- `CORS_ORIGINS` : `http://localhost:3000,https://<projet>.vercel.app`.

`.env` est ignoré par git : ne jamais le commiter ni le copier dans le frontend.

## 3. Démarrage du backend
```
docker compose up -d --build --wait
uv sync
uv run python scripts/seed_db.py                  # première fois seulement
uv run python -m reclamations.agents.classifier   # première fois seulement
uv run uvicorn reclamations.api.main:app --host 127.0.0.1 --port 8000
```
- `--host 127.0.0.1` est volontaire : l'API n'écoute que localement, le tunnel s'y connecte.
- Vérification : `curl http://127.0.0.1:8000/health` doit répondre `{"status":"ok"}`.
- Au démarrage, un dossier resté « en traitement » (arrêt en cours de route) passe en « erreur ».

## 4. Exposition par Cloudflare Tunnel
Dans un second terminal PowerShell :
```
powershell -ExecutionPolicy Bypass -File scripts/start_tunnel.ps1
```
Relever l'URL `https://xxxx.trycloudflare.com`, puis vérifier depuis un autre réseau
(téléphone en 4G par exemple) :
```
curl https://xxxx.trycloudflare.com/health                       # 200, public
curl https://xxxx.trycloudflare.com/v1/kpi                       # 401 sans clé
curl -H "X-API-Key: <clé>" https://xxxx.trycloudflare.com/v1/kpi # 200
```
**Attention** : l'URL change à chaque lancement du tunnel. La lancer peu avant la démo, mettre à
jour `BACKEND_URL` sur Vercel, redéployer, puis ne plus fermer le tunnel.

## 5. Sécurité de l'API exposée
| Mesure | Détail |
|---|---|
| Clé d'API | en-tête `X-API-Key`, comparaison à temps constant ; démarrage refusé sans clé de 32 caractères ou plus |
| CORS | origines listées dans `CORS_ORIGINS` uniquement ; méthodes GET et POST |
| Limite de débit | `RATE_LIMIT_DEFAULT` (120/min) et `RATE_LIMIT_SUBMIT` (10/min) par clé |
| Taille | requêtes limitées à 64 Ko, texte de 10 à 4 000 caractères, coordonnées au Maroc |
| Données | le texte est masqué avant tout stockage ; les textes renvoyés sont masqués une seconde fois |
| Erreurs | aucun détail technique renvoyé (500 générique) ; détails dans le terminal du serveur |
| Documentation | `/docs` désactivé par défaut (`ENABLE_DOCS=true` en local seulement) |
| En-têtes | `nosniff`, `no-referrer`, `no-store`, `DENY` |
| Base et Ollama | jamais exposés : écoute sur 127.0.0.1 uniquement |

Limites connues :
- le texte saisi transite par Vercel et Cloudflare **avant** masquage : n'utiliser que des
  données fictives pendant la démo (voir la note 09-08) ;
- `DEMO_ALLOW_BACKDATE=true` autorise une date de dépôt passée (utile pour rejouer un pic) :
  à mettre à `false` hors démonstration ;
- trycloudflare.com est un service gratuit sans garantie de disponibilité.

## 6. Points d'accès
| Méthode | Chemin | Rôle |
|---|---|---|
| GET | `/health` | état (public) |
| POST | `/v1/complaints` | soumettre (202, traitement en arrière-plan de 10 à 30 s) |
| GET | `/v1/complaints/{id}` | détail masqué : statut, classement, enquête, brouillon, signaux |
| GET | `/v1/queue` | file de validation (urgence haute d'abord) |
| POST | `/v1/complaints/{id}/review` | décision humaine : `accept`, `edit` ou `reject`, corrections |
| GET | `/v1/map` | points géolocalisés, filtres `commune`, `theme`, `status`, `since`, `until` |
| GET | `/v1/signals` | signaux faibles |
| GET | `/v1/kpi` | indicateurs et scores d'évaluation |
| GET | `/v1/audit` | journal d'audit et vérification de la chaîne |

## 7. Frontend Vercel
Le site Next.js (`frontend/`) n'appelle jamais l'API depuis le navigateur : les pages appellent
`/api/backend/*`, un route handler qui vérifie la session de démo, applique une liste blanche de
chemins, refuse les POST d'une autre origine, puis ajoute `X-API-Key` côté serveur.

### Essai local
```
cd frontend
copy .env.example .env.local      # puis remplir les 4 variables
npm install
npm run build
npx next start -p 3000            # http://localhost:3000, mot de passe = DEMO_PASSWORD
```

### Déploiement (une fois)
1. Pousser le dépôt sur GitHub (privé de préférence).
2. Sur vercel.com : *Add New > Project*, importer le dépôt, **Root Directory = `frontend`**
   (framework Next.js détecté automatiquement).
3. *Settings > Environment Variables* (Production), toutes **sans** préfixe `NEXT_PUBLIC_` :

| Variable | Valeur |
|---|---|
| `BACKEND_URL` | `https://xxxx.trycloudflare.com` (URL du tunnel, sans `/` final) |
| `API_KEY` | même valeur que dans le `.env` du backend |
| `DEMO_PASSWORD` | mot de passe communiqué au jury (8 caractères ou plus) |
| `SESSION_SECRET` | `node -e "console.log(require('crypto').randomBytes(32).toString('base64url'))"` |

4. Ajouter l'URL Vercel (`https://<projet>.vercel.app`) à `CORS_ORIGINS` dans le `.env` du
   backend, puis redémarrer uvicorn. (Les appels passant par le serveur Vercel, CORS ne sert
   qu'en défense en profondeur.)

### Avant chaque démonstration
1. Démarrer Docker, Ollama, l'API (section 3), puis le tunnel (section 4).
2. Copier la nouvelle URL trycloudflare dans `BACKEND_URL` sur Vercel, puis
   *Deployments > Redeploy* (les variables ne sont lues qu'au déploiement).
3. Ouvrir le site, se connecter, vérifier le tableau de bord (il lit l'API) et soumettre un
   exemple fictif. Le premier dossier prend quelques secondes de plus (chargement du graphe).

### Sécurité du site
| Mesure | Détail |
|---|---|
| Mot de passe de démo | `proxy.ts` redirige toute page vers `/login` sans session |
| Session | cookie `httpOnly`, `SameSite=Strict`, `Secure` en production, signé HMAC-SHA256, 12 h |
| Clé d'API | uniquement dans les route handlers ; vérifié : absente du JavaScript livré |
| Passerelle | session revérifiée, liste blanche de chemins, 64 Ko maximum, contrôle d'`Origin` sur POST |
| Indexation | `robots: noindex` |

## 8. Vérifications régulières
```
uv run python scripts/verify_audit.py --anchor   # chaîne intacte, ancre enregistrée hors base
uv run pytest -m "not llm"
```
