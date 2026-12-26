# AURA FLOW — Cycle de vie des zones H4 (laboratoire)

Date : 2026-12-26  
Branche : `research/aura-flow-edge-lab`

## Objectif

Empêcher qu'une zone H4 historique soit considérée active indéfiniment, et empêcher qu'une réaction ancienne continue de servir de confirmation après invalidation de sa zone.

## Module expérimental ajouté

`engine/research/h4_zone_lifecycle.py` fournit un évaluateur isolé. Il n'est pas branché au moteur de signaux et ne modifie donc pas les trades de référence.

### FVG — hypothèse candidate

- `ACTIVE` : aucune bougie postérieure n'a touché la zone.
- `PARTIALLY_MITIGATED` : une mèche est entrée dans la zone, sans atteindre le bord opposé.
- `MITIGATED` : une mèche atteint/traverse le bord opposé.
- `INVALIDATED` : une clôture passe au-delà du bord opposé.

La priorité est donnée à `INVALIDATED` si la même bougie clôture au-delà du bord opposé, même si sa mèche a également traversé la zone.

### Sweep — hypothèse candidate

- `ACTIVE` : aucun retest postérieur.
- `PARTIALLY_MITIGATED` : retest de la zone.
- `INVALIDATED` : clôture au-delà de l'extrême de mèche du sweep.

Cette définition de retest est volontairement provisoire. Le traitement d'un sweep après premier retest doit être comparé avant toute adoption.

## Garde-fous temporels

- La bougie de création n'est jamais utilisée comme son propre retest.
- L'évaluation peut être arrêtée à un index donné pour exclure les bougies futures.
- Les données après l'instant d'évaluation ne sont pas consultées.
- Le module retourne les indices de premier contact, mitigation complète et invalidation.

## Tests ajoutés

Les tests couvrent FVG haussier actif, contact partiel, mitigation par mèche, invalidation par clôture, exclusion des bougies futures, invalidation d'un sweep et exclusion de la bougie de création.

## Limite essentielle

Ces statuts sont des hypothèses de recherche, pas les règles officielles AURA FLOW. Le module n'est pas utilisé par `detect_h4_zones`, `detect_h4_m15_reaction` ou `generate_aura_flow_signal`.

Prochaine validation : exécuter les tests, puis comparer sur plusieurs années les politiques de mitigation et d'invalidation, en conservant exactement les mêmes signaux de base pour mesurer l'effet propre de chaque politique.
