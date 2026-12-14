"""Thin adapters to Azure services. Logic lives in the slices; these only make the calls.
shortcut: no retries or batching yet (fine for a few policy wordings); add them before ingesting at volume."""
from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from openai import AzureOpenAI

from app.core.config import Settings


class Azure:
    def __init__(self, s: Settings):
        self.s = s
        self.search = SearchClient(s.search_endpoint, s.search_index, AzureKeyCredential(s.search_key.get_secret_value()))
        self.indexes = SearchIndexClient(s.search_endpoint, AzureKeyCredential(s.search_key.get_secret_value()))
        self.docintel = DocumentIntelligenceClient(s.docintel_endpoint, AzureKeyCredential(s.docintel_key.get_secret_value()))
        self.openai = AzureOpenAI(azure_endpoint=s.openai_endpoint, api_key=s.openai_key.get_secret_value(),
                                  api_version=s.openai_api_version)

    def pages(self, pdf: bytes) -> list[str]:
        result = self.docintel.begin_analyze_document("prebuilt-layout", body=pdf).result()
        return ["\n".join(line.content for line in (p.lines or [])) for p in result.pages]

    def embed(self, texts: list[str]) -> list[list[float]]:
        r = self.openai.embeddings.create(model=self.s.embed_deployment, input=texts)
        return [d.embedding for d in r.data]

    def chat(self, system: str, user: str) -> str:
        r = self.openai.chat.completions.create(model=self.s.chat_deployment, temperature=0,
                                                messages=[{"role": "system", "content": system},
                                                          {"role": "user", "content": user}])
        return r.choices[0].message.content or ""
