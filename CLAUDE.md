# CLAUDE.md — Projet ETICS : toxicité éthique des contrats bancaires

Ce fichier est lu automatiquement par Claude Code au démarrage. Il décrit le projet,
ses conventions et les commandes utiles.

## Contexte

Projet annuel Master 2 M2EID2 (Université Sorbonne Paris Nord, M. F. Boufarès), groupe M4.
Sujet : « Des données NON structurées vers les données structurées — Les LLM au service de la
toxicité dans les contrats ». Domaine choisi : **les contrats bancaires**
(conditions générales, conventions de compte, contrats de crédit, tarifs).

Double objectif :
1. **Structurer** : transformer des contrats non structurés (PDF, DOCX, TXT) en base de données
   relationnelle exploitable (documents, clauses, constats de toxicité).
2. **Détecter et justifier** la toxicité éthique de chaque clause et donner un score de risque
   par document. Un **chatbot** permet ensuite d'interroger les contrats analysés.

Important : « toxique » signifie ici *éthiquement problématique*, même si la clause est légale.

## Les 5 critères de toxicité (table `categories`)

| code | critère | exemple de clause toxique |
|---|---|---|
| `EQUILIBRE` | Équilibre entre les parties | « La banque peut modifier unilatéralement les conditions du contrat à tout moment. » |
| `TRANSPARENCE` | Transparence | « Les conditions tarifaires peuvent évoluer selon les modalités définies par l'établissement. » |
| `VULNERABLES` | Protection des personnes vulnérables | « Tout incident de paiement entraîne l'application immédiate de frais, sans alerte préalable. » |
| `DONNEES` | Données personnelles | « Le client autorise la banque à communiquer ses données à ses partenaires à des fins commerciales. » |
| `DISCRIMINATION` | Discrimination | « Les clients non-résidents supportent des frais de tenue de compte majorés. » |

Les définitions complètes sont dans `src/etics/criteria.py` (source unique de vérité).

## Architecture

```
data/contrats/  →  parsing.py  →  chunking.py  →  prompts.py  →  llm.py  →  detector.py  →  db.py  →  chatbot.py
   Corpus          Parsing         Découpage       Prompt builder   LLM      Validation +     Base       Chatbot
                                   (par article)                             rassemblage      SQLite
```

- **Problème de fenêtre de contexte** : un contrat de 20 pages ne doit jamais être envoyé d'un
  bloc. On découpe par article/clause (`chunking.py`) et on analyse chaque morceau séparément.
- **Prompt système** structuré en 4 sections : `# Définition`, `# Règles`, `# Exemples`, `# Sortie`.
- **Sortie du LLM** : JSON strict, validé dans `detector.py` avant insertion en base.
- **Mode `mock`** : détecteur à base de mots-clés, sans appel API, pour tester hors ligne.
- **Fournisseur LLM** (`llm.py`) : Claude (`ANTHROPIC_API_KEY`) ou Gemini (`GEMINI_API_KEY`, API REST,
  sans dépendance), choisi par `ETICS_LLM_PROVIDER` ; `get_llm_client()` renvoie le bon client.

## Base de données (`sql/schema.sql`)

Tables : `documents`, `clauses`, `categories`, `findings`, `chat_sessions`.
Corrections faites par rapport au schéma de la présentation :
- `chat_sessions.response` est un TEXT (et non un int) ;
- `clauses.page_number` est un INTEGER ;
- ajout de la table `categories` (référencée par `findings.category_id`) ;
- `embedding` est stocké en JSON dans SQLite ; à migrer vers PostgreSQL + pgvector si besoin.

## Commandes

```bash
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # ETICS_LLM_PROVIDER=anthropic|gemini + la clé

python -m etics.cli init-db
python -m etics.cli analyser data/contrats/ --mode mock    # sans API
python -m etics.cli analyser data/contrats/ --mode llm     # avec le LLM
python -m etics.cli rapport
python -m etics.cli chat --document 1
streamlit run app.py                                  # interface web
# Évaluation vs data/annotations.csv (une base par mode, via ETICS_DB_PATH) :
python -m etics.evaluation --db data/etics_mock.db --label mock --db data/etics_llm.db --label llm
pytest -q
```

(Lancer depuis la racine avec `PYTHONPATH=src`, ou après `pip install -e .`.)

## Conventions

- Python 3.10+, code et commentaires en français, noms de variables en anglais ou français cohérents.
- Pas de dépendance lourde sans raison (LangChain est optionnel, pas obligatoire).
- Toute nouvelle règle de toxicité passe par `criteria.py`, jamais en dur dans un prompt.
- Chaque constat doit être **justifié** (champ `explanation`) et **sourcé** (clause + page).
- Ne jamais committer `.env` ni de vrais contrats contenant des données personnelles de clients.
- Ajouter un test dans `tests/` pour chaque nouvelle fonction de parsing ou de validation.

## Pistes de travail (à faire)

- [ ] Ajouter 10+ contrats réels (conditions générales publiques de banques) dans `data/contrats/`
- [ ] Annoter à la main un jeu de vérité terrain (`data/annotations.csv`) et mesurer précision / rappel
- [ ] Comparer mode `mock`, LLM seul et LLM + exemples (few-shot)
- [ ] Embeddings + recherche sémantique (RAG) pour le chatbot
- [x] Interface web (Streamlit) pour charger un contrat et visualiser les clauses toxiques (`app.py`)
- [ ] Gestion des contrats en arabe et en anglais (champ `language`)
