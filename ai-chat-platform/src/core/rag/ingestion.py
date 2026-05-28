from typing import List
from pydantic import BaseModel

class Document(BaseModel):
    id: str
    content: str
    metadata: dict

class IngestionService:
    def __init__(self, storage_backend):
        self.storage_backend = storage_backend

    def ingest_documents(self, documents: List[Document]):
        for document in documents:
            self.storage_backend.save(document)

    def fetch_document(self, document_id: str) -> Document:
        return self.storage_backend.retrieve(document_id)

    def list_documents(self) -> List[Document]:
        return self.storage_backend.list_all()