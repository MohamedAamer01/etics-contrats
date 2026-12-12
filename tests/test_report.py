import csv
import io
import sqlite3
from pathlib import Path

import pytest

from etics import report
from etics.pipeline import analyse_folder

EXEMPLE = Path(__file__).resolve().parents[1] / "data" / "contrats" / "exemple_convention_compte.txt"


@pytest.fixture
def analyse(tmp_path):
    db = tmp_path / "t.db"
    doc_id = analyse_folder(EXEMPLE, mode="mock", db_path=db)[0]["document_id"]
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    yield report.fetch_document(con, doc_id), report.fetch_clauses(con, doc_id)
    con.close()


def test_fetch_clauses_gravite_et_ordre(analyse):
    doc, clauses = analyse
    assert doc["filename"] == EXEMPLE.name and len(clauses) == 9
    assert clauses[1]["clause_ref"].startswith("Article 1")
    assert clauses[1]["severity"] is None and clauses[1]["findings"] == []
    art2 = next(c for c in clauses if c["clause_ref"].startswith("Article 2"))
    assert art2["severity"] in {"low", "med", "high"} and art2["findings"][0]["code"] == "VULNERABLES"


def test_category_counts_inclut_les_5_criteres(analyse):
    counts = report.category_counts(analyse[1])
    assert list(counts) == ["EQUILIBRE", "TRANSPARENCE", "VULNERABLES", "DONNEES", "DISCRIMINATION"]
    assert sum(counts.values()) == sum(len(c["findings"]) for c in analyse[1])


def test_to_csv_un_constat_par_ligne(analyse):
    doc, clauses = analyse
    rows = list(csv.reader(io.StringIO(report.to_csv(doc, clauses).decode("utf-8-sig"))))
    assert rows[0] == report.CSV_COLUMNS
    assert len(rows) - 1 == sum(len(c["findings"]) for c in clauses)


def test_to_pdf_valide(analyse):
    assert report.to_pdf(*analyse).startswith(b"%PDF")


def test_to_pdf_sans_police_unicode(analyse, monkeypatch):
    monkeypatch.setattr(report, "_FONT_CANDIDATES", [])
    doc, clauses = analyse
    doc = {**doc, "filename": "contrat — œuvre ’test’ €.txt"}   # caractères hors latin-1
    assert report.to_pdf(doc, clauses).startswith(b"%PDF")
