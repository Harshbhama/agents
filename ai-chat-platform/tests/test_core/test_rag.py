import pytest
from src.core.rag.embeddings import Embeddings
from src.core.rag.ingestion import Ingestion
from src.core.rag.retriever import Retriever
from src.core.rag.chunking import Chunking

@pytest.fixture
def setup_rag_components():
    embeddings = Embeddings()
    ingestion = Ingestion()
    retriever = Retriever(embeddings)
    chunking = Chunking()
    return embeddings, ingestion, retriever, chunking

def test_embeddings_generation(setup_rag_components):
    embeddings, _, _, _ = setup_rag_components
    sample_text = "This is a test document."
    result = embeddings.generate(sample_text)
    assert result is not None
    assert isinstance(result, list)

def test_document_ingestion(setup_rag_components):
    _, ingestion, _, _ = setup_rag_components
    sample_document = "This is a test document."
    result = ingestion.ingest(sample_document)
    assert result is True

def test_retriever_functionality(setup_rag_components):
    _, _, retriever, _ = setup_rag_components
    sample_query = "What is a test document?"
    results = retriever.retrieve(sample_query)
    assert len(results) > 0

def test_chunking_functionality(setup_rag_components):
    _, _, _, chunking = setup_rag_components
    sample_document = "This is a test document that needs to be chunked."
    chunks = chunking.chunk(sample_document)
    assert len(chunks) > 0
    assert all(isinstance(chunk, str) for chunk in chunks)