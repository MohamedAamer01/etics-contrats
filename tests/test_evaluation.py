from pathlib import Path

import pytest

from etics.evaluation import (evaluate, load_annotations, load_predictions, normalize_ref,
                              ref_matches, run)
from etics.pipeline import analyse_folder

EXEMPLE = Path(__file__).resolve().parents[1] / "data" / "contrats" / "exemple_convention_compte.txt"


def test_normalize_ref():
    assert normalize_ref("  Art.  4   Données (suite 2)") == "article 4 données"


@pytest.mark.parametrize("annote, stocke, attendu", [
    ("article 20", "article 20 - modification de la convention", True),
    ("article 20", "article 20", True),
    ("article 2", "article 20 - frais", False),
    ("article 2", "article 2.1 frais", False),
    ("3.", "3. chèques sans provision", True),
    ("page 3", "page 3", True),
    ("page 3", "page 31", False),
])
def test_ref_matches(annote, stocke, attendu):
    assert ref_matches(annote, stocke) is attendu


def test_load_annotations(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("filename,clause_ref,category\n"
                 "c.txt,Article 2,vulnerables\nc.txt,Article 2,TRANSPARENCE\n"
                 "c.txt,Article 3,AUCUNE\n", encoding="utf-8")
    assert load_annotations(f) == {("c.txt", "article 2"): {"VULNERABLES", "TRANSPARENCE"},
                                   ("c.txt", "article 3"): set()}


def test_load_annotations_ne_garde_que_valide_oui(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("filename,clause_ref,category,proposition_claude,valide,commentaire\n"
                 "c.txt,Article 2,VULNERABLES,VULNERABLES,Oui,\n"
                 "c.txt,Article 3,EQUILIBRE,EQUILIBRE,non,faux positif\n"
                 "c.txt,Article 4,AUCUNE,AUCUNE,,\n"
                 "c.txt,Article 5,INCONNUE,AUCUNE,,\n", encoding="utf-8")   # non validée : ignorée
    assert load_annotations(f) == {("c.txt", "article 2"): {"VULNERABLES"}}


def test_load_annotations_categorie_inconnue(tmp_path):
    f = tmp_path / "a.csv"
    f.write_text("filename,clause_ref,category\nc.txt,Article 2,TOXIQUE\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_annotations(f)


def test_evaluate_compte_vp_fp_fn_et_ignore_non_annote():
    gold = {("c", "article 1"): {"EQUILIBRE"}, ("c", "article 2"): set(),
            ("c", "article 5"): {"VULNERABLES"}, ("absent", "article 1"): {"DONNEES"}}
    pred = {("c", "article 1 - objet"): {"EQUILIBRE", "DONNEES"},
            ("c", "article 2 - frais"): {"TRANSPARENCE"},
            ("c", "article 20 - modification"): {"EQUILIBRE"},   # non annotée : ignorée
            ("c", "article 9"): {"DISCRIMINATION"}}              # non annotée : ignorée
    r = evaluate(gold, pred, {"c"})
    assert (r.micro.tp, r.micro.fp, r.micro.fn) == (1, 2, 1)
    assert r.per_criterion["EQUILIBRE"].f1 == 1.0
    assert r.per_criterion["DISCRIMINATION"].precision is None
    assert r.missing_documents == ["absent"] and r.clauses_evaluated == 3
    assert r.unmatched_clauses == [("c", "article 5")] and not r.ambiguous_clauses


def test_evaluate_reference_ambigue():
    pred = {("c", "3. chèques"): {"VULNERABLES"}, ("c", "3. surveillance"): {"DONNEES"}}
    r = evaluate({("c", "3."): {"VULNERABLES"}}, pred, {"c"})
    assert r.ambiguous_clauses == [("c", "3.")] and r.micro.fp == 1


def test_evaluate_entete_exact_prioritaire():
    pred = {("c", "3.1 choix"): {"DONNEES"}, ("c", "3.1 choix........ 9"): set()}
    r = evaluate({("c", "3.1 choix"): {"DONNEES"}}, pred, {"c"})
    assert not r.ambiguous_clauses and r.micro.tp == 1


def test_bout_en_bout_mock(tmp_path):
    db = tmp_path / "t.db"
    analyse_folder(EXEMPLE, mode="mock", db_path=db)
    pred, files, model = load_predictions(db)
    assert files == {EXEMPLE.name} and model == "mock-keywords"
    ann = tmp_path / "a.csv"
    ann.write_text(f"filename,clause_ref,category\n{EXEMPLE.name},Article 20,EQUILIBRE\n",
                   encoding="utf-8")
    [r] = run(ann, [db])
    assert r.per_criterion["EQUILIBRE"].tp == 1 and not r.unmatched_clauses
