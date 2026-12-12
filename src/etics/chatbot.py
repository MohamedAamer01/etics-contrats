"""Chatbot : interroger un contrat analysé (RAG simple par mots-clés, embeddings à venir)."""
import re
import uuid

from .config import DB_PATH
from .db import connect

STOP = set("le la les de des du un une et ou en à au aux est que qui quoi quel quelle"
           " quels quelles dans pour sur par avec ce cette ces il elle mon ma mes".split())


def _tokens(s: str) -> set[str]:
    return {w for w in re.findall(r"\w+", s.lower()) if len(w) > 2 and w not in STOP}


def retrieve(con, document_id: int, question: str, k: int = 4):
    """Retrieval : les k clauses les plus proches de la question (recouvrement de mots)."""
    q = _tokens(question)
    rows = con.execute(
        "SELECT id, clause_ref, page_number, text FROM clauses WHERE document_id=?",
        (document_id,)).fetchall()
    scored = sorted(rows, key=lambda r: len(q & _tokens(r["text"])), reverse=True)
    return [r for r in scored[:k] if q & _tokens(r["text"])]


def findings_summary(con, document_id: int) -> str:
    rows = con.execute(
        """SELECT c.clause_ref, c.page_number, cat.name, f.severity, f.explanation
           FROM findings f JOIN clauses c ON c.id=f.clause_id
           JOIN categories cat ON cat.id=f.category_id
           WHERE c.document_id=? ORDER BY f.score_of_toxicity DESC""", (document_id,)).fetchall()
    return "\n".join(f"- {r[0]} (p.{r[1]}) [{r[2]}, {r[3]}] {r[4]}" for r in rows) or "Aucun constat."


def answer(question: str, document_id: int, use_llm: bool, client=None, db_path=DB_PATH) -> str:
    with connect(db_path) as con:
        passages = retrieve(con, document_id, question)
        context = "\n\n".join(f"[{p['clause_ref']}, p.{p['page_number']}]\n{p['text']}"
                              for p in passages)
        if use_llm:
            system = ("Tu réponds aux questions d'un client sur son contrat bancaire, en français, "
                      "uniquement à partir des extraits fournis et des constats de toxicité. "
                      "Cite les articles. Si l'information n'y est pas, dis-le.")
            user = (f"Extraits du contrat :\n{context or '(aucun extrait pertinent)'}\n\n"
                    f"Constats de toxicité :\n{findings_summary(con, document_id)}\n\n"
                    f"Question : {question}")
            response = client.complete(system, user)
        else:
            response = ("Clauses les plus pertinentes :\n\n" + context) if context else \
                       "Aucune clause pertinente trouvée."
        con.execute("INSERT INTO chat_sessions(user_uid, document_id, question, response)"
                    " VALUES (?,?,?,?)", (str(uuid.uuid4()), document_id, question, response))
    return response
