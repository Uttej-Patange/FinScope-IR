from core import tolerant_retrieval as tr

VOCAB = {"interest": 50, "deposit": 40, "fraud": 30, "regulation": 20,
         "registration": 5, "payment": 45}


def test_edit_distance():
    assert tr.edit_distance("intrest", "interest") == 1
    assert tr.edit_distance("kitten", "sitting") == 3


def test_suggestions_come_from_vocabulary():
    tol = tr.build(VOCAB, 3)
    rows, _ = tr.suggest("intrest", tol, "edit")
    assert rows[0]["Term"] == "interest"
    assert all(r["Term"] in VOCAB for r in rows)


def test_wildcard_and_soundex():
    tol = tr.build(VOCAB, 3)
    assert tr.wildcard("reg*tion", tol)[2] == ["registration", "regulation"]
    assert tr.soundex("frawd") == tr.soundex("fraud") == "F630"
