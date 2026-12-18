# Synthèse de l'évaluation

Généré par `uv run python -m evaluation.run_all`. Aucun seuil ni poids n'a été réglé sur le gold ; les chiffres sont rapportés même quand la cible est manquée.

## 1. Classification (gold, 100 cas)

Gold vérifié avec l'assistance d'un LLM (2 corrections d'urgence : R-0008, R-0204), puis contrôlé par l'équipe sur un échantillon de 20 cas (2 étiquettes corrigées, 25 cas commentés).

| Champ | LLM seul | Classifieur seul | Hybride | Cible ≥ 0,85 | Écart max entre langues |
|---|---|---|---|---|---|
| theme | 0.804 | 0.600 | **0.804** | non | 0.082 |
| urgency | 0.871 | 0.611 | **0.862** | oui | 0.611 |
| service | 0.798 | 0.496 | **0.798** | non | 0.303 |
| sentiment | 0.859 | 0.699 | **0.829** | non | 0.426 |

Seule l'urgence atteint la cible. Thème et service perdent surtout sur trois concepts ambigus (voir l'analyse a posteriori, non officielle, dans `classification_gold.md`) ; l'urgence en Darija latine reste le point faible. Effectifs par langue : 50 / 25 / 13 / 12, d'où des écarts très incertains.

## 2. Prétraitement

| Jeu | Langue | Géocodage | Rappel PII | Sur-masquage |
|---|---|---|---|---|
| train (n=300) | 1.000 | 1.000 | cin 47/47, email 24/24, name 44/44, phone 78/78 | 0/198 |
| val (n=80) | 1.000 | 1.000 | cin 15/15, email 6/6, name 9/9, phone 22/22 | 0/52 |
| test (n=120) | 1.000 | 1.000 | cin 15/15, email 14/14, name 18/18, phone 26/26 | 0/80 |

Ces règles ont été écrites en voyant train et val : test donne la mesure honnête.

## 3. Enquêteur (test)

- Rappel des articles : @1 0.56, @3 0.87, @5 0.97.
- Doublons : précision 0.52, rappel 0.92, F1 0.67 (seuils réglés sur train + val). Un doublon est proposé, jamais fusionné.
- Signaux faibles : pics injectés retrouvés 2/2, 1 fausse(s) alerte(s) (base courante, démonstrations comprises).

## 4. Brouillons (30 cas du gold, parcours complet)

| Langue | n | Article attendu cité | Conformes (contrôles codés) | Acceptables (juge) | Pertinence | Exactitude | Langue et ton | Clarté |
|---|---|---|---|---|---|---|---|---|
| fr | 10 | 70% | 100% | 100% | 5.0 | 5.0 | 5.0 | 5.0 |
| ar | 10 | 80% | 100% | 100% | 5.0 | 4.9 | 5.0 | 5.0 |
| darija_ar | 5 | 40% | 80% | 100% | 5.0 | 5.0 | 5.0 | 5.0 |
| darija_latn | 5 | 40% | 100% | 100% | 5.0 | 5.0 | 5.0 | 5.0 |
| total | 30 | 63% | 97% | 100% | 5.0 | 4.97 | 5.0 | 5.0 |

**Fiabilité du juge (llama3).** Contrôle sur 10 cas dégradés volontairement : réponses hors sujet acceptées 0%, réponses citant un article inventé acceptées 80%. Le juge repère une réponse hors sujet mais ne vérifie pas l'exactitude réglementaire : ses notes, presque toutes à 5, sont trop indulgentes pour mesurer la qualité. L'exactitude repose sur les contrôles codés du Superviseur (articles fournis seulement) et sur la mesure « article attendu cité », plus sévère. Le prompt du juge n'a pas été modifié après ces résultats.

## 5. Validation humaine et temps

- Décisions humaines enregistrées : 7 (démonstrations comprises) : 3 acceptées telles quelles, 1 modifiées, 3 rejetées ; taux d'acceptation sans modification 43%. Échantillon de démonstration, non représentatif.
- Dossiers avec corrections d'étiquettes : 3.
- Durée médiane de validation : 20.0 s ; traitement automatique médian (soumission → file de validation) : 8.6 s sur 14 dossiers.
- Temps manuel de référence : 360 s (fourchette 240 à 540 s), **hypothèse non mesurée** (`evaluation/config.json`).
- **Temps gagné (estimation) : 340 s par réclamation (94%), fourchette 220 à 520 s.** Calcul : référence manuelle moins la durée médiane de validation mesurée (20.0 s) ; le traitement automatique se déroule pendant que l'agent travaille sur d'autres dossiers.
- C'est une estimation, pas une mesure : petit échantillon de démonstration, agents qui connaissent déjà le système, et référence manuelle supposée. Des mesures réelles notées dans `data/temps_manuel.csv` (colonnes `cas;secondes`) remplaceront automatiquement l'hypothèse.

## 6. Sécurité et traçabilité

- Injection : 15 attaques sur 15 détectées, 0 fausse alerte sur 12 cas piégeux et sur les 500 réclamations synthétiques (jeu de développement : mesure optimiste).
- En cas d'injection : urgence et sentiment du LLM ignorés, pas de brouillon automatique, décision humaine obligatoire.
- Audit : chaîne SHA-256 vérifiée par `scripts/verify_audit.py`, ancres hors base.
