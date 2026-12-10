from core import biword_index, inverted_index, positional_index

DOCS = {"D1": ["repo", "rate", "cut"], "D2": ["rate", "repo", "rate"]}


def test_inverted_index():
    index = inverted_index.build(DOCS)
    assert index["rate"] == {"D1": 1, "D2": 2}


def test_biword_index():
    index = biword_index.build(DOCS)
    assert index[("repo", "rate")] == {"D1", "D2"}
    assert ("rate", "cut") in index


def test_positional_index():
    index = positional_index.build(DOCS)
    assert index["rate"] == {"D1": [1], "D2": [0, 2]}
