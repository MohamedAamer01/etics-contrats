Analyse le contrat bancaire $ARGUMENTS avec le pipeline ETICS :

1. Lance `PYTHONPATH=src python -m etics.cli analyser $ARGUMENTS --mode llm` (ou `--mode mock` si aucune clé API n'est configurée dans .env).
2. Lance `PYTHONPATH=src python -m etics.cli rapport`.
3. Résume en français les clauses les plus toxiques : article, critère (parmi les 5 de CLAUDE.md), gravité, justification, reformulation proposée.
4. Signale les faux positifs ou faux négatifs évidents du détecteur et propose comment améliorer les prompts (`src/etics/prompts.py`) ou les critères (`src/etics/criteria.py`).
