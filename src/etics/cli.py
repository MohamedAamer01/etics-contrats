"""Interface en ligne de commande.

    python -m etics.cli init-db
    python -m etics.cli analyser data/contrats/ --mode mock|llm
    python -m etics.cli rapport [--export data/rapport.csv]
    python -m etics.cli chat --document 1 [--llm]
"""
import argparse
import csv

from .config import DB_PATH
from .db import connect, init_db


def cmd_rapport(export=None):
    with connect() as con:
        docs = con.execute("SELECT id, filename, risk_score, is_toxic, model_used FROM documents"
                           " ORDER BY risk_score DESC").fetchall()
        print(f"{'id':>3}  {'fichier':<40} {'score':>6}  verdict   modèle")
        for d in docs:
            print(f"{d['id']:>3}  {d['filename'][:40]:<40} {d['risk_score']:>6}  "
                  f"{'TOXIQUE ' if d['is_toxic'] else 'ok      '}  {d['model_used']}")
        rows = con.execute(
            """SELECT d.filename, c.clause_ref, c.page_number, cat.code, f.severity,
                      f.score_of_toxicity, f.excerpt, f.explanation, f.recommendation
               FROM findings f JOIN clauses c ON c.id=f.clause_id
               JOIN documents d ON d.id=c.document_id JOIN categories cat ON cat.id=f.category_id
               ORDER BY d.filename, c.id""").fetchall()
        print("\nRépartition par critère :")
        for r in con.execute("""SELECT cat.code, COUNT(f.id) n FROM categories cat
                                LEFT JOIN findings f ON f.category_id=cat.id
                                GROUP BY cat.id ORDER BY cat.id"""):
            print(f"  {r['code']:<15} {r['n']}")
    if export:
        with open(export, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["document", "clause", "page", "critere", "gravite", "score",
                        "extrait", "explication", "recommandation"])
            w.writerows([tuple(r) for r in rows])
        print(f"\nExport : {export}")


def cmd_chat(document_id: int, use_llm: bool):
    from .chatbot import answer
    client = None
    if use_llm:
        from .llm import get_llm_client
        client = get_llm_client()
    print("Posez vos questions sur le contrat (ligne vide pour quitter).")
    while (q := input("\n> ").strip()):
        print(answer(q, document_id, use_llm, client))


def main():
    p = argparse.ArgumentParser(prog="etics")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    a = sub.add_parser("analyser")
    a.add_argument("chemin")
    a.add_argument("--mode", choices=["mock", "llm"], default="mock")
    r = sub.add_parser("rapport")
    r.add_argument("--export")
    c = sub.add_parser("chat")
    c.add_argument("--document", type=int, required=True)
    c.add_argument("--llm", action="store_true")
    args = p.parse_args()

    if args.cmd == "init-db":
        init_db()
        print(f"Base initialisée : {DB_PATH}")
    elif args.cmd == "analyser":
        from .pipeline import analyse_folder
        analyse_folder(args.chemin, args.mode)
    elif args.cmd == "rapport":
        cmd_rapport(args.export)
    elif args.cmd == "chat":
        cmd_chat(args.document, args.llm)


if __name__ == "__main__":
    main()
