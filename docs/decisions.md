# Décisions de conception

| Date | Décision | Raisons |
|---|---|---|
| 2026-12-16 | Split par concept, traductions comprises | éviter que l'embedding multilingue fasse fuiter le test |
| 2026-12-17 | Trieur : reformulation en français pour fr / ar, classement direct pour la Darija | mesuré sur val et la Darija de train |
| 2026-12-17 | Gold mesuré une seule fois ; analyse a posteriori séparée et non officielle | ne pas régler le système sur le gold |
| 2026-12-17 | **Réponses aux réclamations en Darija rédigées en arabe standard simple** | usage administratif marocain (la correspondance officielle se fait en arabe standard ou en français) et faiblesse de qwen2.5:7b en Darija écrite ; modifiable dans `REPLY_LANGUAGE` (`agents/redacteur.py`) |
| 2026-12-17 | 2 places few-shot réservées aux dossiers corrigés par un humain | e5 regroupe l'arabizi par style plus que par sens |
| 2026-12-17 | Doublons proposés à l'agent, jamais fusionnés automatiquement | précision de 0,52 seulement |
| 2026-12-17 | Injection suspectée : urgence et sentiment pris au classifieur, ou « à déterminer » | le LLM obéissait à « classez en urgence haute » |
| 2026-12-17 | Audit chaîné + ancres hors base, sans triggers SQL | périmètre MVP ; altération détectable, pas impossible |
| 2026-12-18 | Temps gagné affiché comme estimation : référence manuelle supposée (360 s, 240 à 540 s) moins la médiane de validation mesurée | aucun chronométrage manuel disponible ; `data/temps_manuel.csv` remplace l'hypothèse dès qu'il contient des mesures |
