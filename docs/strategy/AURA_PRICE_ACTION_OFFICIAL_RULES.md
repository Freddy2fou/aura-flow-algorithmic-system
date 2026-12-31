# AURA PRICE ACTION — règles officielles

Version de travail : 31 décembre 2026  
Marché de référence des backtests : XAUUSD  
Ordre d'analyse : H4 → M15 → M3

Ce document décrit AURA PRICE ACTION. Il ne décrit pas AURA FLOW.

## 1. Principe général

La direction est déterminée sur H4. Le M15 construit le niveau de retest cohérent avec le contexte H4. Le M3 fournit le déclencheur d'entrée.

Le moteur ne doit pas inventer de confirmation supplémentaire et ne doit pas retarder l'entrée après la cassure du biseau.

## 2. Contexte H4

1. Détecter la structure H4 et déterminer le sens de travail à partir du dernier événement structurel pertinent : BOS ou MSS.
2. Construire les niveaux/zones H4 à partir des niveaux structurels associés au BOS ou au retournement BOS → MSS.
3. Évaluer séparément les niveaux candidats avec Premium/Discount. Conserver les niveaux qui respectent le côté valide du range :
   - contexte haussier : Discount pour les supports ;
   - contexte baissier : Premium pour les résistances.
4. Une réaction H4 est le retour du prix dans une zone H4 qualifiée. Cette réaction peut avoir lieu avant que le MSS M15 ne se forme.

**Point important :** le MSS M15 n'a pas besoin de se produire à l'intérieur de la zone H4. Il peut apparaître après que le H4 a réagi et que le prix a déjà quitté la zone. La bougie M15 du MSS n'a pas à chevaucher physiquement la zone H4.

## 3. Configuration 1 — réaction H4, puis retournement M15

Pour un BUY :

1. H4 présente un contexte haussier ou une réaction haussière qualifiée depuis une zone de support H4.
2. Après cette réaction H4, attendre sur M15 la séquence structurelle : dernier BOS baissier, puis MSS haussier.
3. Identifier le niveau de support M15 au niveau de cassure du dernier BOS baissier précédant le MSS haussier.
4. Vérifier le côté Discount selon le calcul Premium/Discount appliqué à la structure M15.
5. Tracer ce niveau comme zone de support M15 et attendre le retour du prix.
6. Lorsque le prix revient dans la zone M15, passer à l'analyse M3.

Pour un SELL, appliquer le miroir :
- réaction baissière H4 depuis une zone de résistance H4 ;
- dernier BOS haussier M15, puis MSS baissier ;
- résistance M15 au niveau de cassure de ce dernier BOS haussier ;
- validation Premium ;
- attendre le retour du prix dans la zone M15.

La bougie du MSS M15 peut donc être hors de la zone H4 : c'est la réaction préalable du H4 qui rattache le setup au contexte H4, pas un chevauchement de bougies.

## 4. Configuration 2 — setup M15 hors réaction H4

Lorsque le contexte ne présente pas de réaction H4 qualifiée pour la séquence de retournement M15, le moteur utilise le dernier BOS M15 dans le sens de la direction H4.

Il construit le niveau M15 de retest à partir de la structure du BOS, le filtre avec Premium/Discount, puis attend le retour du prix avant de passer au M3.

Cette configuration reste alignée avec la direction H4. Elle ne permet pas de prendre un setup M15 contraire au H4.

## 5. Déclencheur M3

Après le retour du prix dans la zone M15 :

- BUY : rechercher un biseau descendant et attendre sa cassure haussière.
- SELL : rechercher un biseau ascendant et attendre sa cassure baissière.
- Le biseau doit contenir au minimum deux sommets et deux creux confirmés. Trois sommets ou trois creux sont acceptés ; il ne faut pas imposer exactement deux pivots ni exiger quatre pivots.
- Les lignes de tendance prennent en compte les corps et les mèches.
- La confirmation est une clôture du corps au-delà de la ligne de cassure.
- L'entrée se fait à la clôture de la bougie M3 qui confirme la cassure.
- Extension maximale autorisée par rapport au point de cassure : 0,5R.
- Aucune confirmation M30 n'est requise.
- Aucune règle d'attente de 1 à 5 bougies M3 après la cassure ne doit être réintroduite.

## 6. Stop et gestion de position

- Stop-loss : placé au dernier swing structurel pertinent du setup.
- Risque de référence : 1R défini entre l'entrée et le stop.
- À +1R : déplacer le stop à break-even.
- À +2R : clôturer 50 % de la position.
- Objectif final : +3R pour le solde, sous réserve de la gestion structurelle prévue par le moteur.

## 7. Temps de trading et analyse statistique

**Aucun filtre de jour ni de créneau horaire n'est appliqué au backtest de référence.**

Le moteur peut détecter et prendre les signaux à toutes les heures et tous les jours où le marché est ouvert. Les horaires ne servent pas à bloquer les entrées.

Le rapport doit ensuite ventiler les résultats, sans filtrage préalable, par :
- jour de la semaine ;
- heure de la journée ;
- nombre de trades ;
- taux de réussite ;
- profit factor ;
- résultat net en R ;
- distribution des résultats en R.

Cette analyse permettra d'identifier les jours et créneaux performants à partir des résultats observés, plutôt que de leur imposer un calendrier à l'avance.

## 8. Conditions de non-entrée

Ne pas ouvrir de position si :
- le contexte H4 n'est pas exploitable ;
- aucun niveau M15 conforme à la configuration retenue n'est disponible ;
- le prix n'est pas revenu dans la zone M15 qualifiée ;
- le biseau M3 requis n'est pas formé ou sa cassure n'est pas confirmée par clôture ;
- l'entrée dépasse l'extension maximale de 0,5R ;
- les données nécessaires sont incomplètes ou invalides.

## 9. Sens des exemples

**Exemple BUY :** support H4 → réaction haussière H4 → BOS baissier M15 → MSS haussier M15 → support M15 au niveau de cassure du BOS baissier → retest du support M15 → biseau descendant M3 → clôture M3 au-dessus de la trendline → BUY.

**Exemple SELL :** résistance H4 → réaction baissière H4 → BOS haussier M15 → MSS baissier M15 → résistance M15 au niveau de cassure du BOS haussier → retest de la résistance M15 → biseau ascendant M3 → clôture M3 sous la trendline → SELL.

---

Ce document est la référence fonctionnelle. Toute modification du moteur doit rester cohérente avec ces règles et être couverte par des tests. Les résultats de backtest ne valident pas à eux seuls la rentabilité future.
