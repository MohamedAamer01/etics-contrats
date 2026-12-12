"""Interface web ETICS (Streamlit) : analyser un contrat bancaire et l'interroger.

Lancement, depuis la racine du projet :
    streamlit run app.py
"""
import hashlib
import html
import sys
import tempfile
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # sans `pip install -e .`

from etics.chatbot import answer                                    # noqa: E402
from etics.config import (DB_PATH, KEY_NAMES, LLM_API_KEY, LLM_MODEL,  # noqa: E402
                          LLM_PROVIDER, TOXIC_THRESHOLD)
from etics.criteria import CRITERIA                                 # noqa: E402
from etics.db import connect, init_db                               # noqa: E402
from etics.detector import get_detector                             # noqa: E402
from etics.parsing import SUPPORTED                                 # noqa: E402
from etics.pipeline import analyse_document                         # noqa: E402
from etics.report import (SEVERITY_LABEL, category_counts, fetch_clauses,  # noqa: E402
                          fetch_document, to_csv, to_pdf)

# Couleurs de statut (jamais seules : toujours accompagnées d'une icône et d'un libellé)
SEVERITY_STYLE = {
    "high": ("#dc3c3d", "🔴"),
    "med": ("#f18a59", "🟠"),
    "low": ("#fbb315", "🟡"),
    None: ("#0aac23", "🟢"),
}
BAR_COLOR = "#257de0"
CRITERION_NAME = {c.code: c.name for c in CRITERIA}

st.set_page_config(page_title="ETICS — toxicité des contrats bancaires", page_icon="⚖️",
                   layout="wide")
init_db(DB_PATH)
state = st.session_state
state.setdefault("analysis", None)   # {"sha", "mode", "doc_id", "filename"}
state.setdefault("chats", {})        # doc_id -> [(rôle, message)]


# ---------- Barre latérale : dépôt et analyse ----------

with st.sidebar:
    st.title("⚖️ ETICS")
    st.caption("Toxicité éthique des contrats bancaires — 5 critères : équilibre, transparence, "
               "personnes vulnérables, données personnelles, discrimination.")
    upload = st.file_uploader("Contrat bancaire", type=[e.lstrip(".") for e in sorted(SUPPORTED)])
    mode = st.radio("Mode d'analyse", ["mock", "llm"], horizontal=True,
                    help="mock : mots-clés, hors ligne et gratuit. llm : analyse par Claude, "
                         "plus fine mais un appel API par clause.")
    if mode == "llm":
        if LLM_API_KEY:
            st.caption(f"LLM : **{LLM_PROVIDER}** · `{LLM_MODEL}` (réglable dans `.env`)")
        else:
            st.error(f"{KEY_NAMES.get(LLM_PROVIDER, 'Clé API')} absente : renseignez-la dans "
                     "`.env` puis relancez l'application, ou utilisez le mode mock.")
    run = st.button("Analyser le contrat", type="primary", width="stretch",
                    disabled=upload is None or (mode == "llm" and not LLM_API_KEY))

if upload is None:
    state.analysis = None
else:
    sha = hashlib.sha256(upload.getvalue()).hexdigest()
    current = state.analysis
    if current and current["sha"] != sha:
        state.analysis = current = None          # nouveau fichier : on oublie l'ancien résultat
    if run:
        bar = st.progress(0.0, text="Découpage du contrat…")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / Path(upload.name).name
                path.write_bytes(upload.getvalue())
                res = analyse_document(
                    path, get_detector(mode), DB_PATH, verbose=False,
                    progress=lambda i, n: bar.progress(i / n, text=f"Analyse des clauses : {i}/{n}"))
            state.analysis = {"sha": sha, "mode": mode, "doc_id": res["document_id"],
                              "filename": upload.name}
        except Exception as exc:                 # PDF illisible, erreur API…
            st.error(f"L'analyse a échoué : {exc}")
        finally:
            bar.empty()

analysis = state.analysis
doc = clauses = None
if analysis:
    with connect(DB_PATH) as con:
        doc = fetch_document(con, analysis["doc_id"])
        clauses = fetch_clauses(con, analysis["doc_id"]) if doc else None

if not doc:
    st.header("Analyse de la toxicité éthique d'un contrat bancaire")
    st.info("Déposez un contrat (PDF, DOCX ou TXT) dans le panneau de gauche, choisissez le mode, "
            "puis cliquez sur **Analyser le contrat**.")
    st.stop()

if analysis["mode"] != mode:
    st.warning(f"Résultats du mode **{analysis['mode']}** : cliquez sur « Analyser le contrat » "
               f"pour relancer en mode **{mode}**.")

st.header(doc["filename"])
tab_analyse, tab_chat = st.tabs(["📊 Analyse", "💬 Chatbot"])


# ---------- Onglet Analyse ----------

