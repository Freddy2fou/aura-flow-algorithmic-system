# AURA FLOW — Audit du routeur multi-chemins

Date : 2026-12-26  
Branche : `research/aura-flow-edge-lab`  
Base : `77f7390bd1469d4c92561dd6790a9abbd179ad0f`

## Constat

La stratégie officielle complète comporte six chemins internes : A, B, C, D1, D2 et D3. `engine/variant_rules.py` décrit correctement leur éligibilité contextuelle :

| Contexte | Chemins éligibles |
|---|---|
| H4/M15 alignés, hors zone H4 | B, C |
| H4/M15 alignés, dans zone H4 | B, D1, D2, D3 |
| H4/M15 opposés, hors zone H4 | A |
| H4/M15 opposés, dans zone H4 | Aucun |

Mais ce fichier ne fait que filtrer les contextes. Il ne relie pas encore les six identifiants à six définitions d'entrée exécutables.

## Routeur actuel

`engine/aura_flow_setup_router.py` reconnaît trois familles de configurations :
- `M15_MSS_BOS_FIB_M1`
- `M15_FVG_LIQUIDITY`
- `DIRECT_M15_SWEEP`

Le routeur teste ces familles dans un ordre fixe et retourne immédiatement la première configuration confirmée. Si deux configurations se déclenchent sur le même contexte, la seconde n'est pas rapportée. Cela rend l'attribution et l'analyse des chevauchements incomplètes.

Le routeur exige aussi une réaction H4 issue de `detect_h4_m15_reaction`. En revanche, le backtest standard continue d'utiliser `generate_aura_flow_signal` via `run_backtest_with_timeframes`, sans appeler ce routeur.

## Écarts qui empêchent de déclarer la Variante A entièrement backtestée

1. Les six chemins A/B/C/D1/D2/D3 ne sont pas tous reliés à des détecteurs d'entrée identifiés.
2. Les trois familles du routeur ne sont pas explicitement associées aux six identifiants officiels.
3. Le routeur arrête l'évaluation au premier chemin confirmé et masque donc d'éventuels signaux simultanés.
4. Le backtest standard ne passe pas par le routeur.
5. Le journal 2025 ne peut donc pas être interprété comme le résultat combiné des six chemins de la Variante A.

## Plan de correction de recherche

1. Conserver la matrice d'éligibilité comme filtre de contexte, sans lui attribuer de règles d'entrée qu'elle ne contient pas.
2. Faire évaluer toutes les familles de setup avant de retourner le résultat ; enregistrer toutes les confirmations simultanées et dédupliquer une seule entrée par instant/direction.
3. Obtenir ou reconstruire les définitions exactes des chemins A, B, C, D1, D2 et D3 à partir des règles utilisateur et des tests existants avant de leur attribuer des labels.
4. Ajouter un mode backtest du routeur, distinct du backtest standard, puis comparer les résultats par chemin et en union dédupliquée.
5. N'adopter aucune nouvelle priorité ou règle de sélection sans test historique hors échantillon.

## Décision

Le routeur actuel est un prototype de trois familles, pas encore l'orchestrateur complet des six chemins de la Variante A. Ne pas présenter ses résultats comme ceux de la stratégie officielle intégrale. Ne pas modifier l'ordre de priorité tant que l'évaluation multi-setup et la déduplication ne sont pas testées.
