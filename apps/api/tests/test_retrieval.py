from claims.slices.retrieval.service import Hit, index_definition, search


class FakeClient:
    def __init__(self, rows):
        self.rows, self.kwargs = rows, None

    def search(self, search_text, **kwargs):
        self.kwargs = dict(kwargs, search_text=search_text)
        return iter(self.rows)


ROW = {"id": "a", "doc_id": "pol1", "page": 4, "content": "Hail is covered.", "@search.score": 0.03}


def test_search_runs_hybrid_query_and_returns_hits():
    client = FakeClient([ROW])
    hits = search("is hail covered", client, embed=lambda t: [0.1, 0.2], top=3, min_score=0.0)
    assert hits == [Hit(id="a", doc_id="pol1", page=4, text="Hail is covered.", score=0.03)]
    vq = client.kwargs["vector_queries"][0]
    assert client.kwargs["search_text"] == "is hail covered" and vq.k_nearest_neighbors == 3
    assert vq.fields == "content_vector" and client.kwargs["top"] == 3


def test_reranker_score_wins_over_hybrid_score_for_the_threshold():
    rows = [dict(ROW, **{"@search.reranker_score": 1.2})]
    assert search("q", FakeClient(rows), embed=lambda t: [0.0], min_score=2.0) == []
    assert search("q", FakeClient(rows), embed=lambda t: [0.0], min_score=1.0)[0].score == 1.2


def test_index_has_page_field_and_vector_field():
    idx = index_definition("policies", dims=1536)
    fields = {f.name: f for f in idx.fields}
    assert fields["id"].key and fields["content_vector"].vector_search_dimensions == 1536
    assert {"doc_id", "page", "content"} <= set(fields)