with tab_analyse:
    n_findings = sum(len(c["findings"]) for c in clauses)
    n_toxic = sum(1 for c in clauses if c["findings"])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Score de risque", f"{doc['risk_score']:.0f} / 100",
              help=f"Le document est déclaré toxique à partir de {TOXIC_THRESHOLD:.0f}/100.")
    c2.metric("Verdict", "🔴 Toxique" if doc["is_toxic"] else "🟢 Acceptable")
    c3.metric("Clauses toxiques", f"{n_toxic} / {len(clauses)}")
    c4.metric("Constats", n_findings)
    st.caption(f"Modèle : {doc['model_used']} · analysé le {doc['analysed_at']}")

    st.subheader("Répartition des constats par critère")
    counts = category_counts(clauses)
    data = pd.DataFrame({"Critère": [CRITERION_NAME[k] for k in counts],
                         "Constats": list(counts.values())})
    bars = alt.Chart(data).mark_bar(color=BAR_COLOR, cornerRadiusEnd=4, height=22).encode(
        x=alt.X("Constats:Q", title="Nombre de constats", axis=alt.Axis(tickMinStep=1, grid=True)),
        y=alt.Y("Critère:N", sort=None, title=None),
        tooltip=["Critère", "Constats"])
    labels = bars.mark_text(align="left", dx=4).encode(text="Constats:Q", color=alt.value("gray"))
    st.altair_chart((bars + labels).properties(height=200), width="stretch")
    with st.expander("Voir les données du graphique"):
        st.dataframe(data, hide_index=True, width="stretch")

    d1, d2, _ = st.columns([1, 1, 3])
    stem = Path(doc["filename"]).stem
    d1.download_button("⬇️ Rapport CSV", to_csv(doc, clauses), f"rapport_{stem}.csv", "text/csv",
                       width="stretch")
    d2.download_button("⬇️ Rapport PDF", to_pdf(doc, clauses), f"rapport_{stem}.pdf",
                       "application/pdf", width="stretch")

    st.subheader("Clauses")
    f1, f2 = st.columns([1, 2])
    only_toxic = f1.toggle("Clauses toxiques seulement", value=True)
    severities = f2.multiselect("Gravité", ["high", "med", "low"], default=["high", "med", "low"],
                                format_func=lambda s: SEVERITY_LABEL[s])
    shown = [c for c in clauses
             if (c["severity"] in severities) or (not only_toxic and c["severity"] is None)]
    if not shown:
        st.info("Aucune clause ne correspond aux filtres.")
    for cl in shown:
        color, icon = SEVERITY_STYLE[cl["severity"]]
        codes = ", ".join(dict.fromkeys(CRITERION_NAME[f["code"]] for f in cl["findings"]))
        title = (f"{icon} {cl['clause_ref'] or 'Sans référence'} · p. {cl['page']} · "
                 f"gravité {SEVERITY_LABEL[cl['severity']].lower()}" + (f" · {codes}" if codes else ""))
        with st.expander(title, expanded=cl["severity"] == "high"):
            st.markdown(
                f"<div style='border-left:5px solid {color};padding:0.4rem 0.8rem;"
                f"white-space:pre-wrap;font-size:0.9rem'>{html.escape(cl['text'])}</div>",
                unsafe_allow_html=True)
            for f in cl["findings"]:
                f_icon = SEVERITY_STYLE[f["severity"]][1]
                st.markdown(f"**{f_icon} {CRITERION_NAME[f['code']]}** — gravité "
                            f"{SEVERITY_LABEL[f['severity']].lower()}, score {f['score']:.2f}")
                if f["excerpt"]:
                    st.markdown(f"> {f['excerpt']}")
                st.markdown(f"**Justification :** {f['explanation']}")
                if f["recommendation"]:
                    st.success(f"**Reformulation proposée :** {f['recommendation']}")
                else:
                    st.caption("Pas de reformulation : le mode mock n'en produit pas.")


# ---------- Onglet Chatbot ----------

with tab_chat:
    can_llm = bool(LLM_API_KEY)
    use_llm = st.toggle("Réponses rédigées par le LLM", value=can_llm, disabled=not can_llm,
                        help=None if can_llm else "Sans clé API, le chatbot renvoie les clauses "
                                                  "les plus pertinentes pour la question.")
    history = state.chats.setdefault(doc["id"], [])
    for role, msg in history:
        st.chat_message(role).markdown(msg)
    if question := st.chat_input("Posez une question sur ce contrat…"):
        st.chat_message("user").markdown(question)
        with st.chat_message("assistant"), st.spinner("Recherche dans le contrat…"):
            try:
                client = None
                if use_llm:
                    from etics.llm import get_llm_client
                    client = get_llm_client()
                reply = answer(question, doc["id"], use_llm, client, DB_PATH)
            except Exception as exc:
                reply = f"Erreur : {exc}"
            st.markdown(reply)
        history += [("user", question), ("assistant", reply)]
