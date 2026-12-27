# AURA FLOW — spécification active

La référence unique des règles AURA FLOW est désormais :

- `docs/strategy/AURA_FLOW_OFFICIAL_RULES.md`

Le moteur actif est câblé par :

- `engine/aura_flow_strategy.py`
- `engine/aura_flow_unified.py`
- `engine/backtest_runner.py`

Le backtest standard doit utiliser ce connecteur. Toute autre ancienne spécification d'entrée ou ancien routeur ne doit pas être considéré comme la stratégie active.

Cette note remplace les formulations historiques contradictoires de ce fichier.
