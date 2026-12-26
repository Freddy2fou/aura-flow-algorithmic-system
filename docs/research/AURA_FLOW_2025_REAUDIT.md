# AURA FLOW — Réaudit 2025 après corrections techniques

Date : 2026-12-26  
Branche : `research/aura-flow-edge-lab`  
Commit évalué : `77f7390bd1469d4c92561dd6790a9abbd179ad0f`

## Résultat du workflow

Le workflow `AURA FLOW Backtest` (run 51895463273) s'est terminé avec succès. Les tests automatisés et les étapes d'audit, de backtest standard, de sensibilité pré-gap, de diagnostics et de sensibilité indicative au spread ont toutes réussi.

## Backtest standard 2025

Journal : 83 trades clôturés.

- Résultat brut : **-1.9456 R**
- Espérance : **-0.02344 R/trade**
- Gagnants / perdants / break-even : 24 / 43 / 16
- Profit factor : **0.9530**
- Sorties : 40 SL, 29 BE, 7 GAP_EXIT, 6 TP, 1 GAP_STOP.

Le résultat reste légèrement négatif avant spread et slippage. Il ne démontre donc pas encore d'avantage statistique robuste.

## Découpage de contexte

- H4/M15 alignés (56 trades) : **+6.0237 R**, espérance +0.1076 R/trade, PF 1.2402.
- H4/M15 opposés hors zone H4 / contexte M15 indépendant (27 trades) : **-7.9693 R**, espérance -0.2952 R/trade, PF 0.5117.
- Prix dans une zone H4 : 46 trades, -2.7004 R.
- Prix hors zone H4 : 37 trades, +0.7548 R.

Le sous-échantillon aligné est encourageant, mais 56 trades sur une seule année ne suffisent pas pour adopter une nouvelle règle. Le contexte indépendant est nettement défavorable sur cet échantillon. Toute exclusion de ce contexte doit être évaluée hors échantillon et comparée sur plusieurs années avant d'être officialisée.

## Sensibilité indicative aux coûts

Le modèle historique ne contient pas les vrais bid/ask historiques. La simulation de spread est donc indicative, pas un résultat broker.

Pour 83 trades :

| Spread hypothétique par trade | Coût estimé | Résultat net estimé |
|---:|---:|---:|
| 0.32 unité de prix | 12.4832 R | -14.4288 R |
| 0.50 unité de prix | 19.5050 R | -21.4506 R |
| 0.75 unité de prix | 29.2574 R | -31.2030 R |
| 1.00 unité de prix | 39.0099 R | -40.9555 R |

Conclusion : le résultat brut est déjà légèrement négatif et la sensibilité aux coûts est élevée. Il faut obtenir/valider une source de spread et slippage réalistes avant de qualifier l'espérance nette.

## Comparaison de traitement des gaps

Le journal standard produit -1.9456 R. La variante de liquidation pré-gap produit -2.9043 R, soit environ 0.9587 R de moins sur les mêmes 83 trades. Les deux traitements restent négatifs. La gestion des gaps modifie le résultat, mais ne renverse pas le diagnostic.

## Audit des zones H4

Le détecteur actuel génère des zones FVG et sweep à partir de l'historique fourni. Le connecteur stratégie conserve ensuite toutes ces zones et considère le prix « dans une zone » dès qu'il se trouve dans les bornes de l'une d'elles. Il n'existe pas encore de filtre explicite de mitigation, invalidation ou obsolescence structurelle.

Le détecteur de réaction H4/M15 sélectionne la réaction la plus récente trouvée, mais ne vérifie pas si la zone a été invalidée après cette réaction ni si elle est encore exploitable au moment de la décision. Une ancienne réaction peut donc rester candidate.

### Politiques candidates à tester — non officielles

Ces définitions sont des hypothèses de recherche, pas des règles AURA FLOW adoptées :

1. **FVG — mitigation par mèche** : zone haussière considérée entièrement mitigée si une bougie H4 ultérieure atteint ou traverse son bord inférieur ; zone baissière si elle atteint ou traverse son bord supérieur.
2. **FVG — invalidation par clôture** : zone haussière invalidée si une clôture H4 passe sous son bord inférieur ; zone baissière si une clôture H4 passe au-dessus de son bord supérieur.
3. **Sweep — invalidation** : sweep de high bearish invalidé par une clôture H4 au-dessus de l'extrême de mèche ; sweep de low bullish invalidé par une clôture H4 sous l'extrême de mèche.
4. **Fraîcheur** : privilégier d'abord l'invalidation par événement de marché plutôt qu'un nombre arbitraire de bougies. Des plafonds d'âge peuvent ensuite être comparés en validation hors échantillon.

Les politiques 1 et 2 doivent être comparées séparément : une mèche qui remplit le FVG n'est pas la même chose qu'une clôture qui invalide sa structure.

## Limites du test

- Le backtest standard utilise toujours le connecteur `generate_aura_flow_signal`, pas le routeur multi-chemins `route_aura_flow_setups`.
- Il ne valide donc pas encore l'ensemble des six chemins officiels de Variante A ensemble.
- Le test 2025 reste une seule année et 83 trades.
- Spread et slippage réels ne sont pas intégrés.
- Aucun résultat de cette branche de recherche n'est fusionné dans `main` ou dans la branche officielle.

## Décision de recherche

Ne pas déclarer AURA FLOW rentable à ce stade. Continuer par l'audit du cycle de vie des zones H4 et la validation distincte des chemins du routeur. Garder toutes les hypothèses de mitigation, d'invalidation et de fraîcheur isolées jusqu'à comparaison hors échantillon.
