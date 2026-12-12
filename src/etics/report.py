"""Rapport d'analyse d'un document : lecture en base, export CSV et PDF.

Utilisé par l'interface Streamlit (`app.py`) ; indépendant de Streamlit pour rester testable.
"""
import csv
import io
from datetime import datetime
from pathlib import Path

from .criteria import CRITERIA
from .detector import SEVERITY_WEIGHT

SEVERITY_LABEL = {"high": "Élevée", "med": "Moyenne", "low": "Faible", None: "Aucune"}
CSV_COLUMNS = ["document", "clause", "page", "critere", "gravite", "score",
               "extrait", "explication", "recommandation"]


# ---------- Lecture en base ----------

def fetch_document(con, document_id: int) -> dict | None:
    row = con.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    return dict(row) if row else None


def fetch_clauses(con, document_id: int) -> list[dict]:
    """Clauses du document dans l'ordre, chacune avec ses constats et sa gravité maximale."""
    clauses: dict[int, dict] = {}
    for r in con.execute(
            """SELECT c.id, c.clause_ref, c.page_number, c.text,
                      cat.code, cat.name, f.severity, f.score_of_toxicity, f.excerpt,
                      f.explanation, f.recommendation
               FROM clauses c
               LEFT JOIN findings f ON f.clause_id = c.id
               LEFT JOIN categories cat ON cat.id = f.category_id
               WHERE c.document_id = ? ORDER BY c.id, f.score_of_toxicity DESC""",
            (document_id,)):
        cl = clauses.setdefault(r["id"], {"clause_ref": r["clause_ref"], "page": r["page_number"],
                                          "text": r["text"], "findings": [], "severity": None})
        if r["code"] is None:
            continue
        cl["findings"].append({"code": r["code"], "name": r["name"], "severity": r["severity"],
                               "score": r["score_of_toxicity"], "excerpt": r["excerpt"] or "",
                               "explanation": r["explanation"],
                               "recommendation": r["recommendation"] or ""})
        if SEVERITY_WEIGHT[r["severity"]] > SEVERITY_WEIGHT.get(cl["severity"], 0):
            cl["severity"] = r["severity"]
    return list(clauses.values())


def category_counts(clauses: list[dict]) -> dict[str, int]:
    """Nombre de constats par critère (les 5 critères, même à zéro, dans l'ordre officiel)."""
    counts = {c.code: 0 for c in CRITERIA}
    for cl in clauses:
        for f in cl["findings"]:
            counts[f["code"]] += 1
    return counts


# ---------- Exports ----------

def to_csv(doc: dict, clauses: list[dict]) -> bytes:
    """Un constat par ligne (mêmes colonnes que `etics.cli rapport --export`)."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLUMNS)
    for cl in clauses:
        for f in cl["findings"]:
            w.writerow([doc["filename"], cl["clause_ref"], cl["page"], f["code"], f["severity"],
                        f["score"], f["excerpt"], f["explanation"], f["recommendation"]])
    return buf.getvalue().encode("utf-8-sig")   # BOM : accents corrects à l'ouverture dans Excel


# Polices Unicode courantes ; à défaut, le texte est ramené au latin-1 (police Helvetica).
_FONT_CANDIDATES = [
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
]
_LATIN1_FIXES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-",
                               "…": "...", "œ": "oe", "Œ": "OE", "€": "EUR", "\u00a0": " ",
                               "•": "-", "‐": "-"})


def to_pdf(doc: dict, clauses: list[dict]) -> bytes:
    """Rapport PDF : synthèse, répartition par critère, puis chaque clause toxique."""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    family, clean = "Helvetica", (lambda s: str(s).translate(_LATIN1_FIXES)
                                  .encode("latin-1", "replace").decode("latin-1"))
    for regular, bold in _FONT_CANDIDATES:
        if Path(regular).exists():
            pdf.add_font("Unicode", "", regular)
            pdf.add_font("Unicode", "B", bold if Path(bold).exists() else regular)
            family, clean = "Unicode", str
            break

    def text(s, size=10, style="", h=5):
        pdf.set_font(family, style, size)
        pdf.multi_cell(0, h, clean(s), new_x="LMARGIN", new_y="NEXT")

    pdf.add_page()
    text("Rapport ETICS — toxicité éthique du contrat", 16, "B", 8)
    text(f"Document : {doc['filename']}", 11)
    verdict = "TOXIQUE" if doc["is_toxic"] else "acceptable"
    text(f"Score de risque : {doc['risk_score']}/100 — verdict : {verdict}", 11, "B")
    text(f"Modèle : {doc['model_used']} — analysé le {doc['analysed_at']} — "
         f"{len(clauses)} clauses, {sum(len(c['findings']) for c in clauses)} constats", 9)
    pdf.ln(3)

    text("Répartition par critère", 12, "B", 7)
    names = {c.code: c.name for c in CRITERIA}
    for code, n in category_counts(clauses).items():
        text(f"  {names[code]} : {n}", 10)
    pdf.ln(3)

    toxic = [c for c in clauses if c["findings"]]
    text("Clauses toxiques" if toxic else "Aucune clause toxique détectée.", 12, "B", 7)
    for cl in toxic:
        pdf.ln(2)
        text(f"{cl['clause_ref']} (p. {cl['page']}) — gravité {SEVERITY_LABEL[cl['severity']].lower()}",
             11, "B", 6)
        for f in cl["findings"]:
            text(f"• {f['name']} — gravité {SEVERITY_LABEL[f['severity']].lower()}, "
                 f"score {f['score']:.2f}", 10, "B")
            if f["excerpt"]:
                text(f"Extrait : « {f['excerpt']} »", 9)
            text(f"Justification : {f['explanation']}", 9)
            if f["recommendation"]:
                text(f"Reformulation proposée : {f['recommendation']}", 9)

    pdf.ln(4)
    text(f"Généré le {datetime.now():%d/%m/%Y %H:%M} par ETICS (projet M2EID2, USPN).", 8)
    return bytes(pdf.output())
