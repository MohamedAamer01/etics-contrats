"""Évaluation du détecteur : constats en base vs vérité terrain annotée à la main.

Vérité terrain : `data/annotations.csv`, colonnes `filename,clause_ref,category`
(+ `proposition_claude,valide,commentaire` pendant la validation humaine).
- une ligne par (clause, critère toxique) ; une clause peut avoir plusieurs lignes ;
- `category = AUCUNE` : clause relue et jugée saine (sert de négatif) ;
- si la colonne `valide` existe, seules les lignes `valide = oui` sont prises en compte.

`clause_ref` reprend l'en-tête de la clause tel qu'il est stocké en base (`clauses.clause_ref`),
ou un préfixe de cet en-tête : « Article 20 » désigne « Article 20 - Modification… », mais ni
« Article 2 » ni « Article 20.1 ». Les morceaux « (suite n) » sont rattachés à leur clause.
Un en-tête exact l'emporte ; un préfixe qui désigne plusieurs clauses est signalé ambigu.

Unité évaluée : le triplet (fichier, clause, critère). Seules les clauses annotées sont
évaluées : un constat sur une clause non relue n'est compté ni juste ni faux, ce qui permet
d'annoter un échantillon de clauses sans relire chaque contrat en entier.

Usage :
    python -m etics.evaluation --db data/etics_mock.db --db data/etics_llm.db
"""
import argparse
import csv
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .config import DB_PATH, ROOT
from .criteria import CODES

ANNOTATIONS_PATH = ROOT / "data" / "annotations.csv"
NONE_LABEL = "AUCUNE"

_SUITE_RE = re.compile(r"\s*\(suite \d+\)\s*$", re.IGNORECASE)
_ART_RE = re.compile(r"^art\.?\s+", re.IGNORECASE)

Key = tuple[str, str]  # (filename, référence de clause normalisée)


def normalize_ref(ref: str) -> str:
    """Minuscules, espaces compactés, « Art. » → « article », sans « (suite n) »."""
    ref = _SUITE_RE.sub("", " ".join(str(ref).split())).strip()
    return _ART_RE.sub("article ", ref).lower()


def ref_matches(annotated: str, stored: str) -> bool:
    """Vrai si l'en-tête stocké est égal à la référence annotée ou commence par elle.

    Le caractère qui suit le préfixe ne doit prolonger ni un mot ni un numéro :
    « article 2 » ne désigne pas « article 20 » ni « article 2.1 ».
    """
    if not stored.startswith(annotated):
        return False
    rest = stored[len(annotated):]
    if not rest:
        return True
    if rest[0].isalnum():
        return False
    return not (rest[0] in ".," and rest[1:2].isdigit())


def is_validated(row: dict) -> bool:
    """Ligne retenue : pas de colonne `valide` (format court) ou `valide = oui`."""
    return "valide" not in row or (row["valide"] or "").strip().lower() == "oui"


def load_annotations(path=ANNOTATIONS_PATH) -> dict[Key, set[str]]:
    """Lit la vérité terrain validée. Lève ValueError sur une catégorie inconnue."""
    gold: dict[Key, set[str]] = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for n, row in enumerate(csv.DictReader(fh), start=2):
            if not is_validated(row):
                continue
            fname, ref = row["filename"].strip(), row["clause_ref"].strip()
            cat = (row["category"] or NONE_LABEL).strip().upper()
            if not fname or not ref:
                continue
            if cat != NONE_LABEL and cat not in CODES:
                raise ValueError(f"{path}:{n} : catégorie inconnue « {cat} »")
            labels = gold.setdefault((fname, normalize_ref(ref)), set())
            if cat != NONE_LABEL:
                labels.add(cat)
    return gold


def load_predictions(db_path=DB_PATH) -> tuple[dict[Key, set[str]], set[str], str]:
    """Constats en base → ({(fichier, clé): critères}, fichiers analysés, modèle)."""
    con = sqlite3.connect(db_path)
    try:
        docs = con.execute("SELECT filename, model_used FROM documents").fetchall()
        rows = con.execute(
            """SELECT d.filename, c.clause_ref, cat.code
               FROM clauses c JOIN documents d ON d.id = c.document_id
               LEFT JOIN findings f ON f.clause_id = c.id
               LEFT JOIN categories cat ON cat.id = f.category_id""").fetchall()
    finally:
        con.close()
    pred: dict[Key, set[str]] = {}
    for fname, ref, code in rows:
        labels = pred.setdefault((fname, normalize_ref(ref or "")), set())
        if code:
            labels.add(code)
    models = sorted({m for _, m in docs if m})
    return pred, {f for f, _ in docs}, ", ".join(models) or "?"


@dataclass
class Scores:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self):
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else None

    @property
    def recall(self):
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else None

    @property
    def f1(self):
        p, r = self.precision, self.recall
        if p is None or r is None:
            return None
        return 2 * p * r / (p + r) if p + r else 0.0


