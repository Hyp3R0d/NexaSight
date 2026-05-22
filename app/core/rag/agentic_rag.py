"""Agentic RAG: Hybrid Search + ReRanker + Self-RAG + CRAG.

Provides a complete RAG pipeline with:
1. Hybrid search (BM25 + dense embedding)
2. ReRanking for precision
3. Self-RAG (model self-evaluates retrieval quality)
4. CRAG (Corrective RAG - falls back to web search on retrieval failure)
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Document Store (simple file-based)
# ---------------------------------------------------------------------------

class DocumentStore:
    """Simple file-based document store for RAG.

    Supports adding text documents, chunking, and retrieval.
    """

    def __init__(self, storage_path: Optional[str] = None):
        self._documents: list[dict[str, Any]] = []
        self._chunks: list[dict[str, Any]] = []
        self._bm25_index: dict[str, list[int]] = {}  # term -> [chunk_indices]
        self.storage_path = Path(storage_path) if storage_path else None

        if self.storage_path and self.storage_path.exists():
            self._load()

    def add_document(self, text: str, metadata: Optional[dict] = None,
                     chunk_size: int = 500, overlap: int = 50) -> str:
        """Add a document and chunk it."""
        doc_id = hashlib.md5(text[:200].encode()).hexdigest()[:12]
        doc = {
            "id": doc_id,
            "text": text,
            "metadata": metadata or {},
            "chunk_count": 0,
        }
        self._documents.append(doc)

        # Chunk
        chunks = self._chunk_text(text, chunk_size, overlap)
        for i, chunk in enumerate(chunks):
            chunk_id = f"{doc_id}_{i}"
            chunk_doc = {
                "id": chunk_id,
                "doc_id": doc_id,
                "text": chunk,
                "metadata": {**(metadata or {}), "chunk_index": i, "total_chunks": len(chunks)},
            }
            self._chunks.append(chunk_doc)
            doc["chunk_count"] += 1

            # Update BM25 index
            for term in self._tokenize(chunk):
                if term not in self._bm25_index:
                    self._bm25_index[term] = []
                self._bm25_index[term].append(len(self._chunks) - 1)

        self._save_if_needed()
        return doc_id

    def search(self, query: str, top_k: int = 5, use_reranker: bool = True) -> list[dict]:
        """Hybrid search: BM25 + optional reranking."""
        # BM25 scoring
        scores = self._bm25_score(query)

        # Get top candidates
        candidates = sorted(scores.items(), key=lambda x: -x[1])[:top_k * 3]

        # Rerank if enabled
        if use_reranker and candidates:
            candidates = self._rerank(query, candidates)

        # Return top_k
        results = []
        for chunk_idx, score in candidates[:top_k]:
            if 0 <= chunk_idx < len(self._chunks):
                chunk = self._chunks[chunk_idx]
                results.append({
                    "id": chunk["id"],
                    "text": chunk["text"],
                    "metadata": chunk["metadata"],
                    "score": score,
                })

        return results

    def search_hybrid(self, query: str, top_k: int = 5,
                      bm25_weight: float = 0.6, dense_weight: float = 0.4) -> list[dict]:
        """Hybrid search combining BM25 and dense retrieval (RRF)."""
        bm25_scores = self._bm25_score(query)

        # Simulate dense scores (would use actual embeddings in production)
        dense_scores = self._dense_score_simulated(query)

        # Combine with RRF
        all_indices = set(bm25_scores.keys()) | set(dense_scores.keys())
        combined = {}
        for idx in all_indices:
            bm25_rank = sorted(bm25_scores, key=bm25_scores.get, reverse=True).index(idx) + 1 if idx in bm25_scores else 999
            dense_rank = sorted(dense_scores, key=dense_scores.get, reverse=True).index(idx) + 1 if idx in dense_scores else 999
            rrf_score = bm25_weight / (60 + bm25_rank) + dense_weight / (60 + dense_rank)
            combined[idx] = rrf_score

        candidates = sorted(combined.items(), key=lambda x: -x[1])[:top_k]

        results = []
        for chunk_idx, score in candidates:
            if 0 <= chunk_idx < len(self._chunks):
                chunk = self._chunks[chunk_idx]
                results.append({
                    "id": chunk["id"],
                    "text": chunk["text"],
                    "metadata": chunk["metadata"],
                    "score": score,
                })

        return results

    def count(self) -> int:
        return len(self._documents)

    def chunk_count(self) -> int:
        return len(self._chunks)

    def _chunk_text(self, text: str, chunk_size: int, overlap: int) -> list[str]:
        """Split text into overlapping chunks."""
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            # Try to break at sentence boundary
            if end < len(text):
                for sep in [". ", "\n", "; ", ", "]:
                    last_sep = text.rfind(sep, start, end)
                    if last_sep > start + chunk_size // 2:
                        end = last_sep + len(sep)
                        break
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            start = end - overlap
        return chunks

    def _tokenize(self, text: str) -> list[str]:
        """Simple tokenizer."""
        text = text.lower()
        tokens = re.findall(r"\b\w{2,}\b", text)
        # Remove stopwords
        stopwords = {"the", "a", "an", "is", "are", "was", "were", "be", "been",
                     "being", "have", "has", "had", "do", "does", "did", "will",
                     "would", "could", "should", "may", "might", "must", "shall",
                     "can", "need", "dare", "ought", "used", "to", "of", "in",
                     "for", "on", "with", "at", "by", "from", "as", "into",
                     "through", "during", "before", "after", "above", "below",
                     "between", "under", "again", "further", "then", "once",
                     "and", "but", "or", "nor", "not", "so", "yet", "both",
                     "either", "neither", "each", "every", "all", "any", "few",
                     "more", "most", "other", "some", "such", "no", "only",
                     "own", "same", "than", "too", "very", "just", "that",
                     "this", "these", "those", "i", "me", "my", "myself",
                     "we", "our", "ours", "ourselves", "you", "your", "he",
                     "him", "his", "she", "her", "it", "its", "they", "them",
                     "their", "what", "which", "who", "whom", "when", "where",
                     "why", "how", "if", "because", "until", "while"}
        return [t for t in tokens if t not in stopwords]

    def _bm25_score(self, query: str, k1: float = 1.5, b: float = 0.75) -> dict[int, float]:
        """BM25 scoring."""
        tokens = self._tokenize(query)
        if not tokens:
            return {}

        n_docs = len(self._chunks)
        avg_dl = sum(len(c["text"].split()) for c in self._chunks) / max(n_docs, 1)

        scores: dict[int, float] = {}
        for token in tokens:
            if token not in self._bm25_index:
                continue
            df = len(self._bm25_index[token])  # number of docs containing term
            idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)

            for chunk_idx in self._bm25_index[token]:
                chunk = self._chunks[chunk_idx]
                tf = chunk["text"].lower().count(token)
                dl = len(chunk["text"].split())
                numerator = tf * (k1 + 1)
                denominator = tf + k1 * (1 - b + b * dl / avg_dl)
                scores[chunk_idx] = scores.get(chunk_idx, 0) + idf * numerator / denominator

        return scores

    def _dense_score_simulated(self, query: str) -> dict[int, float]:
        """Simulated dense retrieval (keyword overlap as proxy)."""
        query_tokens = set(self._tokenize(query))
        if not query_tokens:
            return {}

        scores = {}
        for i, chunk in enumerate(self._chunks):
            chunk_tokens = set(self._tokenize(chunk["text"]))
            overlap = len(query_tokens & chunk_tokens)
            scores[i] = overlap / max(len(query_tokens), 1)

        return scores

    def _rerank(self, query: str, candidates: list[tuple[int, float]],
                top_k: Optional[int] = None) -> list[tuple[int, float]]:
        """Simple reranker based on query-chunk relevance."""
        query_tokens = set(self._tokenize(query))

        reranked = []
        for chunk_idx, original_score in candidates:
            chunk = self._chunks[chunk_idx]
            chunk_tokens = set(self._tokenize(chunk["text"]))

            # Relevance score: token overlap + position bonus
            overlap = len(query_tokens & chunk_tokens)
            relevance = overlap / max(len(query_tokens), 1)

            # Position bonus: earlier chunks tend to be more important
            position_bonus = 1.0 / (1 + chunk.get("metadata", {}).get("chunk_index", 0) * 0.1)

            combined = 0.7 * original_score + 0.3 * relevance * position_bonus
            reranked.append((chunk_idx, combined))

        reranked.sort(key=lambda x: -x[1])
        return reranked[:top_k or len(reranked)]

    def _save_if_needed(self):
        if self.storage_path:
            self._save()

    def _save(self):
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "documents": self._documents,
            "chunks": self._chunks,
            "bm25_index": self._bm25_index,
        }
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False))

    def _load(self):
        try:
            data = json.loads(self.storage_path.read_text())
            self._documents = data.get("documents", [])
            self._chunks = data.get("chunks", [])
            self._bm25_index = data.get("bm25_index", {})
        except (json.JSONDecodeError, KeyError):
            pass


# ---------------------------------------------------------------------------
# Self-RAG: model evaluates its own retrieval quality
# ---------------------------------------------------------------------------

class SelfRAG:
    """Self-RAG: the model evaluates retrieval quality and triggers re-retrieval."""

    def __init__(self, document_store: DocumentStore, model_provider,
                 max_retrievals: int = 3, top_k: int = 5):
        self.store = document_store
        self.model_provider = model_provider
        self.max_retrievals = max_retrievals
        self.top_k = top_k

    def answer(self, query: str) -> dict[str, Any]:
        """Answer with Self-RAG loop."""
        from app.core.models.schemas import ModelRequest

        for attempt in range(self.max_retrievals):
            # Step 1: Retrieve
            results = self.store.search_hybrid(query, top_k=self.top_k)
            context = "\n\n".join(f"[Doc {i+1}]\n{r['text']}" for i, r in enumerate(results))

            # Step 2: Generate
            prompt = f"""Based on the following context, answer the question.

