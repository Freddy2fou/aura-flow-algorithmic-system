# AURA FLOW — règles officielles du moteur

AURA FLOW est une seule stratégie directionnelle H4 → M15 → M1. H4 et M15 doivent être alignés. Le moteur n'utilise que des bougies clôturées.

## Direction et zones H4

1. Identifier le dernier BOS ou MSS H4 : il fixe la direction.
2. Repérer le point structurel formé après ce BOS/MSS et avant le retracement, ainsi que le point structurel à l'origine du BOS/MSS.
3. Tracer Fibonacci entre ces points pour distinguer Discount et Premium.
4. Retenir les FVG situés du côté correspondant à la direction.
5. Retenir aussi le niveau de liquidité à l'origine du BOS/MSS lorsqu'il est balayé puis réintégré.

## Prix dans une zone H4

1. Attendre le retour du prix dans une zone H4 qualifiée.
2. Sur M15, attendre un MSS dans le sens H4, ou un BOS distinct qui intervient après un MSS dans ce même sens.
3. Appliquer à la structure M15 la même logique Fibonacci, FVG et liquidité d'origine.
4. Attendre le retour dans une zone M15 qualifiée ou le balayage/réintégration du niveau de liquidité d'origine.
5. Sur M1, attendre un MSS puis un BOS distinct, tous deux dans le sens H4/M15.
6. Entrer uniquement après la confirmation M1 complète.

## Prix hors d'une zone H4

1. Conserver la direction du dernier BOS/MSS H4.
2. Sur M15, identifier le dernier BOS clôturé dans cette même direction et postérieur au dernier événement H4.
3. Appliquer à cette structure M15 la même logique Fibonacci, FVG et liquidité d'origine.
4. Attendre le retour du prix dans une zone M15 qualifiée ou le balayage/réintégration du niveau de liquidité d'origine.
5. Sur M1, attendre un MSS puis un BOS distinct dans le sens H4/M15.
6. Entrer uniquement après la confirmation M1 complète.

## Paramètres d'implémentation à rendre visibles

- Le moteur utilise actuellement l'équilibre Fibonacci de 50 % pour séparer Discount et Premium. Cette convention est standard, mais le seuil numérique n'a pas été explicitement formulé dans les instructions du trader.

## Gestion et fidélité

- Le MSS et le BOS M1 sont deux événements distincts et ordonnés.
- Aucun sweep M1 supplémentaire n'est exigé.
- Aucun délai maximal, seuil de distance ou filtre structurel supplémentaire n'est ajouté.
- Break-even à 1R.
- Fermer 50 % à 2R.
- Gérer le solde jusqu'à 3R ou la cible structurelle, selon la première atteinte; la cible structurelle doit être au minimum à 2R.
- Arrêter les nouvelles entrées de la journée après trois stop-loss consécutifs.
- La gestion des positions reste distincte de la détection des configurations.
