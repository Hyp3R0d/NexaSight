"""
app/knowledge/schemas.py
========================
Data structures for RAG, Knowledge Retrieval, and Memory.

Defines schemas for chunks, multimodal fragments mapped to knowledge,
citations, and retrieval context.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

class KnowledgeType(str, Enum):
    TEXT = "text"
    IMAGE_DESCRIPTION = "image_description"
    AUDIO_TRANSCRIPT = "audio_transcript"
    VIDEO_SUMMARY = "video_summary"
    DOCUMENT_EXTRACT = "document_extract"

class MemoryScope(str, Enum):
    SESSION = "session"       # Tied to current conversation / graph run
    LONG_TERM = "long_term"   # Persistent across runs
    RETRIEVAL = "retrieval"   # Static / external knowledge base

class KnowledgeSource(BaseModel):
    """Metadata about where a piece of knowledge came from."""
    source_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_uri: str = Field(..., description="URL, file path, or db reference")
    source_type: str = Field(..., description="e.g. pdf, web, user_upload, system_memory")
    version: str = Field(default="1.0")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    author: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class BaseChunk(BaseModel):
    """Base class for retrievable knowledge chunks."""
    chunk_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source: KnowledgeSource
    knowledge_type: KnowledgeType
    content: str = Field(..., description="The textual representation used for embedding/retrieval")
    relevance_score: float = Field(default=0.0, description="Populated during retrieval")
    index: int = Field(default=0, description="Position within the source")

class DocumentChunk(BaseChunk):
    """A standard text document chunk."""
    knowledge_type: KnowledgeType = KnowledgeType.TEXT

class MultimodalChunk(BaseChunk):
    """
    A chunk representing a multimodal artifact.
    The 'content' field holds the textual description/transcript,
    while 'artifact_uri' points to the original media.
    """
    artifact_uri: str = Field(..., description="URI to original image/video/audio")
    bounding_box: Optional[List[float]] = Field(None, description="For images: [x1, y1, x2, y2]")
    timestamp_range: Optional[List[float]] = Field(None, description="For audio/video: [start_sec, end_sec]")

class Citation(BaseModel):
    """A citation mapping a claim in the final output to a source chunk."""
    citation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    claim: str = Field(..., description="The statement being supported")
    chunk_id: str = Field(..., description="ID of the chunk providing evidence")
    source_uri: str = Field(..., description="URI of the original source")
    snippet: str = Field(..., description="Exact snippet or summary from the chunk")

class RetrievalContext(BaseModel):
    """Container passed to the LLM context containing retrieved knowledge."""
    query: str
    chunks: List[BaseChunk] = Field(default_factory=list)
    strategy_used: str = Field(default="vector_search")
    low_confidence_flag: bool = Field(default=False, description="True if best result is below threshold")
    
    def as_prompt_context(self) -> str:
        """Format chunks into a string for LLM injection."""
        if self.low_confidence_flag or not self.chunks:
            return "No highly relevant knowledge found."
        
        ctx_parts = []
        for i, c in enumerate(self.chunks):
            src = c.source.source_uri
            ctx_parts.append(f"[Ref {i+1}] Source: {src}\nContent: {c.content}")
        
        return "\n\n".join(ctx_parts)
