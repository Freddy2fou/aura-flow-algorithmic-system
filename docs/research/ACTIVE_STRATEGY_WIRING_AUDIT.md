# AURA FLOW — Audit du chemin réellement exécuté

Date de l'audit : 2026-12-24  
Branche : research/aura-flow-edge-lab  
Statut : constat de câblage, pas une modification de stratégie.

## Chemin du backtest standard

Le lanceur `run_backtest.py` appelle `run_backtest_with_timeframes(data)` sans fonction personnalisée.

Dans `engine/backtest_runner.py`, lorsque `signal_function is None`, le moteur importe et utilise :
- `engine.aura_flow_strategy.generate_aura_flow_signal`
- `engine.aura_flow_strategy.reset_strategy_cache`

Le moteur restreint aussi les évaluations aux indices où `M1_STRUCTURED.bos` vaut BULLISH ou BEARISH.

## Ce que fait actuellement le connecteur par défaut

`generate_aura_flow_signal` :
1. calcule le biais H4 et les zones H4;
2. appelle `analyze_m15` pour obtenir une direction et un sweep M15;
3. applique `select_scenario`, qui classe les cas en `M15_ALIGNED`, `M15_INDEPENDENT` ou blocage si directions opposées dans une zone H4;
4. appelle directement `generate_signal` avec la séquence MSS→BOS M1.

## Découverte importante

Le module `engine.aura_flow_setup_router.route_aura_flow_setups` existe et reconnaît des chemins distincts :
- `M15_MSS_BOS_FIB_M1`;
- `M15_FVG_LIQUIDITY`;
- `DIRECT_M15_SWEEP`.

Mais `engine.aura_flow_strategy.py` n'importe ni n'appelle ce routeur dans le chemin par défaut décrit ci-dessus. Il ne transmet pas non plus `confirmed_direction` ou `setup_type` à `generate_signal`.

Par conséquent, les résultats du lanceur standard ne doivent pas être présentés comme une évaluation exhaustive des chemins de ce routeur. Inversement, les résultats des workflows expérimentaux par scénario ne doivent pas être assimilés au lanceur standard sans comparer précisément leurs fonctions de signal et leur configuration.

## Conséquence pour la recherche d'avantage

Avant de modifier des filtres ou de comparer des résultats, il faut établir une matrice de traçabilité :

| Chemin officiel attendu | Détecteur réel | Appelé par le lanceur standard ? | État |
|---|---|---|---|
| A, B, C, D1, D2, D3 | À relier précisément aux modules et règles confirmés | Pas démontré par le connecteur par défaut actuel | À auditer |
| MSS/retracement/BOS/Fibonacci M15 puis M1 | `route_aura_flow_setups` | Non, pas depuis `generate_aura_flow_signal` | Non câblé au chemin par défaut |
| FVG/liquidité M15 puis M1 | `route_aura_flow_setups` | Non, pas depuis `generate_aura_flow_signal` | Non câblé au chemin par défaut |
| Sweep direct M15 puis MSS/BOS M1 | `route_aura_flow_setups` | Non, pas depuis `generate_aura_flow_signal` | Non câblé au chemin par défaut |

La matrice d'éligibilité déjà confirmée pour la Variante A est :

| Contexte H4/M15 | Chemins éligibles |
|---|---|
| Alignés, hors zone H4 | B et C |
| Alignés, dans zone H4 | B, D1, D2 et D3 |
| Opposés, hors zone H4 | A |
| Opposés, dans zone H4 | Aucun trade |

Variante A est la stratégie complète qui réunit ces six chemins, et non six stratégies concurrentes. Si B et C détectent simultanément le même signal, il n'y a qu'une seule exécution et un seul trade dans le ledger global; les deux chemins peuvent recevoir une attribution de détection.

Les conditions d'entrée détaillées propres à chaque chemin ne doivent pas être reconstituées à partir des seuls noms ou de la matrice. Elles doivent être reliées aux règles déjà confirmées et aux détecteurs réels avant de câbler le routeur.


## Prochaine étape sûre

1. Récupérer les spécifications et scripts exacts des six chemins.
2. Relier chaque chemin à un détecteur et à des tests d'intégration.
3. Faire fonctionner le moteur sur des bougies clôturées seulement.
4. Ajouter un journal de tous les signaux candidats, acceptés, rejetés et de leurs raisons.
5. Comparer chaque chemin sur les mêmes données, coûts, règles de gestion et périodes.
6. Garder un ledger global de trades uniques pour éviter de compter plusieurs fois un même trade détecté par plusieurs chemins.

## État de l'implémentation de la matrice

Le module `engine/variant_rules.py` a été ajouté à cette branche de recherche avec la matrice d'éligibilité A/B/C/D1/D2/D3 et ses tests unitaires. Il s'agit uniquement d'un filtre de contexte pur : il ne détecte pas les setups et ne passe aucun ordre.

Ce module n'est pas encore appelé par `generate_aura_flow_signal`. Le routeur multi-setup reste donc à relier après traçabilité des règles détaillées. Le backtest en cours doit être interprété comme le résultat du chemin standard actuel, pas comme une preuve que les six chemins sont déjà exécutés ensemble.

Aucune règle de trading n'a été changée par cet audit.
