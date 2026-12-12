# ETICS — Toxicité éthique des contrats bancaires

Projet M2EID2 (USPN), groupe M4. Pipeline : contrats non structurés (PDF, DOCX, TXT) → base
relationnelle + détection justifiée de la toxicité selon 5 critères → chatbot.

## 1. Ouvrir le projet dans VS Code avec Claude Code

1. Installer **VS Code ≥ 1.94**, puis l'extension **Claude Code** (éditeur : Anthropic) depuis
   l'onglet Extensions (rechercher « Claude Code »).
2. `Fichier > Ouvrir le dossier…` → choisir le dossier `etics-contrats`.
3. Ouvrir n'importe quel fichier, puis cliquer sur l'icône Claude (étoile orange) en haut à droite.
4. Se connecter : abonnement Claude payant (Pro, Max, Team…) **ou** compte Claude Console (API).
5. Claude Code lit automatiquement `CLAUDE.md` : il connaît déjà le sujet, les 5 critères,
   l'architecture et les commandes.

Commandes personnalisées du projet (tapez `/` dans le panneau Claude) :
- `/analyser-contrat data/contrats/mon_contrat.pdf` : analyse + résumé des clauses toxiques
- `/evaluer` : construit une vérité terrain et calcule précision / rappel / F1

Exemples de demandes à faire à Claude dans VS Code :
- « Ajoute une interface Streamlit pour charger un contrat et afficher les clauses toxiques en couleur. »
- « Remplace la recherche par mots-clés du chatbot par des embeddings (sentence-transformers). »
- « Analyse les faux positifs du mode mock sur l'article 3 et corrige le détecteur. »
- « Migre la base vers PostgreSQL + pgvector. »

> ⚠️ L'abonnement qui fait tourner Claude Code dans VS Code ne fournit pas de clé pour le
> **code du projet**. Pour le mode `--mode llm`, il faut une clé API (Claude Console) dans `.env`.
> Sans clé, utilisez `--mode mock`, ou adaptez `src/etics/llm.py` pour un autre LLM (Ollama, Mistral…).

## 2. Installation

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
cp .env.example .env               # puis choisir ETICS_LLM_PROVIDER (anthropic|gemini) et sa clé
```

## 3. Utilisation

```bash
python -m etics.cli init-db
python -m etics.cli analyser data/contrats/ --mode mock   # baseline mots-clés, hors ligne
python -m etics.cli analyser data/contrats/ --mode llm    # analyse par LLM
python -m etics.cli rapport --export data/rapport.csv
python -m etics.cli chat --document 1 --llm
streamlit run app.py               # interface web : http://localhost:8501
pytest -q
```

## 4. Structure

```
CLAUDE.md                    contexte du projet pour Claude Code
.claude/commands/            commandes /analyser-contrat et /evaluer
sql/schema.sql               documents, clauses, categories, findings, chat_sessions
src/etics/
  criteria.py                les 5 critères (définitions, exemples, mots-clés)
  parsing.py                 extraction PDF / DOCX / TXT page par page
  chunking.py                découpage par article (évite le dépassement de contexte)
  prompts.py                 prompt système : Définition / Règles / Exemples / Sortie JSON
  llm.py                     clients LLM : Claude (Anthropic) ou Gemini (Google)
  detector.py                détecteurs mock et LLM, validation JSON, score du document
  pipeline.py                orchestration et insertion en base
  chatbot.py                 questions-réponses sur un contrat (RAG simple)
  cli.py                     ligne de commande
  report.py                  rapport d'un document (lecture en base, export CSV / PDF)
  evaluation.py              précision / rappel / F1 contre data/annotations.csv
app.py                       interface web Streamlit (analyse, rapport, chatbot)
data/contrats/               corpus (un exemple fictif reprenant les clauses de la présentation)
tests/                       tests pytest
```
