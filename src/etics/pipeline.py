"""Pipeline complet : corpus → parsing → chunking → détection → validation → base."""
from datetime import datetime
from pathlib import Path

from .chunking import chunk_pages
from .config import DB_PATH, TOXIC_THRESHOLD
from .db import connect, category_ids, init_db
from .detector import document_risk_score, get_detector
from .parsing import extract_pages, guess_language, list_documents


def analyse_document(path: Path, detector, db_path=DB_PATH, verbose=True, progress=None) -> dict:
    """Analyse un contrat et l'enregistre en base.

    `progress(i, n)` est appelé après chaque clause (barre de progression de l'interface).
    """
    pages = extract_pages(path)
    chunks = chunk_pages(pages)
    all_findings = []

    with connect(db_path) as con:
        cats = category_ids(con)
        con.execute("DELETE FROM documents WHERE filename = ?", (path.name,))  # ré-analyse
        cur = con.execute(
            "INSERT INTO documents(filename, doc_type, language, nb_pages, analysed_at, model_used)"
            " VALUES (?,?,?,?,?,?)",
            (path.name, "contrat bancaire", guess_language("\n".join(pages)), len(pages),
             datetime.now().isoformat(timespec="seconds"), detector.name),
        )
        doc_id = cur.lastrowid

        for i, ch in enumerate(chunks, 1):
            clause_id = con.execute(
                "INSERT INTO clauses(document_id, clause_ref, page_number, text) VALUES (?,?,?,?)",
                (doc_id, ch.clause_ref, ch.page_number, ch.text),
            ).lastrowid
            findings = detector.analyse(ch.clause_ref, ch.text)
            for f in findings:
                con.execute(
                    "INSERT INTO findings(clause_id, category_id, explanation, excerpt, severity,"
                    " score_of_toxicity, recommendation) VALUES (?,?,?,?,?,?,?)",
                    (clause_id, cats[f.category], f.explanation, f.excerpt, f.severity,
                     f.score, f.recommendation),
                )
            all_findings.extend(findings)
            if progress:
                progress(i, len(chunks))
            if verbose:
                tag = ", ".join(f.category for f in findings) or "-"
                print(f"  [{i}/{len(chunks)}] {ch.clause_ref[:40]:<40} {tag}")

        risk = document_risk_score(all_findings, len(chunks))
        con.execute("UPDATE documents SET risk_score=?, is_toxic=? WHERE id=?",
                    (risk, int(risk >= TOXIC_THRESHOLD), doc_id))

    return {"document_id": doc_id, "filename": path.name, "clauses": len(chunks),
            "findings": len(all_findings), "risk_score": risk,
            "is_toxic": risk >= TOXIC_THRESHOLD}


def analyse_folder(folder, mode="mock", db_path=DB_PATH) -> list[dict]:
    init_db(db_path)
    detector = get_detector(mode)
    results = []
    for path in list_documents(folder):
        print(f"\n▶ {path.name}")
        res = analyse_document(path, detector, db_path)
        verdict = "TOXIQUE" if res["is_toxic"] else "acceptable"
        print(f"  → {res['findings']} constats, score {res['risk_score']}/100 : {verdict}")
        results.append(res)
    return results
