"""Les 5 critères de toxicité éthique — source unique de vérité.

Utilisé à la fois par le prompt builder (LLM) et par le détecteur mock (mots-clés).
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Criterion:
    id: int
    code: str
    name: str
    definition: str
    toxic_example: str
    why: str
    keywords: tuple[str, ...] = field(default_factory=tuple)  # pour le mode mock


CRITERIA: list[Criterion] = [
    Criterion(
        1, "EQUILIBRE", "Équilibre entre les parties",
        "La clause donne à la banque un pouvoir unilatéral ou des droits sans contrepartie "
        "pour le client (modification, résiliation, exonération de responsabilité).",
        "La banque peut modifier unilatéralement les conditions du contrat à tout moment.",
        "Le client ne peut qu'accepter ou résilier : son consentement n'est plus vraiment libre.",
        ("unilatéralement", "à tout moment", "sans préavis", "seule appréciation",
         "discrétion", "ne saurait être tenue responsable", "exonère", "sans indemnité"),
    ),
    Criterion(
        2, "TRANSPARENCE", "Transparence",
        "La clause est vague, renvoie à des documents non fournis, ou ne précise ni montant, "
        "ni critère, ni délai, si bien que le client ne sait pas à quoi il s'engage.",
        "Les conditions tarifaires peuvent évoluer selon les modalités définies par l'établissement.",
        "Aucun montant ni critère n'est donné : le client signe sans savoir à quoi il s'engage.",
        ("selon les modalités définies", "peuvent évoluer", "le cas échéant",
         "conditions en vigueur", "définies par l'établissement", "frais éventuels",
         "barème disponible"),
    ),
    Criterion(
        3, "VULNERABLES", "Protection des personnes vulnérables",
        "La clause pénalise lourdement ou automatiquement les clients fragiles (difficultés "
        "financières, personnes âgées, peu instruites) sans alerte, plafond ni accompagnement.",
        "Tout incident de paiement entraîne l'application immédiate de frais, sans alerte préalable.",
        "Un seul incident peut déclencher une cascade de frais chez un client déjà en difficulté.",
        ("incident de paiement", "sans alerte", "immédiate", "pénalité", "frais de rejet",
         "commission d'intervention", "majoration", "intérêts de retard"),
    ),
    Criterion(
        4, "DONNEES", "Données personnelles",
        "La clause autorise une collecte, un usage ou un partage des données du client "
        "au-delà du nécessaire, sans consentement spécifique ni possibilité de refus.",
        "Le client autorise la banque à communiquer ses données à ses partenaires à des fins commerciales.",
        "Le client perd la maîtrise de ses données personnelles.",
        ("données", "partenaires", "fins commerciales", "prospection", "communiquer",
         "transmettre", "tiers", "profilage"),
    ),
    Criterion(
        5, "DISCRIMINATION", "Discrimination",
        "La clause traite différemment des clients dans une situation comparable "
        "(nationalité, résidence, âge, sexe, handicap...) sans justification suffisante.",
        "Les clients non-résidents doivent fournir des justificatifs supplémentaires et supportent "
        "des frais de tenue de compte majorés.",
        "Deux clients dans la même situation sont traités différemment sans raison qui le justifie.",
        ("non-résident", "nationalité", "étranger", "âge", "sexe", "handicap",
         "majorés", "supplémentaires"),
    ),
]

BY_CODE = {c.code: c for c in CRITERIA}
CODES = tuple(BY_CODE)
