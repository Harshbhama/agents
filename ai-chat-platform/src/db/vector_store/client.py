from typing import List, Dict, Any
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import FAISS
from langchain.document import Document

class VectorStoreClient:
    def __init__(self, embedding_model: str, vector_store_path: str):
        self.embeddings = OpenAIEmbeddings(model=embedding_model)
        self.vector_store = FAISS.load_local(vector_store_path, self.embeddings)

    def add_documents(self, documents: List[Document]) -> None:
        vectors = self.embeddings.embed_documents([doc.page_content for doc in documents])
        self.vector_store.add_documents(documents, vectors)

    def search(self, query: str, top_k: int = 5) -> List[Document]:
        query_vector = self.embeddings.embed_query(query)
        return self.vector_store.similarity_search(query_vector, k=top_k)

    def delete_document(self, document_id: str) -> None:
        self.vector_store.delete_document(document_id)

    def clear(self) -> None:
        self.vector_store.clear()