"""Hybrid retrieval on Azure AI Search: keyword + vector in one query, fused by the service (RRF)."""
from dataclasses import dataclass
from typing import Callable, Protocol

from azure.search.documents.indexes.models import (HnswAlgorithmConfiguration, SearchableField, SearchField,
                                                   SearchFieldDataType, SearchIndex, SimpleField, VectorSearch,
                                                   VectorSearchProfile)
from azure.search.documents.models import VectorizedQuery

VECTOR_FIELD = "content_vector"


class SearchClientLike(Protocol):
    def search(self, search_text, **kwargs): ...


@dataclass(frozen=True)
class Hit:
    id: str
    doc_id: str
    page: int
    text: str
    score: float


def search(query: str, client: SearchClientLike, embed: Callable[[str], list[float]], top: int = 5,
           min_score: float = 0.0) -> list[Hit]:
    rows = client.search(search_text=query, top=top, select=["id", "doc_id", "page", "content"],
                         vector_queries=[VectorizedQuery(vector=embed(query), k_nearest_neighbors=top,
                                                         fields=VECTOR_FIELD)])
    hits = []
    for r in rows:
        # The semantic reranker score (0 to 4) is a better relevance signal than the RRF score when present.
        score = r.get("@search.reranker_score") or r["@search.score"]
        if score >= min_score:
            hits.append(Hit(r["id"], r["doc_id"], r["page"], r["content"], score))
    return hits


def index_definition(name: str, dims: int) -> SearchIndex:
    return SearchIndex(
        name=name,
        fields=[
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),
            SimpleField(name="doc_id", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="page", type=SearchFieldDataType.Int32, filterable=True),
            SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="en.microsoft"),
            SearchField(name=VECTOR_FIELD, type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                        searchable=True, vector_search_dimensions=dims, vector_search_profile_name="hnsw"),
        ],
        vector_search=VectorSearch(algorithms=[HnswAlgorithmConfiguration(name="hnsw-algo")],
                                   profiles=[VectorSearchProfile(name="hnsw", algorithm_configuration_name="hnsw-algo")]),
    )
