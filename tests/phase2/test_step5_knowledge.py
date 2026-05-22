"""
Tests for Step 5: Knowledge, RAG, and Memory Layer
==================================================
"""
import pytest

from app.knowledge.schemas import (
    DocumentChunk, MultimodalChunk, KnowledgeSource, KnowledgeType,
    Citation, RetrievalContext
)
from app.knowledge.retriever import MockVectorRetriever, RAGPipeline
from app.knowledge.memory import SessionMemory, LongTermMemory

@pytest.fixture
def source():
    return KnowledgeSource(source_uri="http://example.com/doc1", source_type="web")

def test_chunk_construction(source):
    doc_chunk = DocumentChunk(source=source, content="This is text.")
    assert doc_chunk.knowledge_type == KnowledgeType.TEXT
    
    multi_chunk = MultimodalChunk(
        source=source,
        knowledge_type=KnowledgeType.IMAGE_DESCRIPTION,
        content="A red car",
        artifact_uri="http://example.com/img1.jpg",
        bounding_box=[0.1, 0.1, 0.9, 0.9]
    )
    assert multi_chunk.artifact_uri == "http://example.com/img1.jpg"

def test_mock_retriever_pipeline(source):
    retriever = MockVectorRetriever()
    pipeline = RAGPipeline(retriever)
    
    text = "The quick brown fox jumps over the lazy dog"
    pipeline.ingest_text(text, source, chunk_size=4) # Chunks of 4 words
    
    # We should have ceil(9/4) = 3 chunks
    assert len(retriever._store) == 3
    
    ctx = pipeline.retrieve("quick fox", top_k=1, threshold=0.1)
    assert len(ctx.chunks) == 1
    assert "quick brown fox" in ctx.chunks[0].content
    assert not ctx.low_confidence_flag

def test_retriever_low_confidence_and_empty(source):
    retriever = MockVectorRetriever()
    pipeline = RAGPipeline(retriever)
    
    pipeline.ingest_text("Apple banana cherry", source)
    
    # Query completely unrelated
    ctx_empty = pipeline.retrieve("xylophone", threshold=0.8)
    assert len(ctx_empty.chunks) == 0
    assert ctx_empty.low_confidence_flag is True
    
    # Formatting prompt context
    prompt_ctx = ctx_empty.as_prompt_context()
    assert "No highly relevant knowledge found." in prompt_ctx

def test_citation_assembly(source):
    chunk = DocumentChunk(source=source, content="ZTE is a tech company.")
    
    citation = Citation(
        claim="ZTE operates in the technology sector.",
        chunk_id=chunk.chunk_id,
        source_uri=chunk.source.source_uri,
        snippet="ZTE is a tech company"
    )
    
    assert citation.source_uri == "http://example.com/doc1"

def test_memory_layers():
    # Session
    sm = SessionMemory("sess-1")
    sm.set_var("intent", "buy_phone")
    assert sm.get_var("intent") == "buy_phone"
    assert sm.get_var("non_existent") is None
    
    # Long Term
    ltm = LongTermMemory()
    ltm.save_entity("user123", "favorite_color", "blue")
    assert ltm.get_entity("user123", "favorite_color") == "blue"
    assert ltm.get_entity("user456", "favorite_color") is None
