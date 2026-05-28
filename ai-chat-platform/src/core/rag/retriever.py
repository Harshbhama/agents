from typing import List, Dict, Any
from src.core.rag.embeddings import generate_embeddings
from src.db.vector_store.client import VectorStoreClient

class DocumentRetriever:
    def __init__(self, vector_store_client: VectorStoreClient):
        self.vector_store_client = vector_store_client

    def retrieve_documents(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Retrieve relevant documents based on the user query."""
        query_embedding = generate_embeddings(query)
        results = self.vector_store_client.query(query_embedding, top_k=top_k)
        return results

def create_retriever() -> DocumentRetriever:
    """Factory function to create a DocumentRetriever instance."""
    vector_store_client = VectorStoreClient()
    return DocumentRetriever(vector_store_client)