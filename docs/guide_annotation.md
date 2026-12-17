# Guide d'annotation du gold

Fichier à relire : `data/generated/gold_a_valider.csv` (100 cas). Chaque réclamation reçoit quatre
étiquettes. Ne remplissez une colonne `corr_*` **que si l'étiquette proposée est fausse**, avec une
valeur exacte des listes ci-dessous. Notez vos initiales dans `relu_par`, même sans correction.

Enregistrez en **CSV UTF-8** et gardez la colonne `id` intacte.

## Thème : de quoi parle le problème ?
| Valeur | Contenu |
|---|---|
| `voirie` | chaussée, trottoir, occupation du trottoir, véhicule abandonné, route laissée creusée |
| `eau_assainissement` | eau potable, fuite, coupure, égout, regard, facture d'eau |
| `eclairage_public` | lampadaires, poteaux et câbles d'éclairage, arbres qui cachent la lumière |
| `dechets` | collecte, bacs, dépotoirs, gravats, animaux morts, brûlage |
| `urbanisme` | constructions, permis, bâtiments en ruine, empiètements, documents d'urbanisme |
| `nuisances` | bruit, odeurs, chiens errants, moustiques |
| `transport` | bus, taxis, arrêts, feux, panneaux, passages piétons |
| `administration` | état civil, certificats, guichets, accueil, services en ligne |

## Service : qui doit agir ?
Le service **ne se déduit pas du thème seul**.

| Valeur | Compétence |
|---|---|
| `travaux_voirie` | chaussée, trottoirs, feux, panneaux, passages piétons et ralentisseurs |
| `eau_assainissement` | réseaux d'eau et d'égouts, factures, remise en état après ses propres travaux |
| `eclairage` | lampadaires, poteaux, câbles, extension du réseau |
| `proprete` | collecte, bacs, dépotoirs, animaux morts, élagage, désinsectisation |
| `urbanisme` | permis, constructions illégales, bâtiments en ruine, chantiers bruyants |
| `police_administrative` | infractions, occupation du trottoir, véhicules abandonnés, bruit et odeurs des commerces, chiens errants, taxis, transports en commun |
| `etat_civil_accueil` | documents administratifs, guichets, accueil, portail en ligne |

### Règles à retenir
1. **Transports en commun (bus, arrêts) → `police_administrative`** (gestion déléguée).
   Cela vaut aussi pour un abribus cassé.
2. **Canalisation réparée mais route laissée creusée** → thème `voirie`, service `eau_assainissement` :
   le problème est sur la route, mais le service qui a creusé doit remettre en état.
3. **Gravats déposés ou déchets brûlés par quelqu'un** → thème `dechets`, service
   `police_administrative` : il y a un auteur à sanctionner. Dépotoir sans auteur connu → `proprete`.
4. **Chantier de construction bruyant** → thème `nuisances`, service `urbanisme`.
5. **Arbres qui cachent l'éclairage** → thème `eclairage_public`, service `proprete` (élagage).

## Urgence : quelles conséquences si on attend ?
| Valeur | Critère |
|---|---|
| `haute` | danger pour les personnes, blessé, ou échéance immédiate (aujourd'hui ou demain) |
| `moyenne` | gêne quotidienne, solution attendue en quelques jours |
| `faible` | simple signalement, le citoyen dit pouvoir attendre |

- **Toujours `haute`** : maison menaçant ruine, égouts qui débordent, odeurs chimiques, absence de
  passage piéton devant une école, feu en panne ou panneau stop disparu.
- **Jamais `haute`** : terrain vague sale, file d'attente, arbres à élaguer.
- La colère n'augmente pas l'urgence.

## Sentiment : quel ton emploie le citoyen ?
| Valeur | Critère |
|---|---|
| `neutre` | ton factuel ou poli |
| `mecontent` | déception ou insatisfaction exprimée sans agressivité |
| `en_colere` | reproches violents, sarcasme, exclamations, accusations |

La gravité du problème ne change pas le sentiment : un danger signalé poliment reste `neutre`.
