from core.preprocessing import DEFAULT_CONFIG, preprocess, run_pipeline, \
    tokenize


def test_tokenization_policy():
    assert tokenize("The bank's e-banking, C++ 2026") == \
        ["The", "bank", "e-banking", "C", "2026"]


def test_hyphen_modes_differ():
    text = "e-banking"
    out = {m: preprocess(text, {**DEFAULT_CONFIG, "hyphen": m,
                                "normalization": "none"})
           for m in ("preserve", "split", "normalize")}
    assert out == {"preserve": ["e-banking"], "split": ["banking"],
                   "normalize": ["ebanking"]}


def test_stopwords_and_lowercase():
    tokens = preprocess("The LOANS of the Bank",
                        {**DEFAULT_CONFIG, "normalization": "none"})
    assert tokens == ["loans", "bank"]


def test_query_uses_same_pipeline_as_documents():
    config = dict(DEFAULT_CONFIG, normalization="stem")
    assert preprocess("Lending policies", config) == \
        run_pipeline("Lending policies", config)[-1]["tokens"]
