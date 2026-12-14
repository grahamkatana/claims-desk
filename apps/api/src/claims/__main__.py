"""python -m claims create-index | ingest <file.pdf> [...] | ask "<question>" | serve"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

from claims.azure import Azure
from claims.config import Settings
from claims.slices.ask.service import answer
from claims.slices.ingestion.chunker import chunk_pages
from claims.slices.retrieval.service import VECTOR_FIELD, index_definition, search


def main(argv: list[str]) -> None:
    s = Settings()
    az = Azure(s)
    retrieve = lambda q: search(q, az.search, embed=lambda t: az.embed([t])[0], min_score=s.min_score)  # noqa: E731
    cmd, args = (argv or ["serve"])[0], argv[1:]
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
        print(json.dumps(asdict(answer(" ".join(args), retrieve, az.chat)), indent=2))
    elif cmd == "serve":
        import uvicorn

        from claims.main import create_app
        app = create_app(s.api_token.get_secret_value(), ask=lambda q: answer(q, retrieve, az.chat))
        uvicorn.run(app, host="0.0.0.0", port=8000)  # nosec B104: runs in a container behind Coolify's proxy
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
