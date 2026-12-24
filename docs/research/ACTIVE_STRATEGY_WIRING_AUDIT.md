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


## Réconciliation avec la spécification confirmée des entrées

Le fichier `docs/AURA_FLOW_ENTRY_SPEC.md` décrit deux familles d'entrée confirmées par le trader :

- **Entrée A — `M15_SWEEP_M1_CONFIRMATION`** : sweep et réintégration M15, puis MSS et BOS distincts M1. Aucun MSS M15 préalable n'est exigé.
- **Entrée B — `M15_MSS_FIB_LIQUIDITY_SWEEP`** : MSS M15, impulsion/Fibonacci, FVG ou liquidité dans la zone requise, retracement, puis sweep M15. La spécification dit explicitement qu'aucune confirmation MSS+BOS M1 supplémentaire n'est exigée pour cette voie.

Le routeur actuel ne correspond pas encore exactement à cette spécification :

1. `DIRECT_M15_SWEEP` ressemble à l'entrée A, mais il faut vérifier ses règles de détection, stop et exécution contre la spécification complète.
2. `M15_FVG_LIQUIDITY` exige actuellement une séquence MSS+BOS M1 après le sweep M15, contrairement à l'entrée B confirmée.
3. `M15_MSS_BOS_FIB_M1` ajoute une séquence de continuation/retracement/BOS et un sweep M1 dans le POI; ce chemin n'est pas décrit comme l'entrée B dans la spécification confirmée.
4. Le connecteur standard n'appelle toujours pas le routeur.

Il faut donc distinguer les **scénarios de contexte** A/B/C/D1/D2/D3 (matrice d'éligibilité) des **familles techniques d'entrée** A/B de la spécification. Les lettres ne sont pas interchangeables. Aucun câblage automatique ne doit être fait tant que la correspondance officielle entre ces deux nomenclatures n'est pas établie.

## Résultat du backtest standard 2025 — exécution du 24 décembre 2026

Workflow : `51592396536` — succès. Le ledger officiel contient 50 trades uniques, tous clôturés.

| Mesure | Résultat |
|---|---:|
| R cumulé | -7.5045 R |
| Espérance | -0.1501 R/trade |
| Profit Factor | 0.7149 |
| Drawdown maximal séquentiel | -10.8654 R |
| Gagnants / perdants / zéro R | 11 / 27 / 12 |
| Coûts intégrés au ledger | 0 |

Ventilation descriptive :
- `M15_ALIGNED` : 21 trades, +2.4648 R, PF 1.2739.
- `M15_INDEPENDENT` : 29 trades, -9.9693 R, PF 0.4244.

Le test de sensibilité HFM utilise des spreads hypothétiques, pas des cotations bid/ask historiques vérifiées. À 0.32 unité de prix par trade, le résultat estimé est -17.5136 R; à 0.50, -23.1437 R. Ce sont des scénarios de coûts, pas une performance nette broker.

Empreinte SHA-256 du ledger : `63be182caa7b44e44d02a904485f6c0af142d81e1f627d6ad11168eaab8b3441`.

Verdict : le chemin standard actuel est négatif avant coûts. Ces chiffres ne valident ni n'invalident l'ensemble de la Variante A à six chemins, car le routeur multi-setup n'est pas appelé par le lanceur standard et les familles d'entrée ne sont pas encore réconciliées.


## Vérification approfondie des scénarios et familles d'entrée — 24 décembre 2026

La lecture des sources confirme une distinction importante :

- `engine/scenario.py` et `engine/scenario_selector.py` ne représentent que deux états de contexte, `M15_ALIGNED` et `M15_INDEPENDENT`, plus le blocage opposé-dans-zone. Ils ne représentent pas les six chemins A/B/C/D1/D2/D3 comme six exécutions distinctes.
- `engine/aura_flow_strategy.py` reste un connecteur qui appelle `analyze_m15` puis `generate_signal`; le lanceur standard l'utilise par défaut.
- `engine/aura_flow_setup_router.py` expose trois branches techniques, mais aucune ne doit être assimilée automatiquement aux six scénarios contextuels.

Comparaison à la spécification confirmée `docs/AURA_FLOW_ENTRY_SPEC.md` :

1. **Entrée A / `M15_SWEEP_M1_CONFIRMATION`** : le chemin `DIRECT_M15_SWEEP` est le candidat le plus proche (sweep/réintégration M15 puis confirmation M1). Il reste à auditer les conditions exactes de balayage, de réintégration, le prix d'exécution, le stop et la cible.
2. **Entrée B / `M15_MSS_FIB_LIQUIDITY_SWEEP`** : la spécification exige un MSS M15, une impulsion Fibonacci, un FVG ou une liquidité dans la zone premium/discount, un retracement puis un sweep de liquidité M15 dans cette zone; l'entrée suit le sweep sans MSS+BOS M1 additionnel. Le chemin actuel `M15_FVG_LIQUIDITY` attend au contraire une séquence M1 après le setup. Le chemin `M15_MSS_BOS_FIB_M1` attend une continuation/BOS M15, puis un sweep M1 dans le POI et une séquence M1. Ces implémentations ne sont donc pas équivalentes à l'entrée B confirmée.
3. La spécification marque explicitement comme non résolus les ancres Fibonacci, le choix unique entre plusieurs zones, les définitions algorithmiques de zone tapée/sweep/réintégration, le stop et la cible spécifiques. Il serait incorrect d'inventer ces paramètres.

**Décision technique :** ne pas câbler ni lancer un backtest présenté comme la Variante A complète. Il manque la table officielle reliant les scénarios de contexte A/B/C/D1/D2/D3 aux familles d'entrée A/B, ainsi que les règles d'exécution/risque manquantes de l'entrée B. La matrice d'éligibilité ajoutée précédemment reste uniquement un filtre de contexte et n'est pas un moteur d'exécution des six scénarios.


## Correction de classification confirmée par le trader — 24 décembre 2026

La précédente présentation de deux « entrées techniques A/B » était erronée. Le trader a précisé que les deux configurations suivantes sont des **scénarios**, et non des entrées techniques génériques :

1. **M15 Sweep + confirmation M1** : uniquement lorsque H4 et M15 sont alignés et que le prix se trouve dans la zone H4. Sweep M15, réintégration/rejet, puis MSS M1 et BOS M1 distincts.
2. **M15 MSS + Liquidité** : également uniquement lorsque H4 et M15 sont alignés et que le prix se trouve dans la zone H4. MSS et configuration de liquidité sur M15, puis MSS M1 et BOS M1 distincts.

Les deux scénarios exigent donc une confirmation M1 complète (MSS puis BOS). La formulation antérieure affirmant que le scénario M15 MSS + Liquidité ne nécessite pas de confirmation M1 est explicitement annulée.

Ne pas leur attribuer les identifiants officiels A/B/C/D1/D2/D3 avant confirmation du mapping par le trader. La matrice de contexte A/B/C/D1/D2/D3 reste distincte de cette classification descriptive des scénarios. Aucun moteur ni backtest ne doit être modifié sur la base d'une correspondance supposée.
