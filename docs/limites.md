# Biais, limites et risques

## Données
- **Synthétiques** : 48 situations, écrites par l'équipe, avec bruit par règles. Les vraies
  réclamations sont plus longues, plus ambiguës, mélangent les langues. Un score obtenu ici ne
  garantit pas la performance réelle.
- Gold de 100 cas, vérifié avec l'assistance d'un LLM (2 corrections d'urgence : R-0008,
  R-0204), sans contrôle humain systématique : des erreurs d'étiquette peuvent subsister.
- Un défaut du générateur a été trouvé à la relecture (un poteau « sur le point de tomber »
  pouvait recevoir l'urgence moyenne) ; d'autres peuvent exister.

## Biais de classification
- Écart entre langues : l'urgence en Darija latine (arabizi) est mal reconnue par le LLM
  (F1 0,35 sur 12 cas), le classifieur compense en partie. Risque : des urgences réelles écrites
  en arabizi passées en priorité basse. Atténuation : point d'attention en cas de faible
  confiance, et validation humaine de chaque dossier.
- Les embeddings e5 regroupent l'arabizi par style plus que par sens : les exemples few-shot sont
  moins pertinents pour ces textes.
- Trois règles d'annotation discutables (passage piéton, note de renseignements urbanistiques,
  atelier bruyant) font perdre l'essentiel des points sur le thème et le service.
- Le sentiment n'influence aucune décision (il est affiché, pas utilisé pour trier la file) :
  un citoyen qui s'exprime avec colère n'est pas traité avant un autre. À conserver si le système
  évolue.

## Brouillons
- 63 % des brouillons citent l'article attendu ; un agent doit vérifier la référence.
- Les réponses à la Darija sont en arabe standard (choix documenté dans `decisions.md`).
- Le juge llama3 accepte 80 % des réponses citant un article inventé : ses notes ne mesurent
  pas l'exactitude.

## Système
- Doublons : précision 0,52 ; la moitié des propositions sont fausses, d'où la règle de ne
  jamais fusionner automatiquement.
- Détection d'injection par motifs : contournable par une reformulation inédite. La validation
  humaine reste le dernier rempart.
- Audit à altération détectable, pas immuable : un administrateur de la base peut réécrire la
  chaîne ; les ancres conservées hors base le révèlent, à condition de les vérifier.
- Machine unique : le PC héberge la base, les modèles et l'API ; s'il s'arrête, le site ne
  fonctionne plus.
- Le classifieur n'est pas réentraîné avec les corrections humaines ; seules les 2 places
  few-shot en profitent.
- Temps gagné : **estimation**, pas une mesure. La référence manuelle (360 s, fourchette 240
  à 540 s) est une hypothèse de `evaluation/config.json` ; la durée de validation vient de
  quelques décisions de démonstration prises par des agents qui connaissent le système.
  Des chronométrages réels dans `data/temps_manuel.csv` remplacent l'hypothèse.
