# Évaluation du Trieur : gold (100 cas)

Relecture : gold vérifié avec l'assistance d'un LLM (2 corrections d'urgence : R-0008, R-0204), puis contrôlé par l'équipe sur un échantillon de 20 cas.

Bilan : 100/100 cas relus, 2 étiquettes corrigées, 25 cas commentés.

Modèle : `qwen2.5:7b`, 6 exemples few-shot, 1.92 s par réclamation (LLM).
Poids du LLM dans la fusion, standard : theme 0.5, urgency 0.5, service 0.5, sentiment 0.2.
Poids du LLM dans la fusion, darija : theme 0.5, urgency 0.2, service 0.25, sentiment 0.2.

## F1 macro par champ

| Champ | LLM seul | Classifieur seul | Hybride | IC 95 % hybride | ≥ 0.85 |
|---|---|---|---|---|---|
| theme | 0.804 | 0.600 | 0.804 | 0.73 à 0.88 | non |
| urgency | 0.871 | 0.611 | 0.862 | 0.79 à 0.92 | oui |
| service | 0.798 | 0.496 | 0.798 | 0.72 à 0.87 | non |
| sentiment | 0.859 | 0.699 | 0.829 | 0.75 à 0.90 | non |

## F1 macro par langue : LLM seul

| Champ | fr (n=50) | ar (n=25) | darija_ar (n=13) | darija_latn (n=12) | Écart max |
|---|---|---|---|---|---|
| theme | 0.807 | 0.794 | 0.725 | 0.771 | 0.082 |
| urgency | 0.959 | 0.958 | 0.797 | 0.348 | 0.611 |
| service | 0.851 | 0.758 | 0.548 | 0.750 | 0.303 |
| sentiment | 0.922 | 0.917 | 0.778 | 0.615 | 0.307 |

## F1 macro par langue : Classifieur seul

| Champ | fr (n=50) | ar (n=25) | darija_ar (n=13) | darija_latn (n=12) | Écart max |
|---|---|---|---|---|---|
| theme | 0.754 | 0.498 | 0.167 | 0.321 | 0.587 |
| urgency | 0.678 | 0.636 | 0.255 | 0.615 | 0.423 |
| service | 0.584 | 0.365 | 0.224 | 0.333 | 0.360 |
| sentiment | 0.773 | 0.685 | 0.849 | 0.229 | 0.620 |

## F1 macro par langue : Hybride

| Champ | fr (n=50) | ar (n=25) | darija_ar (n=13) | darija_latn (n=12) | Écart max |
|---|---|---|---|---|---|
| theme | 0.807 | 0.794 | 0.725 | 0.771 | 0.082 |
| urgency | 0.959 | 0.958 | 0.742 | 0.348 | 0.611 |
| service | 0.851 | 0.758 | 0.548 | 0.750 | 0.303 |
| sentiment | 0.923 | 0.820 | 0.778 | 0.497 | 0.426 |

Les effectifs par langue sont faibles : un seul cas déplace nettement le score.

## Matrices de confusion (hybride)

Lignes : vérité. Colonnes : prédiction.

### theme

| | administration | dechets | eau_assainissement | eclairage_public | nuisances | transport | urbanisme | voirie |
|---|---|---|---|---|---|---|---|---|
| **administration** | 12 | · | · | · | · | · | · | 1 |
| **dechets** | · | 12 | · | · | · | · | · | · |
| **eau_assainissement** | · | · | 14 | · | · | · | · | · |
| **eclairage_public** | · | · | · | 13 | · | · | · | · |
| **nuisances** | · | · | · | · | 12 | · | 1 | · |
| **transport** | · | · | · | · | · | 3 | · | 9 |
| **urbanisme** | 6 | · | · | · | · | · | 5 | · |
| **voirie** | · | · | · | · | · | · | · | 12 |

### urgency

| | faible | haute | moyenne |
|---|---|---|---|
| **faible** | 24 | 1 | 3 |
| **haute** | · | 33 | 4 |
| **moyenne** | 2 | 4 | 29 |

### service

| | eau_assainissement | eclairage | etat_civil_accueil | police_administrative | proprete | travaux_voirie | urbanisme |
|---|---|---|---|---|---|---|---|
| **eau_assainissement** | 14 | · | · | · | · | · | · |
| **eclairage** | · | 13 | · | · | · | · | · |
| **etat_civil_accueil** | · | · | 12 | · | · | 1 | · |
| **police_administrative** | · | · | · | 13 | 4 | · | 4 |
| **proprete** | · | · | · | 4 | 10 | · | · |
| **travaux_voirie** | · | · | · | 1 | · | 13 | · |
| **urbanisme** | · | · | 6 | · | · | · | 5 |

### sentiment

| | en_colere | mecontent | neutre |
|---|---|---|---|
| **en_colere** | 30 | 2 | 1 |
| **mecontent** | 2 | 24 | 7 |
| **neutre** | 2 | 3 | 29 |

## Analyse a posteriori (non officielle)

**Ces chiffres ne sont pas les scores officiels.** Calculés après lecture des erreurs du gold, ils n'ont servi à aucun réglage : prompt, guide et poids sont restés inchangés.

Pour trois concepts, la règle d'annotation est discutable et le modèle choisit systématiquement l'autre réponse défendable :

| Concept | Réponse du guide | Autre réponse défendable |
|---|---|---|
| Passage piéton devant une école | thème transport | thème voirie |
| Note de renseignements urbanistiques | thème et service urbanisme | thème administration, service etat_civil_accueil |
| Atelier bruyant | service police_administrative | service urbanisme |

| Champ | F1 officiel (hybride) | F1 en acceptant les deux réponses |
|---|---|---|
| theme | 0.804 | 0.980 |
| urgency | 0.862 | 0.862 |
| service | 0.798 | 0.913 |
| sentiment | 0.829 | 0.829 |

**Pourquoi le classifieur seul est faible** : par construction du split, les situations du test (concepts) ne sont jamais vues à l'entraînement. Avec 300 exemples, la régression logistique sur embeddings reconnaît des situations proches de celles qu'elle a apprises, mais généralise mal à des situations nouvelles ; le LLM, lui, s'appuie sur les définitions du prompt.

## Erreurs de l'hybride par concept

| Champ | Concept | Vérité → prédiction | Cas |
|---|---|---|---|
| theme | tra_passage_pieton | transport → voirie | 9 |
| theme | urb_note_renseignement | urbanisme → administration | 6 |
| theme | nui_atelier_bruyant | nuisances → urbanisme | 1 |
| theme | adm_legalisation | administration → voirie | 1 |
| urgency | ecl_poteau_penche | haute → moyenne | 3 |
| urgency | nui_atelier_bruyant | faible → moyenne | 2 |
| urgency | eau_coupure | moyenne → haute | 2 |
| urgency | urb_etage_illegal | moyenne → haute | 1 |
| urgency | tra_bus_surcharge | moyenne → faible | 1 |
| urgency | urb_note_renseignement | moyenne → faible | 1 |
| urgency | ecl_rue_non_equipee | faible → moyenne | 1 |
| urgency | adm_file_attente | moyenne → haute | 1 |
| urgency | voi_affaissement | haute → moyenne | 1 |
| urgency | voi_vehicule_abandonne | faible → haute | 1 |
| service | urb_note_renseignement | urbanisme → etat_civil_accueil | 6 |
| service | nui_atelier_bruyant | police_administrative → urbanisme | 4 |
| service | dec_brulage | police_administrative → proprete | 4 |
| service | nui_moustiques | proprete → police_administrative | 3 |
| service | dec_depotoir_sauvage | proprete → police_administrative | 1 |
| service | tra_passage_pieton | travaux_voirie → police_administrative | 1 |
| service | adm_legalisation | etat_civil_accueil → travaux_voirie | 1 |
| sentiment | ecl_poteau_penche | mecontent → neutre | 2 |
| sentiment | voi_vehicule_abandonne | neutre → mecontent | 2 |
| sentiment | tra_bus_surcharge | en_colere → mecontent | 1 |
| sentiment | dec_depotoir_sauvage | mecontent → neutre | 1 |
| sentiment | tra_bus_surcharge | neutre → mecontent | 1 |
| sentiment | adm_file_attente | mecontent → neutre | 1 |
| sentiment | nui_atelier_bruyant | mecontent → neutre | 1 |
| sentiment | urb_note_renseignement | en_colere → mecontent | 1 |
| sentiment | ecl_poteau_penche | neutre → en_colere | 1 |
| sentiment | urb_etage_illegal | mecontent → neutre | 1 |
| sentiment | tra_passage_pieton | mecontent → en_colere | 1 |
| sentiment | dec_brulage | neutre → en_colere | 1 |
| sentiment | adm_legalisation | mecontent → neutre | 1 |
| sentiment | ecl_poteau_penche | en_colere → neutre | 1 |
| sentiment | nui_atelier_bruyant | mecontent → en_colere | 1 |

## Erreurs commentées par la relecture du gold

24 des 68 erreurs (champ × cas) sont expliquées par un commentaire de la relecture : autre réponse défendable d'un concept ambigu, ou étiquette corrigée. Les erreurs marquées *(sans lien)* touchent un cas commenté, mais un autre champ que celui du commentaire. Les commentaires ont été écrits sur le gold, pas sur les prédictions : ils aident à lire les erreurs, sans servir au réglage.

| Cas | Langue | Erreurs (vérité → prédiction) | Commentaire de la relecture |
|---|---|---|---|
| R-0006 | darija_ar | theme : nuisances → urbanisme *(sans lien)*, urgency : faible → moyenne *(sans lien)*, service : police_administrative → urbanisme | concept ambigu pour le service : police administrative ou urbanisme (règle du guide : police_administrative) |
| R-0008 | darija_ar | urgency : haute → moyenne | poteau sur le point de tomber |
| R-0009 | ar | service : police_administrative → urbanisme | concept ambigu pour le service : police administrative ou urbanisme (règle du guide : police_administrative) |
| R-0057 | ar | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0080 | ar | theme : urbanisme → administration, service : urbanisme → etat_civil_accueil | concept ambigu : urbanisme ou administration (règle du guide : urbanisme) |
| R-0084 | darija_latn | urgency : faible → moyenne *(sans lien)* | concept ambigu pour le service : police administrative ou urbanisme (règle du guide : police_administrative) |
| R-0091 | fr | theme : urbanisme → administration, urgency : moyenne → faible *(sans lien)*, service : urbanisme → etat_civil_accueil | concept ambigu : urbanisme ou administration (règle du guide : urbanisme) |
| R-0163 | fr | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0173 | darija_latn | theme : urbanisme → administration, service : urbanisme → etat_civil_accueil, sentiment : en_colere → mecontent *(sans lien)* | concept ambigu : urbanisme ou administration (règle du guide : urbanisme) |
| R-0184 | fr | service : proprete → police_administrative *(sans lien)* | exagération du citoyen (moustiques) : laissé haute car le texte l'affirme ; limite à discuter |
| R-0204 | ar | sentiment : neutre → en_colere *(sans lien)* | poteau sur le point de tomber |
| R-0247 | ar | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0256 | darija_ar | theme : transport → voirie, service : travaux_voirie → police_administrative *(sans lien)*, sentiment : mecontent → en_colere *(sans lien)* | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0324 | fr | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0325 | fr | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0400 | fr | theme : urbanisme → administration, service : urbanisme → etat_civil_accueil | concept ambigu : urbanisme ou administration (règle du guide : urbanisme) |
| R-0402 | fr | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0424 | fr | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0430 | fr | service : police_administrative → urbanisme | concept ambigu pour le service : police administrative ou urbanisme (règle du guide : police_administrative) |
| R-0459 | darija_ar | theme : urbanisme → administration, service : urbanisme → etat_civil_accueil | concept ambigu : urbanisme ou administration (règle du guide : urbanisme) |
| R-0484 | ar | theme : transport → voirie | concept ambigu : transport ou voirie (règle du guide : transport) |
| R-0493 | ar | service : police_administrative → urbanisme, sentiment : mecontent → en_colere *(sans lien)* | concept ambigu pour le service : police administrative ou urbanisme (règle du guide : police_administrative) |

Cas commentés mais correctement classés : 3 (R-0109, R-0116, R-0404).
