# AURA CAPITAL — protocole de recherche d'un avantage statistique

Statut : protocole expérimental. Aucune règle de stratégie n'est validée par ce document.

## Objectif

Identifier des conditions de marché observables en temps réel qui améliorent l'espérance nette des stratégies AURA FLOW et AURA PRICE ACTION, sans optimiser les règles sur le jeu de validation.

Un résultat positif sur le passé n'est pas, à lui seul, un avantage. L'avantage doit survivre aux coûts, aux périodes non utilisées pour concevoir la règle et à de petites variations raisonnables des paramètres.

## Règles inviolables

1. Les deux stratégies ont des moteurs, journaux, branches et rapports distincts.
2. La branche officielle AURA FLOW et `main` ne sont jamais modifiées par cette recherche.
3. Chaque trade unique est compté une seule fois dans le résultat global. L'attribution à plusieurs scénarios est conservée séparément.
4. Les signaux refusés et les configurations éligibles non exécutées doivent aussi être journalisés afin d'éviter le biais de sélection.
5. Toutes les décisions utilisent exclusivement les informations disponibles à l'instant du signal. Aucune bougie future, aucun pivot non confirmé, aucune sélection rétrospective.
6. Les règles de gestion (risque, BE, sorties partielles, TP, limite journalière) restent constantes pendant les tests de filtres, sauf si la gestion elle-même est l'hypothèse testée.
7. Les coûts sont appliqués à chaque exécution (entrée, partiels, sortie). Aucune performance « nette broker » n'est annoncée sans base de cotation, spread, commission et slippage documentés.
8. Aucun filtre horaire, jour, direction ou régime n'est adopté parce qu'il a simplement bien marché dans le même échantillon qui l'a révélé.

## Étapes obligatoires

### 0 — Fiabilité du laboratoire

- Faire passer l'ensemble des tests unitaires.
- Vérifier l'absence de lookahead et le bon alignement H4/M15/M3/M1.
- Tester les gaps, l'ordre d'exécution intrabougie, les ouvertures au-delà du stop ou des objectifs, les partiels et les clôtures.
- Réconcilier le journal trade par trade avec le solde et le rapport agrégé.
- Vérifier le fuseau UTC, les changements d'heure, les bougies manquantes et les doublons.
- Identifier la source de prix (Bid/Ask/Mid). Tant que cela n'est pas prouvé, publier les coûts comme scénarios hypothétiques, pas comme coûts historiques réels.

Aucun tuning de stratégie n'est autorisé avant le passage de cette étape.

### 1 — Baseline reproductible

Exécuter la stratégie inchangée sur la même donnée, même moteur, même capital, mêmes coûts et mêmes paramètres. Archiver le commit, les données, leur empreinte, la configuration, le journal complet et le rapport.

Mesures minimales : nombre de trades, R brut et net, espérance par trade, PF, win rate, drawdown maximal en R et en %, durée, MAE/MFE, exposition, coûts, distribution annuelle/mensuelle, BUY/SELL, session et scénario.

### 2 — Diagnostic avant optimisation

Produire pour chaque trade et chaque setup candidat des caractéristiques calculées à l'instant de décision : volatilité/ATR, régime de tendance/range, distance au niveau, amplitude et vitesse du sweep, taille du déplacement de confirmation, heure/session, jour, largeur du spread disponible, distance stop, R potentiel, contexte H4/M15 et qualité de la zone.

Chercher des mécanismes explicables, pas seulement des corrélations. Les groupes à faible échantillon sont étiquetés exploratoires. Ne pas conclure à partir d'un simple classement par heure ou jour.

### 3 — Hypothèse pré-enregistrée

Pour chaque expérience, écrire avant l'exécution :
- mécanisme de marché supposé;
- variable et seuils candidats;
- pourquoi cette information est disponible en direct;
- métrique principale (espérance nette en R);
- échantillon de découverte et période de validation intouchée;
- nombre de variantes testées;
- critères de réussite et de rejet.

Ne modifier qu'une famille de variables à la fois. Conserver le baseline comme contrôle.

### 4 — Validation hors échantillon

Utiliser un découpage chronologique. Une proposition possible à confirmer selon la couverture des données : découverte 2020–2022, validation 2023–2024, puis test final 2025/2026 si données fiables et non utilisées auparavant. Ne jamais mélanger aléatoirement les trades d'une série temporelle.

Faire ensuite une validation walk-forward et un test de robustesse sur plusieurs instruments ou sources de données si disponibles. Toute période utilisée pour choisir un filtre devient une période de découverte et ne peut plus être présentée comme validation indépendante.

### 5 — Seuils de décision

Une piste n'est retenue que si :
- espérance nette positive après coûts réalistes;
- profit factor net supérieur à 1;
- résultats pas uniquement dus à quelques trades extrêmes;
- stabilité sur plusieurs périodes et régimes;
- drawdown et fréquence de pertes acceptables;
- sensibilité limitée aux petites variations des paramètres;
- avantage confirmé hors échantillon.

PF 1,30 peut servir de seuil de recherche ambitieux, jamais de preuve automatique. Le nombre de trades et l'incertitude statistique doivent accompagner chaque résultat. Utiliser bootstrap par blocs temporels ou une méthode adaptée à la dépendance des trades; ne pas traiter chaque trade comme une observation parfaitement indépendante.

Si les données ne permettent pas de conclure, le verdict est « échantillon insuffisant », pas « rentable ».

## Axes propres à chaque stratégie

### AURA FLOW

- Garder les six chemins A, B, C, D1, D2, D3 comme composantes de la Variante A officielle.
- Évaluer le résultat global en trades uniques et ventiler par chemin sans additionner les trades qui se chevauchent.
- Diagnostiquer le contexte H4/M15, intérieur/extérieur de zone H4, alignement, sweep, MSS/BOS, qualité et distance de zone, FVG, volatilité, session et direction.
- Vérifier en priorité si D3 porte presque seul le résultat et si son faible avantage survit aux coûts et à la validation indépendante.
- Ne pas supprimer un scénario uniquement parce que son échantillon actuel est petit ou négatif.

### AURA PRICE ACTION

- Garder séparés le chemin H4-zone puis M15, et le chemin M15 hors zone H4.
- Tester séparément retest du niveau cassé et retest de l'origine du BOS, sans choisir sur le même échantillon de validation.
- Journaliser la géométrie du biseau : nombre de pivots confirmés, pente, convergence, largeur, durée, distance au breakout et taille du stop.
- Comparer uniquement les deux timings officiels d'entrée : clôture de la première bougie M3 complète suivant la cassure et clôture de la deuxième bougie M3 complète suivant la cassure. Aucune fenêtre d'entrée après trois bougies ou davantage ne fait partie de la stratégie officielle ni ne sera introduite comme règle de trading.
- Mesurer la part du mouvement déjà consommée avant chacune de ces deux entrées et vérifier qu'un objectif 3R reste atteignable avec les seules informations disponibles au moment de la décision.
- Réexaminer les exécutions sur gap et intrabougie avant de tirer des conclusions du précédent backtest négatif.

## Format de compte rendu obligatoire

Pour chaque expérience : identifiant, hypothèse, commit, données/empreinte, configuration, coûts, périodes, trades, espérance nette, PF, drawdown, intervalle d'incertitude, stabilité annuelle, comparaison au baseline, nombre de variantes essayées, verdict (rejetée / exploratoire / à valider / validée hors échantillon).

Aucune stratégie ne sera annoncée comme possédant un avantage exploitable avant une validation hors échantillon et une vérification des coûts d'exécution.
