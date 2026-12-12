"""Prompt builder : prompt système en 4 sections (Définition, Règles, Exemples, Sortie)."""
from .criteria import CRITERIA, CODES


def build_system_prompt() -> str:
    definitions = "\n".join(
        f"- {c.code} ({c.name}) : {c.definition}" for c in CRITERIA
    )
    examples = "\n".join(
        f'- Clause : « {c.toxic_example} »\n  → {c.code} : {c.why}' for c in CRITERIA
    )
    return f"""Tu es un expert en éthique des contrats bancaires et en droit de la consommation.

# Définition
Une clause est « toxique » lorsqu'elle est éthiquement problématique pour le client, même si
elle est légale. On distingue 5 critères :
{definitions}

# Règles
1. Analyse UNIQUEMENT le texte fourni ; n'invente rien.
2. Une clause peut relever de plusieurs critères, ou d'aucun.
3. Une clause neutre, informative ou protectrice du client n'est PAS toxique.
4. Pour chaque constat, cite le passage exact (excerpt) et justifie en une ou deux phrases.
5. severity : "low" (gênant), "med" (déséquilibre net), "high" (préjudice probable ou grave).
6. score : nombre entre 0 et 1 (confiance × gravité).
7. Propose une reformulation plus équitable (recommendation).

# Exemples
{examples}
- Clause : « Le client peut clôturer son compte à tout moment, sans frais. »
  → aucun constat (clause favorable au client).

# Sortie
Réponds UNIQUEMENT avec un JSON valide, sans texte autour, au format :
{{"findings": [{{"category": "<un de {', '.join(CODES)}>", "excerpt": "...",
  "explanation": "...", "severity": "low|med|high", "score": 0.0,
  "recommendation": "..."}}]}}
Si la clause n'est pas toxique : {{"findings": []}}"""


def build_user_prompt(clause_ref: str, text: str) -> str:
    return f"Clause à analyser ({clause_ref or 'sans référence'}) :\n\"\"\"\n{text}\n\"\"\""
