# AURA FLOW — Spécification confirmée des entrées

Version : 1.0 — 2026-12-20  
Statut : règles de stratégie confirmées par le trader; implémentation moteur à réaliser.

Cette spécification décrit les configurations d'entrée communiquées par le trader. Elle ne constitue pas une validation de performance.

## Cadre général

- Analyse top-down : H4 pour le contexte et les zones importantes; M15 pour la structure, les liquidités, les FVG et les retracements; M1 pour les confirmations d'entrée lorsque le scénario l'exige.
- Les directions BUY/SELL sont symétriques.
- Les décisions doivent utiliser uniquement des bougies clôturées et des informations disponibles au moment du signal.
- Les scénarios et les chemins d'entrée doivent être journalisés séparément afin de comparer leurs résultats sans les confondre.

## Entrée A — balayage M15 puis confirmation M1

SELL :
1. Identifier le contexte H4 et la zone pertinente.
2. Sur M15, détecter la prise de liquidité au-dessus d'un sommet (buy-side liquidity).
3. Attendre la réintégration/rejet après le balayage.
4. Sur M1, attendre un MSS baissier puis un BOS baissier distinct.
5. Déclencher le SELL après la confirmation M1, à la première exécution disponible selon le modèle de backtest.

BUY : configuration inverse, avec balayage de sell-side liquidity, réintégration, MSS haussier puis BOS haussier sur M1.

Important : dans cette entrée, le MSS M1 peut apparaître juste après la prise de liquidité M15. Le moteur ne doit pas exiger un MSS M15 avant de pouvoir reconnaître cette voie.

## Entrée B — MSS M15 puis retracement Fibonacci et balayage

SELL :
1. Confirmer un MSS baissier sur M15.
2. Définir l'impulsion baissière de référence et calculer ses niveaux Fibonacci.
3. Dans la partie au-dessus de 0,5, sélectionner une zone pertinente :
   - un FVG baissier; ou
   - une zone de liquidité située au-dessus de 0,5.
4. Attendre le retracement du prix dans la zone sélectionnée.
5. Attendre le balayage de la liquidité située au-dessus de 0,5.
6. Déclencher le SELL après ce balayage. Aucune confirmation MSS+BOS M1 supplémentaire n'est exigée pour cette voie, selon la règle explicitement confirmée par le trader.

BUY : configuration inverse, avec MSS haussier M15, impulsion haussière, zone pertinente sous 0,5, retracement et balayage de la liquidité sous 0,5, puis BUY.

## Distinctions obligatoires dans les données

Le moteur et les journaux doivent identifier au minimum :
- `M15_SWEEP_M1_CONFIRMATION` pour l'entrée A;
- `M15_MSS_FIB_LIQUIDITY_SWEEP` pour l'entrée B;
- direction, biais H4, MSS/BOS M15, niveau Fibonacci, zone choisie (FVG ou liquidité), niveau balayé, horodatage du balayage, prix d'entrée, stop, cible et raison de sortie.

## Points techniques à valider avant le backtest de référence

- Définition exacte des ancres Fibonacci pour les impulsions M15 haussières et baissières.
- Comment sélectionner une seule zone si plusieurs FVG/liquidités sont au-dessus ou sous 0,5.
- Définition algorithmique de « zone tapée », « liquidité balayée » et réintégration.
- Stop-loss et cible spécifiques à chaque voie, sans les inventer.
- Exécution sans lookahead : le signal est connu à la clôture de la bougie qui confirme le balayage; l'entrée est prise à la première cotation/bougie exécutable suivante.
- Les coûts spread/slippage restent séparés du signal stratégique et doivent être explicitement renseignés; ils ne peuvent pas être déduits d'un CSV OHLC sans données bid/ask fiables.


---

## Correction du trader — 24 décembre 2026 (fait foi sur les formulations antérieures)

La séparation précédente en « entrée technique A » et « entrée technique B » est incorrecte et ne doit plus être utilisée pour décrire ces deux configurations. Il s'agit ici de **scénarios de contexte**, pas de deux entrées techniques génériques.

Deux scénarios sont explicitement confirmés dans le contexte suivant :
- biais H4 et direction M15 alignés;
- prix situé dans la zone H4.

### Scénario : M15 Sweep + confirmation M1
1. Le prix est dans la zone H4, avec H4 et M15 alignés.
2. Un sweep de liquidité est identifié sur M15.
3. Le prix réintègre/rejette après le sweep.
4. La confirmation M1 exige un MSS puis un BOS distincts, dans le sens du contexte.
5. L'entrée n'est validée qu'après ces deux confirmations M1.

Ce scénario est **exclusivement applicable dans la zone H4**.

### Scénario : M15 MSS + Liquidité
1. Le prix est dans la zone H4, avec H4 et M15 alignés.
2. Un MSS dans le sens haussier ou baissier est identifié sur M15.
3. La configuration de liquidité associée au scénario est attendue sur M15.
4. La confirmation M1 exige un MSS puis un BOS distincts, dans le sens du contexte.
5. L'entrée n'est validée qu'après ces deux confirmations M1.

Ce scénario est également **exclusivement applicable dans la zone H4** et exige lui aussi la confirmation M1. Il ne doit pas être confondu avec une entrée autonome sans confirmation M1.

### Règle de documentation
Ne pas appeler ces deux scénarios « entrée technique A/B ». Ne pas les assimiler aux six identifiants officiels A, B, C, D1, D2 et D3 sans confirmation explicite de leur correspondance. Les règles détaillées des autres scénarios restent à recueillir auprès du trader.

Cette correction du 24 décembre prévaut sur toute phrase antérieure de ce document qui affirme que le scénario M15 MSS + Liquidité peut entrer sans MSS+BOS M1.
