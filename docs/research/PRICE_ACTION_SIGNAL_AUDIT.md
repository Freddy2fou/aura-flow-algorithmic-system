# AURA PRICE ACTION — audit du signal et plan de diagnostic

Date : 2026-12-24  
Branche : `research/aura-price-action-edge-lab`  
Nature : audit de code; aucune règle de trading modifiée.

## Ce qui est confirmé dans le code actuel

1. Le lanceur construit les bougies M3 uniquement à partir de trois bougies M1 consécutives.
2. L'évaluation du signal est déclenchée à la clôture d'une bougie M3.
3. Les données H4, M15 et M3 transmises au signal sont coupées aux dernières bougies entièrement clôturées avant l'instant de décision.
4. Les pivots sont confirmés avec deux bougies à droite; `detect_market_structure` ne les rend disponibles qu'à partir de leur confirmation.
5. Après le breakout M3, le lanceur attend la clôture de la bougie M3 suivante, rejette le setup si le stop est invalidé ou si l'objectif de référence est déjà atteint, puis transmet au moteur le prix de clôture M3 suivant comme prix d'entrée.
6. Le moteur recalcule l'objectif fixe de 3R à partir du prix d'entrée réel quand `target_r=3`.
7. Le ledger ne présente aucun chevauchement de trades ni timestamp d'entrée dupliqué dans la baseline 2020–2024.

Ces éléments sont cohérents avec la règle de référence d'entrée à la clôture de la bougie M3 immédiatement suivante. Ils ne remplacent pas un test de non-lookahead indépendant sur toutes les séquences historiques.

## Limites de diagnostic identifiées

Le détecteur M3 utilise une régression sur les quatre derniers sommets et les quatre derniers creux confirmés d'une fenêtre de 60 bougies. Il vérifie la convergence, l'apex futur et le type de biseau directionnel, mais le ledger actuel n'enregistre pas suffisamment la géométrie pour savoir quelles formations sont responsables des pertes.

Variables à instrumenter sans les transformer en filtres :
- pente de la borne haute et de la borne basse;
- largeur du biseau à la dernière bougie et largeur au début de la fenêtre de formation;
- distance temporelle jusqu'à l'apex;
- âge de la formation en bougies M3;
- nombre et horodatages des pivots retenus;
- distance du close de breakout à la borne cassée, en prix et en fraction de largeur;
- taille du stop en prix et en ATR M3;
- déplacement déjà consommé entre le niveau de retest et le breakout;
- délai entre retest M15 et breakout M3.

Le ledger actuel contient déjà le chemin H4/M15, la source du retest, le type de biseau, les derniers pivots et la cible 3R; il ne contient pas ces mesures géométriques.

## Hypothèses à ne pas adopter sans test

- Les retests `BROKEN_LEVEL` et `BOS_ORIGIN` ont des résultats différents dans le même échantillon, mais la seconde catégorie est beaucoup plus nombreuse. Aucun choix ne doit être fait sur cette seule comparaison.
- Le chemin M15 hors zone H4 concentre davantage de pertes absolues, mais il concentre aussi la majorité des trades.
- L'année 2023 est positive et les autres années sont négatives; un filtre d'année ou de régime ne doit pas être construit à partir de cette observation seule.
- Les fenêtres d'entrée tardive de 3/5/7/10 bougies restent non testées et ne doivent pas être introduites avant l'audit du signal et l'instrumentation.

## Prochaine expérience autorisée

Ajouter uniquement des champs de diagnostic au résultat du détecteur et au ledger, sans changer :
- les conditions d'éligibilité H4/M15;
- les critères de biseau;
- le breakout;
- l'entrée à la clôture M3 suivante;
- le stop sous/au-dessus du dernier pivot confirmé;
- le BE à 1R, le partiel de 50 % à 2R et la cible finale 3R.

Relancer le même backtest et vérifier que les colonnes historiques existantes et les résultats R restent strictement identiques. Si le résultat change, interrompre l'analyse et rechercher une régression avant toute expérience de filtre.


## Instrumentation ajoutée — 24 décembre 2026

Commit code : `a9ea4f6a11197b40c41b3b320a50aa06a8b75346`.

Le détecteur renvoie désormais, à titre purement descriptif, les pentes haute/basse, largeur actuelle et initiale, ratio de largeur, âge de formation, distance à l'apex, distance du breakout à la borne, fraction de largeur dépassée, nombre de pivots utilisés et distance du stop en prix. Ces valeurs sont transmises au `TradeManager` et écrites dans le ledger.

Aucun de ces champs n'est utilisé dans une condition d'entrée ou de sortie. Les critères d'éligibilité, l'entrée M3 suivante, le stop, le BE, le partiel et la cible 3R restent inchangés.

La suite complète de tests automatisés a réussi sur ce commit : 421 tests, résultat `OK`. Un test synthétique confirme aussi les métriques de géométrie d'un biseau convergent. Le backtest complet 2020–2024 est encore en cours; le rapport de baseline ne doit être remplacé qu'après vérification que les 1 974 trades et leur résultat R restent identiques, avec les nouvelles colonnes présentes.