@dataclass
class Report:
    label: str
    per_criterion: dict[str, Scores]
    micro: Scores
    macro: dict[str, float | None]
    clauses_evaluated: int
    missing_documents: list[str]   # annotés mais absents de la base : exclus
    unmatched_clauses: list[Key]   # annotées mais introuvables dans la base : comptées sans constat
    ambiguous_clauses: list[Key]   # annotation qui désigne plusieurs clauses : constats réunis


def evaluate(gold: dict[Key, set[str]], pred: dict[Key, set[str]],
             analysed_files: set[str], label: str = "") -> Report:
    per = {code: Scores() for code in CODES}
    missing_docs = sorted({f for f, _ in gold if f not in analysed_files})
    by_file: dict[str, list[str]] = {}
    for fname, ref in pred:
        by_file.setdefault(fname, []).append(ref)
    unmatched, ambiguous, n = [], [], 0
    for key, truth in gold.items():
        fname, ann = key
        if fname not in analysed_files:
            continue
        refs = [r for r in by_file.get(fname, []) if ref_matches(ann, r)]
        if ann in refs:          # un en-tête exact l'emporte sur les préfixes (ex. sommaire)
            refs = [ann]
        if not refs:
            unmatched.append(key)
        elif len(refs) > 1:
            ambiguous.append(key)
        found = set().union(*(pred[(fname, r)] for r in refs))
        n += 1
        for code in CODES:
            s = per[code]
            if code in found and code in truth:
                s.tp += 1
            elif code in found:
                s.fp += 1
            elif code in truth:
                s.fn += 1
    micro = Scores(sum(s.tp for s in per.values()), sum(s.fp for s in per.values()),
                   sum(s.fn for s in per.values()))

    def mean(values):
        values = [v for v in values if v is not None]
        return sum(values) / len(values) if values else None

    macro = {m: mean(getattr(s, m) for s in per.values()) for m in ("precision", "recall", "f1")}
    return Report(label, per, micro, macro, n, missing_docs, unmatched, ambiguous)


# ---------- Affichage ----------

def _fmt(x):
    return "—" if x is None else f"{x:.2f}"


def format_comparison(reports: list[Report]) -> str:
    """Tableau Markdown : une ligne par critère, colonnes P / R / F1 par mode."""
    head = "| Critère | " + " | ".join(
        f"{r.label} P | {r.label} R | {r.label} F1 | {r.label} VP/FP/FN" for r in reports) + " |"
    sep = "|---|" + "---:|---:|---:|---:|" * len(reports)
    lines = [head, sep]
    rows = [(code, [r.per_criterion[code] for r in reports]) for code in CODES]
    rows.append(("**Global (micro)**", [r.micro for r in reports]))
    for name, scores in rows:
        cells = [f"{_fmt(s.precision)} | {_fmt(s.recall)} | {_fmt(s.f1)} | {s.tp}/{s.fp}/{s.fn}"
                 for s in scores]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    cells = [f"{_fmt(r.macro['precision'])} | {_fmt(r.macro['recall'])} | {_fmt(r.macro['f1'])} | "
             for r in reports]
    lines.append("| **Global (macro)** | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def run(annotations, db_paths, labels=None) -> list[Report]:
    gold = load_annotations(annotations)
    reports = []
    for i, db in enumerate(db_paths):
        pred, files, model = load_predictions(db)
        label = labels[i] if labels and i < len(labels) else model
        reports.append(evaluate(gold, pred, files, label))
    return reports


def main(argv=None):
    p = argparse.ArgumentParser(prog="etics.evaluation", description=__doc__.splitlines()[0])
    p.add_argument("--annotations", type=Path, default=ANNOTATIONS_PATH)
    p.add_argument("--db", type=Path, action="append",
                   help="base à évaluer (répéter l'option pour comparer plusieurs modes)")
    p.add_argument("--label", action="append", help="nom de colonne pour chaque --db")
    args = p.parse_args(argv)

    with open(args.annotations, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    kept = sum(is_validated(r) for r in rows)
    print(f"Annotations : {kept} ligne(s) validée(s) sur {len(rows)} ; les autres sont ignorées.\n")
    if not kept:
        print("Aucune ligne validée (valide = oui) : rien à évaluer.")
        return

    reports = run(args.annotations, args.db or [DB_PATH], args.label)
    print(format_comparison(reports))
    for r in reports:
        print(f"\n[{r.label}] {r.clauses_evaluated} clauses annotées évaluées.")
        if r.missing_documents:
            print(f"  Documents annotés absents de la base (exclus) : {', '.join(r.missing_documents)}")
        for fname, key in r.unmatched_clauses:
            print(f"  Clause annotée introuvable en base (comptée sans constat) : {fname} / {key}")
        for fname, key in r.ambiguous_clauses:
            print(f"  Référence ambiguë (plusieurs clauses réunies) : {fname} / {key}")


if __name__ == "__main__":
    main()
