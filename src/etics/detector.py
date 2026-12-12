"""Détection + validation des constats de toxicité.

Deux modes :
- "llm"  : le LLM analyse chaque clause avec le prompt structuré ;
- "mock" : détecteur à mots-clés (baseline, hors ligne, utile pour tests et comparaison).
"""
import json
import re
from dataclasses import dataclass, asdict

from .criteria import BY_CODE, CRITERIA
from .prompts import build_system_prompt, build_user_prompt

SEVERITIES = {"low", "med", "high"}
SEVERITY_WEIGHT = {"low": 1, "med": 2, "high": 3}


@dataclass
class Finding:
    category: str
    excerpt: str
    explanation: str
    severity: str
    score: float
    recommendation: str = ""

    def to_dict(self):
        return asdict(self)


# ---------- Validation de la sortie LLM ----------

def parse_llm_json(raw: str) -> list[Finding]:
    """Extrait et valide le JSON renvoyé par le LLM. Ignore les constats invalides."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return []
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return []
    out = []
    for f in data.get("findings", []):
        cat = str(f.get("category", "")).upper()
        sev = str(f.get("severity", "")).lower()
        if cat not in BY_CODE or sev not in SEVERITIES:
            continue
        try:
            score = min(max(float(f.get("score", 0)), 0.0), 1.0)
        except (TypeError, ValueError):
            score = 0.0
        out.append(Finding(cat, str(f.get("excerpt", ""))[:500],
                           str(f.get("explanation", "")).strip() or "(non justifié)",
                           sev, score, str(f.get("recommendation", ""))))
    return out


# ---------- Détecteurs ----------

class MockDetector:
    name = "mock-keywords"

    def analyse(self, clause_ref: str, text: str) -> list[Finding]:
        low = text.lower()
        found = []
        for c in CRITERIA:
            hits = [k for k in c.keywords if k in low]
            if not hits:
                continue
            n = len(hits)
            sev = "high" if n >= 3 else "med" if n == 2 else "low"
            found.append(Finding(
                c.code, ", ".join(hits),
                f"Mots-clés détectés ({', '.join(hits)}) évoquant : {c.name.lower()}.",
                sev, min(0.3 + 0.2 * n, 0.9),
            ))
        return found


class LLMDetector:
    def __init__(self, client=None):
        from .llm import get_llm_client
        self.client = client or get_llm_client()
        self.name = getattr(self.client, "model", "llm")
        self.system = build_system_prompt()

    def analyse(self, clause_ref: str, text: str) -> list[Finding]:
        raw = self.client.complete(self.system, build_user_prompt(clause_ref, text),
                                   json_output=True)
        return parse_llm_json(raw)


def get_detector(mode: str):
    return MockDetector() if mode == "mock" else LLMDetector()


# ---------- Rassemblage : score du document ----------

def document_risk_score(findings: list[Finding], nb_clauses: int) -> float:
    """Score 0–100 : somme pondérée des constats, normalisée par le nombre de clauses."""
    if not findings or nb_clauses == 0:
        return 0.0
    raw = sum(SEVERITY_WEIGHT[f.severity] * f.score for f in findings)
    density = raw / nb_clauses                 # gravité moyenne par clause
    worst = max(SEVERITY_WEIGHT[f.severity] * f.score for f in findings)
    return round(min(100.0, 100 * (0.6 * min(density, 1.0) + 0.4 * worst / 3)), 1)
