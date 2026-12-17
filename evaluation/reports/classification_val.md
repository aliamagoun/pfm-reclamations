# Évaluation du Trieur : val (80 cas)

Modèle : `qwen2.5:7b`, 6 exemples few-shot, 1.89 s par réclamation (LLM).
Poids du LLM dans la fusion, standard : theme 0.5, urgency 0.5, service 0.5, sentiment 0.2.
Poids du LLM dans la fusion, darija : theme 0.5, urgency 0.2, service 0.25, sentiment 0.2.

## F1 macro par champ

| Champ | LLM seul | Classifieur seul | Hybride | IC 95 % hybride | ≥ 0.85 |
|---|---|---|---|---|---|
| theme | 0.924 | 0.625 | 0.924 | 0.85 à 0.97 | oui |
| urgency | 0.790 | 0.451 | 0.759 | 0.65 à 0.85 | non |
| service | 0.921 | 0.461 | 0.921 | 0.84 à 0.98 | oui |
| sentiment | 0.777 | 0.682 | 0.815 | 0.72 à 0.89 | non |

## F1 macro par langue : LLM seul

| Champ | fr (n=40) | ar (n=20) | darija_ar (n=10) | darija_latn (n=10) | Écart max |
|---|---|---|---|---|---|
| theme | 1.000 | 1.000 | 0.771 | 0.433 | 0.567 |
| urgency | 0.902 | 1.000 | 0.445 | 0.410 | 0.590 |
| service | 1.000 | 1.000 | 0.757 | 0.448 | 0.552 |
| sentiment | 0.765 | 0.888 | 0.852 | 0.324 | 0.564 |

## F1 macro par langue : Classifieur seul

| Champ | fr (n=40) | ar (n=20) | darija_ar (n=10) | darija_latn (n=10) | Écart max |
|---|---|---|---|---|---|
| theme | 0.829 | 0.432 | 0.375 | 0.146 | 0.683 |
| urgency | 0.461 | 0.497 | 0.262 | 0.410 | 0.235 |
| service | 0.500 | 0.531 | 0.314 | 0.139 | 0.392 |
| sentiment | 0.742 | 0.623 | 0.541 | 0.611 | 0.201 |

## F1 macro par langue : Hybride

| Champ | fr (n=40) | ar (n=20) | darija_ar (n=10) | darija_latn (n=10) | Écart max |
|---|---|---|---|---|---|
| theme | 1.000 | 1.000 | 0.771 | 0.433 | 0.567 |
| urgency | 0.902 | 1.000 | 0.333 | 0.229 | 0.771 |
| service | 1.000 | 1.000 | 0.757 | 0.448 | 0.552 |
| sentiment | 0.800 | 0.950 | 0.852 | 0.404 | 0.546 |

Les effectifs par langue sont faibles : un seul cas déplace nettement le score.

## Matrices de confusion (hybride)

Lignes : vérité. Colonnes : prédiction.

### theme

| | administration | dechets | eau_assainissement | eclairage_public | nuisances | transport | urbanisme | voirie |
|---|---|---|---|---|---|---|---|---|
| **administration** | 10 | · | · | · | · | · | · | · |
| **dechets** | · | 10 | · | · | 1 | · | · | 1 |
| **eau_assainissement** | · | · | 13 | · | · | · | · | · |
| **eclairage_public** | · | · | 1 | 8 | · | · | · | · |
| **nuisances** | · | · | · | 1 | 8 | · | · | · |
| **transport** | · | · | · | · | · | 10 | · | · |
| **urbanisme** | · | 1 | · | · | · | · | 8 | · |
| **voirie** | · | 1 | · | · | · | · | · | 7 |

### urgency

| | faible | haute | moyenne |
|---|---|---|---|
| **faible** | 28 | 1 | 6 |
| **haute** | 3 | 11 | 3 |
| **moyenne** | 2 | 3 | 23 |

### service

| | eau_assainissement | eclairage | etat_civil_accueil | police_administrative | proprete | travaux_voirie | urbanisme |
|---|---|---|---|---|---|---|---|
| **eau_assainissement** | 13 | · | · | · | · | · | · |
| **eclairage** | 1 | 8 | · | · | · | · | · |
| **etat_civil_accueil** | · | · | 10 | · | · | · | · |
| **police_administrative** | · | 1 | · | 18 | · | · | · |
| **proprete** | · | · | · | 1 | 10 | 1 | · |
| **travaux_voirie** | · | · | · | · | 1 | 7 | · |
| **urbanisme** | · | · | · | · | 1 | · | 8 |

### sentiment

| | en_colere | mecontent | neutre |
|---|---|---|---|
| **en_colere** | 21 | 5 | 1 |
| **mecontent** | · | 22 | 4 |
| **neutre** | 1 | 4 | 22 |

## Erreurs de l'hybride par concept

| Champ | Concept | Vérité → prédiction | Cas |
|---|---|---|---|
| theme | urb_empietement | urbanisme → dechets | 1 |
| theme | ecl_allume_jour | eclairage_public → eau_assainissement | 1 |
| theme | voi_piste_non_goudronnee | voirie → dechets | 1 |
| theme | dec_animal_mort | dechets → nuisances | 1 |
| theme | dec_animal_mort | dechets → voirie | 1 |
| theme | nui_chiens_errants | nuisances → eclairage_public | 1 |
| urgency | eau_facture_anormale | faible → moyenne | 3 |
| urgency | adm_certificat_residence | haute → faible | 2 |
| urgency | ecl_allume_jour | faible → moyenne | 2 |
| urgency | dec_animal_mort | haute → moyenne | 2 |
| urgency | tra_abribus_casse | moyenne → haute | 1 |
| urgency | voi_piste_non_goudronnee | moyenne → faible | 1 |
| urgency | urb_empietement | faible → moyenne | 1 |
| urgency | nui_chiens_errants | haute → moyenne | 1 |
| urgency | urb_empietement | faible → haute | 1 |
| urgency | adm_certificat_residence | moyenne → faible | 1 |
| urgency | urb_empietement | moyenne → haute | 1 |
| urgency | dec_animal_mort | moyenne → haute | 1 |
| urgency | nui_chiens_errants | haute → faible | 1 |
| service | urb_empietement | urbanisme → proprete | 1 |
| service | ecl_allume_jour | eclairage → eau_assainissement | 1 |
| service | voi_piste_non_goudronnee | travaux_voirie → proprete | 1 |
| service | dec_animal_mort | proprete → police_administrative | 1 |
| service | dec_animal_mort | proprete → travaux_voirie | 1 |
| service | nui_chiens_errants | police_administrative → eclairage | 1 |
| sentiment | ecl_allume_jour | mecontent → neutre | 2 |
| sentiment | eau_facture_anormale | en_colere → mecontent | 2 |
| sentiment | nui_chiens_errants | neutre → mecontent | 2 |
| sentiment | voi_piste_non_goudronnee | en_colere → mecontent | 2 |
| sentiment | eau_facture_anormale | neutre → mecontent | 2 |
| sentiment | ecl_allume_jour | en_colere → neutre | 1 |
| sentiment | ecl_allume_jour | en_colere → mecontent | 1 |
| sentiment | adm_certificat_residence | neutre → en_colere | 1 |
| sentiment | eau_facture_anormale | mecontent → neutre | 1 |
| sentiment | urb_empietement | mecontent → neutre | 1 |
