from claims.slices.ask.service import NOT_FOUND, answer
from claims.slices.retrieval.service import Hit

HITS = [Hit(id="a", doc_id="pol1", page=4, text="Hail damage is covered.", score=1.0),
        Hit(id="b", doc_id="pol1", page=9, text="Excess is R2,500.", score=0.9)]


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def __call__(self, system, user):
        self.calls.append((system, user))
        return self.reply


def test_no_hits_means_not_found_without_a_model_call():
    llm = FakeLLM("anything")
    r = answer("is flood covered", retrieve=lambda q: [], llm=llm)
    assert r.text == NOT_FOUND and r.citations == [] and llm.calls == []


def test_answer_keeps_only_cited_sources_with_pages():
    r = answer("hail?", retrieve=lambda q: HITS, llm=FakeLLM("Hail is covered [1]."))
    assert r.text == "Hail is covered [1]." and [(c.n, c.page) for c in r.citations] == [(1, 4)]


def test_numbered_context_reaches_the_model():
    llm = FakeLLM("Yes [2].")
    answer("excess?", retrieve=lambda q: HITS, llm=llm)
    assert "[1] (pol1, page 4) Hail damage is covered." in llm.calls[0][1]
    assert "[2] (pol1, page 9) Excess is R2,500." in llm.calls[0][1]


def test_uncited_answer_is_withheld():
    r = answer("hail?", retrieve=lambda q: HITS, llm=FakeLLM("Probably covered."))
    assert r.text == NOT_FOUND and r.withheld


def test_citation_to_a_missing_source_is_withheld():
    r = answer("hail?", retrieve=lambda q: HITS, llm=FakeLLM("Covered [7]."))
    assert r.withheld
