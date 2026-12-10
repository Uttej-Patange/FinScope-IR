from core import biword_index, positional_index
from core.search_engine import toy_demo


def test_toy_false_positive_is_rejected():
    demo = toy_demo()
    assert demo["candidates"] == ["T1", "T2"]
    assert demo["verified"] == ["T2"]


def test_two_term_phrase_is_exact_for_both():
    docs = {"D1": ["repo", "rate"], "D2": ["rate", "repo"]}
    bi = biword_index.search(biword_index.build(docs), ["repo", "rate"])[0]
    pos = positional_index.phrase_match(positional_index.build(docs),
                                        ["repo", "rate"])
    assert bi == set(pos) == {"D1"}
