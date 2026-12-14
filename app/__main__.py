"""uv run python -m app create-index | ingest <file.pdf> [...] | ask "<question>"   (serve: uvicorn app.main:build --factory)"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

from app.core.azure import Azure
from app.core.config import Settings
from app.features.ask.service import answer
from app.features.ingestion.chunker import chunk_pages
from app.features.retrieval.service import VECTOR_FIELD, index_definition, search


def main(argv: list[str]) -> None:
    s = Settings()
    az = Azure(s)
    cmd, args = (argv or [""])[0], argv[1:]
    if cmd == "create-index":
        az.indexes.create_or_update_index(index_definition(s.search_index, s.embed_dims))
    elif cmd == "ingest":
        for f in map(Path, args):
            chunks = chunk_pages(f.name, az.pages(f.read_bytes()))
            vectors = az.embed([c.text for c in chunks])
            docs = [dict(id=c.id, doc_id=c.doc_id, page=c.page, content=c.text, **{VECTOR_FIELD: v})
                    for c, v in zip(chunks, vectors)]
            az.search.upload_documents(docs)
            print(f"{f.name}: {len(docs)} chunks")
    elif cmd == "ask":
        retrieve = lambda q: search(q, az.search, embed=lambda t: az.embed([t])[0], min_score=s.min_score)  # noqa: E731
        print(json.dumps(asdict(answer(" ".join(args), retrieve, az.chat)), indent=2))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
