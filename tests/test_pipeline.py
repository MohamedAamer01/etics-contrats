import sqlite3
from pathlib import Path

from etics.chunking import chunk_pages
from etics.detector import MockDetector, parse_llm_json, document_risk_score
from etics.pipeline import analyse_folder

EXEMPLE = Path(__file__).resolve().parents[1] / "data" / "contrats" / "exemple_convention_compte.txt"


def test_chunking_par_article():
    chunks = chunk_pages(["Article 1 - Objet\nTexte de l'objet assez long.\n"
                          "Article 2 - Frais\nDes frais sont appliqués au client."])
    assert [c.clause_ref[:9] for c in chunks] == ["Article 1", "Article 2"]


def test_chunking_texte_long_sans_article():
    chunks = chunk_pages(["Phrase numéro un. " * 400], max_chars=1000)
    assert len(chunks) > 1 and all(len(c.text) <= 1000 for c in chunks)


def test_parse_llm_json_valide_et_filtre():
    raw = 'Voici : {"findings": [' \
          '{"category": "equilibre", "excerpt": "x", "explanation": "y", "severity": "high", "score": 1.4},' \
          '{"category": "INCONNU", "severity": "low", "score": 0.2}]}'
    f = parse_llm_json(raw)
    assert len(f) == 1 and f[0].category == "EQUILIBRE" and f[0].score == 1.0


def test_parse_llm_json_invalide():
    assert parse_llm_json("pas de json") == []


def test_mock_clause_saine():
    assert MockDetector().analyse("Art 3", "Un relevé mensuel est adressé gratuitement.") == []


def test_score_document():
    assert document_risk_score([], 10) == 0.0


def test_pipeline_bout_en_bout(tmp_path):
    db = tmp_path / "t.db"
    res = analyse_folder(EXEMPLE, mode="mock", db_path=db)[0]
    assert res["clauses"] == 9  # en-tête + 8 articles and res["is_toxic"]
    con = sqlite3.connect(db)
    codes = {r[0] for r in con.execute(
        "SELECT cat.code FROM findings f JOIN categories cat ON cat.id=f.category_id")}
    assert {"EQUILIBRE", "TRANSPARENCE", "VULNERABLES", "DONNEES", "DISCRIMINATION"} <= codes