Context:
{context or "(no relevant documents found)"}

Question: {query}

If the context doesn't contain enough information, say so clearly."""

            req = ModelRequest(
                system_prompt="You are a knowledgeable assistant. Answer based on the provided context.",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=1000,
            )
            resp = self.model_provider.generate_text(req)
            answer = resp.content

            # Step 3: Self-evaluate
            if attempt < self.max_retrievals - 1:
                evaluation = self._evaluate_retrieval(query, answer, context)
                if evaluation.get("sufficient"):
                    return {"answer": answer, "retrievals": attempt + 1, "documents": results, "self_eval": evaluation}

        return {"answer": answer, "retrievals": self.max_retrievals, "documents": results}

    def _evaluate_retrieval(self, query: str, answer: str, context: str) -> dict:
        """Ask the model to evaluate if the retrieved context is sufficient."""
        from app.core.models.schemas import ModelRequest

        prompt = f"""Evaluate whether the following context provides sufficient information to answer the question.

Question: {query}
Context: {context[:1000]}
Answer generated: {answer[:500]}

Respond with ONLY JSON:
{"is_sufficient": true/false, "reason": "brief reason"}"""

        req = ModelRequest(
            system_prompt="Evaluate retrieval quality. Respond with ONLY valid JSON.",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=100,
        )
        resp = self.model_provider.generate_text(req)

        try:
            # Extract JSON
            match = re.search(r"\{.*\}", resp.content, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except (json.JSONDecodeError, AttributeError):
            pass

        return {"is_sufficient": True, "reason": "Evaluation failed, assuming sufficient"}


# ---------------------------------------------------------------------------
# CRAG: Corrective RAG - web search fallback
# ---------------------------------------------------------------------------

class CRAG:
    """Corrective RAG: falls back to web search when local retrieval fails."""

    def __init__(self, document_store: DocumentStore, model_provider,
                 web_search_fn: Optional[Any] = None):
        self.store = document_store
        self.model_provider = model_provider
        self.web_search_fn = web_search_fn

    def answer(self, query: str) -> dict[str, Any]:
        """Answer with CRAG: local RAG first, web search fallback."""
        from app.core.models.schemas import ModelRequest

        # Step 1: Try local retrieval
        results = self.store.search_hybrid(query, top_k=5)
        context = "\n\n".join(f"[Doc {i+1}]\n{r['text']}" for i, r in enumerate(results))

        if results:
            # Evaluate relevance
            evaluation = self._evaluate_relevance(query, context)
            if evaluation.get("relevant"):
                # Good local results, answer directly
                prompt = f"Based on this context, answer: {query}\n\nContext:\n{context}"
                req = ModelRequest(
                    system_prompt="Answer based on the provided context.",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=1000,
                )
                resp = self.model_provider.generate_text(req)
                return {
                    "answer": resp.content,
                    "source": "local_rag",
                    "documents": results,
                }

        # Step 2: Web search fallback
        if self.web_search_fn:
            web_results = self.web_search_fn(query)
            prompt = f"Based on these search results, answer: {query}\n\nResults:\n{web_results}"
            req = ModelRequest(
                system_prompt="Answer based on the search results.",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=1000,
            )
            resp = self.model_provider.generate_text(req)
            return {
                "answer": resp.content,
                "source": "web_search",
            }

        # No fallback available
        return {
            "answer": "Insufficient information available.",
            "source": "none",
        }

    def _evaluate_relevance(self, query: str, context: str) -> dict:
        """Evaluate if retrieved context is relevant to the query."""
        from app.core.models.schemas import ModelRequest

        prompt = f"""Is the following context relevant to answering the question?

Question: {query}
Context: {context[:1000]}

Respond with ONLY JSON: {"relevant": true/false, "reason": "brief reason"}"""

        req = ModelRequest(
            system_prompt="Evaluate relevance. Respond with ONLY valid JSON.",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=100,
        )
        resp = self.model_provider.generate_text(req)

        try:
            match = re.search(r"\{.*\}", resp.content, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except (json.JSONDecodeError, AttributeError):
            pass

        return {"relevant": True, "reason": "Evaluation failed, assuming relevant"}
