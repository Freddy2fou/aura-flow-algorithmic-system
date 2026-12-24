# AURA PRICE ACTION — rapport baseline 2020–2024

Date d'analyse : 2026-12-24  
Branche : `research/aura-price-action-edge-lab`  
Workflows : `51591662808` et `51592259550` — succès  
Statut : baseline négative; aucune optimisation adoptée.

## Résultat global

Données XAUUSD M1 : 2 194 323 bougies.  
Ledger : 1 974 trades clôturés; 0 trade ouvert. La réconciliation du ledger indiquée dans le journal est `True`.

| Mesure | Résultat |
|---|---:|
| Trades | 1 974 |
| Trades à R positif / négatif / nul | 450 / 1 000 / 524 |
| R cumulé | -85.9723 R |
| Espérance | -0.04355 R/trade |
| Profit Factor | 0.9160 |
| Drawdown maximal séquentiel | -128.0842 R |
| Win rate (R strictement positif) | 22.80 % |
| Coûts spread/slippage | Non intégrés |
| Commission | 0 dans cette exécution |

Le drawdown indiqué est calculé sur la courbe cumulée en R, dans l'ordre chronologique des trades. Les catégories BE du champ `exit_reason` peuvent inclure un R positif provenant d'une sortie partielle; elles ne sont donc pas équivalentes à la catégorie `realized_r == 0`.

## Répartition annuelle

| Année | Trades | Résultat |
|---|---:|---:|
| 2020 | 371 | -22.6888 R |
| 2021 | 409 | -59.5825 R |
| 2022 | 409 | -5.4122 R |
| 2023 | 373 | +21.5052 R |
| 2024 | 412 | -19.7940 R |

Une seule année positive sur cinq ne démontre pas une stabilité inter-régimes.

## Répartition par chemin

| Chemin | Trades | Résultat |
|---|---:|---:|
| H4_ZONE_M15_CONFIRMATION | 487 | -28.8310 R |
| M15_SETUP_OUTSIDE_H4_ZONE | 1 487 | -57.1413 R |

Les deux chemins sont négatifs dans cette baseline. Le chemin hors zone H4 concentre davantage de trades et la plus grande perte absolue.

## Autres diagnostics descriptifs

- BUY : 1 079 trades, -42.4516 R.
- SELL : 895 trades, -43.5207 R.
- Retest source `BOS_ORIGIN` : 1 865 trades, -77.1832 R.
- Retest source `BROKEN_LEVEL` : 109 trades, -8.7891 R.
- Sorties `GAP_STOP` : 36 trades, -56.2478 R.
- Sorties `GAP_EXIT` : 21 trades, +22.2416 R; ensemble des sorties gap : -34.0062 R.
- Aucun chevauchement de trades détecté dans le ledger; aucune entrée avec timestamp dupliqué.
- Tous les trades utilisent `NEXT_M3_CLOSE` et une cible configurée à 3R.

Ces sous-groupes sont des diagnostics descriptifs, pas des filtres validés. En particulier, ne pas transformer les résultats par année, retest source, direction ou chemin en règles de sélection sur ce même échantillon.

## Reproductibilité et limites

Les deux workflows récents ont produit exactement le même ledger, avec le SHA-256 :

`15c1cd5e86e588b572d208576c17f778386fb57c29916a17d7bf1afc260fbb80`

Cela confirme la reproductibilité de ces deux exécutions. Le journal précise toutefois que le spread et le slippage ne sont pas intégrés et que la source historique n'est pas une base bid/ask vérifiée. Le résultat net broker ne peut donc pas être estimé à partir de ce ledger seul.

## Verdict et prochaine étape

**REJETÉE comme stratégie rentable dans sa configuration actuelle; CONSERVÉE comme baseline de recherche.**

Ne pas tester maintenant les fenêtres tardives de 3/5/7/10 bougies ni optimiser les heures. Priorité :
1. audit des signaux candidats et des raisons d'acceptation/rejet;
2. audit indépendant des définitions des pivots, de la géométrie des biseaux et du breakout;
3. validation de l'absence de lookahead sur les ancres H4/M15 et les pivots M3;
4. modèle de coûts explicite à partir d'une source bid/ask ou scénarios clairement séparés;
5. seulement ensuite, hypothèses pré-enregistrées et validation chronologique hors échantillon.

Aucune performance positive ne doit être annoncée tant qu'une espérance nette positive, robuste et hors échantillon n'est pas démontrée.
