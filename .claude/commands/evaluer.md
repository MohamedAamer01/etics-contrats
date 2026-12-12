Évalue la qualité du détecteur ETICS.

1. Si `data/annotations.csv` n'existe pas, crée-le avec les colonnes `filename,clause_ref,category` et aide-moi à annoter les clauses des contrats de `data/contrats/` (vérité terrain faite par un humain : propose, je valide).
2. Écris (ou mets à jour) `src/etics/evaluation.py` qui compare les constats de la base aux annotations et calcule précision, rappel et F1 par critère et au global.
3. Compare le mode `mock` et le mode `llm`, puis présente les résultats dans un tableau.
