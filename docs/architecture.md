# Architecture

## Vue d'ensemble
```
Citoyen (formulaire, e-mail, réseaux sociaux)
   │ texte brut
   ▼
service.create() ── masquage PII (Presidio + règles marocaines) ── le texte brut est jeté ici
   │ texte masqué + embedding e5
   ▼
Graphe LangGraph (état PostgreSQL, thread_id = identifiant du dossier)
   preprocess → superviseur ⇄ trieur / enqueteur / redacteur → human_review [interrupt()] → finalize
   ▼
Agent municipal (page Validation) : accepter, modifier, rejeter, corriger les étiquettes
```

| Composant | Rôle | Technique |
|---|---|---|
| Prétraitement | langue, lieu, injection | règles (mots-outils, regex), gazetteer hors ligne |
| **Trieur** | thème, urgence, service, sentiment | qwen2.5:7b few-shot (exemples voisins, dont 2 corrigés par un humain) + régression logistique sur e5, fusion par champ et par groupe de langues |
| **Enquêteur** | articles, doublons, historique, signal faible | pgvector (articles, bonus de thème), filtre spatial PostGIS 500 m et 30 jours puis similarité, comptage sur 2 jours contre 28 jours |
| **Rédacteur** | brouillon de réponse | qwen2.5:7b, articles fournis seulement, langue du citoyen (arabe standard pour la Darija) |
| **Superviseur** | routage, contrôle qualité, points d'attention | **règles codées**, pas de LLM : chaque décision est explicable et journalisée |
| Validation humaine | décision finale | `interrupt()` ; reprise possible après redémarrage |
| Audit | traçabilité | chaîne SHA-256, verrou, vérification et ancres hors base |

Le Superviseur est volontairement déterministe : un LLM superviseur ajouterait un point de
défaillance et rendrait les décisions difficiles à justifier.

## Règles du Superviseur
| Code | Signification |
|---|---|
| SUP-TRI | Pas encore de classement : appel du Trieur |
| SUP-ENQ | Pas encore d'enquête : appel de l'Enquêteur |
| SUP-INJ | Injection suspectée : pas de brouillon automatique, examen humain direct |
| SUP-RED | Pas encore de brouillon : appel du Rédacteur |
| SUP-REV | Brouillon non conforme : une réécriture demandée |
| SUP-QKO | Toujours non conforme après réécriture : transmis avec ses défauts |
| SUP-QOK | Brouillon conforme : transmis pour validation |
| FLAG-CONF | Confiance faible ou désaccord LLM / classifieur |
| FLAG-DUP | Doublon probable |
| FLAG-SIG | Signal faible en cours dans la commune pour ce thème |
| FLAG-URG | Urgence haute (sauf si elle est « à déterminer ») |
| FLAG-GEO | Lieu non reconnu |
| FLAG-TBD | Injection : urgence ou sentiment à déterminer par l'agent |
| SEC-INJ | Injection : urgence et sentiment du LLM ignorés |

Contrôle qualité du brouillon : au moins un article cité, uniquement parmi ceux fournis ; langue
attendue ; aucune donnée personnelle ni balise de masquage ; 40 à 300 mots.

## Données en base
| Table | Contenu |
|---|---|
| `complaints` | texte **masqué**, langue, commune et quartier, point PostGIS, statut, embedding |
| `classifications` | sorties hybrides, puis décision humaine (`source = human`) |
| `complaint_links` | doublons proposés |
| `signals` | signaux faibles par commune, thème et jour |
| `regulations` | 47 articles fictifs et leurs embeddings |
| `drafts`, `reviews`, `corrections` | brouillons versionnés, décisions, corrections d'étiquettes |
| `audit_log` | journal chaîné |

## Exposition
API FastAPI locale (clé, CORS, limite de débit), exposée par Cloudflare Tunnel ; site Next.js sur
Vercel avec mot de passe de démo, qui seul détient la clé. Détail : `docs/deploiement.md`.
