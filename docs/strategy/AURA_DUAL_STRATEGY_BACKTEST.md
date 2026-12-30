# AURA PRICE ACTION — règles officielles du moteur

AURA PRICE ACTION est une seule stratégie H4 → M15 → M3. H4 et M15 doivent être alignés. Les décisions utilisent uniquement des bougies clôturées. Les mêmes règles d'ancrage structurel Fibonacci s'appliquent séparément à H4 et à M15.

## Structure H4 et zones

1. Identifier le dernier BOS H4 : il fixe la direction.
2. Repérer la résistance devenue support (BUY) ou le support devenu résistance (SELL).
3. Repérer le dernier swing low structurel avant l'impulsion qui a créé le BOS haussier, ou le dernier swing high structurel avant l'impulsion qui a créé le BOS baissier.
4. Pour un BOS haussier, mesurer l'impulsion entre ce swing low et l'ancien swing high cassé par le BOS; pour un BOS baissier, entre ce swing high et l'ancien swing low cassé.
5. Utiliser le niveau 50 % de cette impulsion comme frontière Premium/Discount, puis qualifier séparément les niveaux structurels candidats. Ne pas remplacer l'ancrage BOS par un sommet/creux formé plus tard avant le MSS.

## Contexte dans la zone H4

1. Attendre le retest d'une zone H4 qualifiée.
2. Après ce retest, attendre le dernier BOS M15 dans le sens H4.
3. Sur cette structure M15, identifier la résistance devenue support / le support devenu résistance et le dernier swing qui a créé le BOS.
4. Appliquer Fibonacci aux deux niveaux et conserver ceux qui sont du bon côté.
5. Attendre le retour du prix dans l'une des zones M15 retenues.

## Contexte hors de la zone H4

1. Garder le dernier BOS H4 comme référence directionnelle.
2. Identifier le dernier BOS M15 clôturé, postérieur au BOS H4 et aligné avec lui.
3. Retenir les deux niveaux M15 : structure cassée devenue support/résistance et swing à l'origine du BOS.
4. Appliquer Fibonacci aux deux niveaux et attendre le retour du prix dans l'une des zones M15 qualifiées.

Après un retest H4 suivi d'une sortie complète de la zone, le contexte devient hors zone H4. Les deux contextes appartiennent à la même stratégie.

## Biseau M3 et entrée

- BUY : biseau descendant et cassure haussière de sa trendline.
- SELL : biseau ascendant et cassure baissière de sa trendline.
- Un biseau valide exige au minimum deux sommets confirmés et deux creux confirmés.
- La cassure doit être réelle : clôture M3 de l'autre côté de la trendline.
- La bougie de cassure est la référence. Deux timings d'entrée sont autorisés dans le plan :
  1. entrée à la clôture de la première bougie M3 complète qui suit la cassure;
  2. entrée à la clôture de la deuxième bougie M3 complète qui suit la cassure.
- Les deux timings sont testés séparément sur les mêmes historiques.
- BUY : stop sous le dernier creux confirmé du biseau. SELL : stop au-dessus du dernier sommet confirmé.
- Objectif fixe : 3R depuis le prix réel d'entrée.
- Break-even à 1R, fermeture de 50 % à 2R, solde à 3R.
- Arrêter les nouvelles entrées de la journée après trois stop-loss consécutifs.

## Réserves de mesure

Paramètres techniques visibles dans les rapports : le détecteur M3 PRICE ACTION examine une fenêtre locale de 60 bougies M3; le stop est placé un tick XAUUSD (0,01) au-delà du dernier swing confirmé. Ces paramètres techniques doivent être distingués des règles de configuration fournies par le trader.



Le niveau exact de Fibonacci utilisé pour séparer Discount et Premium doit rester identifiable dans les paramètres et les rapports. La convention 50 % est celle actuellement codée; elle ne doit pas être présentée comme une précision expressément confirmée si le trader ne l'a pas spécifiée.

Les résultats calculés à partir de données XAUUSD bid OHLC, sans historique ask/bid complet et sans coûts broker vérifiés, sont des résultats bruts avant coûts d'exécution.
