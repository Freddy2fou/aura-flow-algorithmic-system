
# AURA FLOW — Trading Algorithm

## Objectif
Développer un moteur algorithmique capable de backtester et de surveiller la stratégie AURA FLOW sur XAUUSD.

## Architecture stratégique

### H4 — Direction
- Identifier le dernier BOS ou MSS.
- Déterminer le biais directionnel.
- Identifier les points structurels.
- Calculer Premium et Discount avec Fibonacci.
- Identifier les FVG et les cibles de liquidité.

### M15 — Préparation
- Détecter les prises de liquidité.
- Analyser BOS et MSS.
- Calculer Premium et Discount.
- Identifier les FVG et les zones d'intérêt.

### M1 — Entrée
- Attendre un MSS.
- Attendre un BOS distinct.
- Exiger la clôture des bougies de confirmation.
- Simuler l'entrée dans le sens du biais H4.

## Marché initial
XAUUSD

## Objectifs techniques
- Backtesting historique.
- Surveillance du marché en direct.
- Simulation automatique des trades.
- Journal et statistiques de performance.

## Philosophie
Discipline. Patience. Maîtrise.
