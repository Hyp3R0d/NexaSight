"""
app/knowledge/retriever.py
==========================
RAG Pipeline / Retriever Abstraction.

Implements ingest -> chunk -> index -> retrieve -> rerank pattern.
Includes handling for multimodal chunks (mapping visual/audio summaries to search space).
"""
import logging
from abc import ABC, abstractmethod
from typing import List, Optional

from app.knowledge.schemas import BaseChunk, RetrievalContext, KnowledgeSource, DocumentChunk

logger = logging.getLogger(__name__)

class BaseRetriever(ABC):
    @abstractmethod
    def retrieve(self, query: str, top_k: int = 3, threshold: float = 0.5) -> RetrievalContext:
        """Retrieve relevant chunks for a given query."""
        pass

    @abstractmethod
    def index(self, chunks: List[BaseChunk]) -> None:
        """Add chunks to the index."""
        pass

class MockVectorRetriever(BaseRetriever):
    """
    In-memory mock retriever for testing. 
    Simulates retrieval with simple keyword matching and fake embeddings.
    """
    def __init__(self):
        self._store: List[BaseChunk] = []

    def index(self, chunks: List[BaseChunk]) -> None:
        self._store.extend(chunks)
        logger.info(f"Indexed {len(chunks)} chunks. Total size: {len(self._store)}")

    def retrieve(self, query: str, top_k: int = 3, threshold: float = 0.5) -> RetrievalContext:
        """
        Mock retrieval: if a word in the query is in the chunk content, it scores higher.
        """
        logger.info(f"Retrieving for query: '{query}'")
        
        results = []
        q_words = set(query.lower().split())
        
        for chunk in self._store:
            c_words = set(chunk.content.lower().split())
            overlap = len(q_words.intersection(c_words))
            
            # Fake score logic
            score = min(1.0, overlap * 0.3) 
            # Substring exact match boost
            if query.lower() in chunk.content.lower():
                score += 0.5
                
            score = min(1.0, score)
            
            if score >= threshold:
                chunk_copy = chunk.model_copy()
                chunk_copy.relevance_score = score
                results.append(chunk_copy)
                
        # Sort desc by score
        results.sort(key=lambda x: x.relevance_score, reverse=True)
        top_results = results[:top_k]
        
        low_confidence = False
        if not top_results or top_results[0].relevance_score < threshold:
            low_confidence = True
            logger.warning(f"Low confidence recall for query: '{query}'")
            
        return RetrievalContext(
            query=query,
            chunks=top_results,
            strategy_used="mock_keyword_match",
            low_confidence_flag=low_confidence
        )

class RAGPipeline:
    """
    Orchestrates the unified RAG flow.
    """
    def __init__(self, retriever: BaseRetriever):
        self.retriever = retriever

    def ingest_text(self, text: str, source: KnowledgeSource, chunk_size: int = 500) -> None:
        """Simple text ingester with fixed chunking."""
        words = text.split()
        chunks = []
        for i in range(0, len(words), chunk_size):
            chunk_str = " ".join(words[i:i + chunk_size])
            chunks.append(
                DocumentChunk(
                    source=source,
                    content=chunk_str,
                    index=len(chunks)
                )
            )
        self.retriever.index(chunks)

    def retrieve(self, query: str, top_k: int = 3, threshold: float = 0.5) -> RetrievalContext:
        """Executes retrieval and optional reranking (mocked here)."""
        ctx = self.retriever.retrieve(query, top_k, threshold)
        
        # Mock Rerank Step
        # In a real system, we'd pass ctx.chunks to a CrossEncoder here.
        if ctx.chunks:
            logger.info(f"[Reranker] Processed {len(ctx.chunks)} chunks.")
            
        return ctx
