# AURA FLOW — règles officielles

Cette documentation est la référence de la stratégie AURA FLOW. Le moteur ne doit pas réintroduire les anciens scénarios A, B, C, D1, D2 ou D3 comme configurations indépendantes.

## Configuration unique

AURA FLOW utilise une seule configuration directionnelle : **H4 et M15 doivent être alignés**. Le H4 détermine le sens global. Le M15 ne peut pas créer une direction indépendante ni autoriser un trade opposé au H4.

Il existe seulement deux contextes d'exécution :
- prix dans une zone H4 ;
- prix hors d'une zone H4.

## H4 — direction et zones

1. Identifier le dernier BOS ou MSS H4 pour déterminer le sens global.
2. Repérer le dernier point de marché formé après ce BOS/MSS et avant le retracement.
3. Repérer le point structurel à l'origine du BOS/MSS.
4. Tracer Fibonacci entre ces points et distinguer Discount/Premium.
5. Retenir les FVG situés dans la partie Fibonacci correspondant au sens du marché.
6. Les zones H4 comprennent les FVG ainsi qualifiés et le niveau de liquidité à l'origine du BOS/MSS lorsqu'il est balayé puis réintégré.

## Contexte 1 — prix dans une zone H4

1. Attendre que le prix soit dans une zone H4 qualifiée.
2. Sur M15, attendre un MSS, ou un BOS qui intervient après un MSS, dans le sens H4.
3. Refaire l'analyse structurelle et Fibonacci sur M15, avec la même logique que sur H4.
4. Retenir les FVG M15 situés dans la bonne partie Fibonacci et le niveau de liquidité à l'origine du MSS/BOS M15 lorsqu'il est balayé puis réintégré.
5. Après le retour dans une zone M15 ou le balayage/réintégration du niveau concerné, descendre en M1.
6. Attendre un MSS M1 puis un BOS M1 distinct, dans le sens H4/M15.
7. Entrer seulement après cette confirmation.

## Contexte 2 — prix hors d'une zone H4

1. Conserver le sens global déterminé en H4.
2. Sur M15, identifier le dernier BOS dans ce même sens.
3. Tracer Fibonacci sur la structure M15 et sélectionner les FVG du bon côté, ainsi que le niveau de liquidité à l'origine du BOS lorsqu'il est balayé puis réintégré.
4. Attendre le retour du prix dans une zone M15 qualifiée.
5. Descendre en M1 et attendre un MSS puis un BOS distinct dans le sens H4.
6. Entrer seulement après cette confirmation.

## Règles de fidélité du moteur

- Les décisions structurelles sont prises à partir de bougies clôturées.
- Le MSS et le BOS M1 doivent être deux événements distincts et ordonnés.
- Aucun sweep M1 supplémentaire n'est exigé par cette configuration.
- Aucun chemin H4/M15 opposé n'est autorisé.
- Aucun filtre, délai maximal, seuil de distance ou règle de swing supplémentaire ne doit être ajouté sans validation explicite.
- La gestion du risque et des positions existante reste séparée de la logique de détection des setups.
