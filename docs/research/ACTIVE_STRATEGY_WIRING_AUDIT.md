# AURA — audit du câblage actif

Date : 27 décembre 2026
Branche de travail : `research/aura-dec27-strategy-fidelity`

## Chemins réellement exécutés

### AURA FLOW

`run_aura_dual_backtest.py`
→ `engine.backtest_runner.run_backtest_with_timeframes`
→ `engine.aura_flow_strategy.generate_aura_flow_signal`
→ `engine.aura_flow_unified.evaluate_aura_flow_context`
→ `engine.signal_engine.generate_signal`
→ `engine.trade_manager.TradeManager`

Le connecteur actif utilise donc le moteur unifié H4/M15/M1. Les décisions se font sur bougies clôturées. Le contexte intérieur H4 attend un MSS M15 aligné ou un BOS distinct après ce MSS; le contexte extérieur attend le dernier BOS M15 aligné postérieur au dernier événement H4. Les deux contextes attendent ensuite un retour dans une zone M15 qualifiée et la séquence M1 MSS puis BOS distinct.

### AURA PRICE ACTION

`run_aura_dual_backtest.py`
→ `run_price_action_backtest`
→ `engine.aura_price_action.generate_aura_price_action_signal`
→ `engine.trade_manager.TradeManager`

La stratégie utilise H4/M15 pour les zones et M3 pour le biseau. Le moteur accepte deux timings indépendants après la cassure : clôture de la première bougie M3 suivante ou clôture de la deuxième. Chaque timing produit son propre ledger.

## Contrôles de fidélité

- Le biseau M3 exige au minimum deux sommets et deux creux confirmés.
- Biseau descendant : BUY uniquement.
- Biseau ascendant : SELL uniquement.
- La cassure est confirmée par une clôture M3 au-delà de la trendline.
- Le stop se place au-delà du dernier swing confirmé du biseau.
- La cible PRICE ACTION est 3R depuis le prix réel d'entrée.
- La gestion des positions est exécutée séparément pour chaque backtest.
- Trois stop-loss consécutifs arrêtent les nouvelles entrées de la journée.

## Limites de mesure

Les historiques téléchargés sont des OHLC XAUUSD bid M1. Ils ne contiennent pas l'historique ask/bid complet nécessaire pour reconstituer exactement spread et slippage. Les résultats doivent donc être décrits comme bruts avant coûts d'exécution. Les coûts hypothétiques ne doivent jamais être présentés comme des coûts broker réellement observés.

La convention de séparation Fibonacci Discount/Premium actuellement codée est l'équilibre 50 %. Les rapports doivent rendre cette convention visible; elle ne doit pas être présentée comme une valeur numérique explicitement fournie par le trader.
