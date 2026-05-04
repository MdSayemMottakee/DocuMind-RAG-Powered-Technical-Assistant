"""
DocuMind RAG Engine
Core document processing, embedding, and retrieval logic.
"""

import os
import re
import hashlib
import logging
from typing import Optional
from dataclasses import dataclass, field

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class DocumentChunk:
    """Represents a chunk of text from a document."""
    chunk_id: str
    doc_name: str
    text: str
    page_num: int
    chunk_index: int
    char_start: int
    char_end: int
    embedding: Optional[list] = None
    metadata: dict = field(default_factory=dict)


@dataclass
class RetrievedContext:
    """Holds a retrieved chunk with its similarity score."""
    chunk: DocumentChunk
    score: float


class DocumentProcessor:
    """Splits documents into overlapping chunks."""

    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 150):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self, text: str, doc_name: str, page_num: int = 0) -> list[DocumentChunk]:
        """Split text into overlapping chunks, preferring sentence/paragraph boundaries."""
        text = self._clean_text(text)
        if not text.strip():
            return []

        chunks = []
        sentences = self._split_sentences(text)
        current_chunk = []
        current_len = 0
        char_pos = 0
        chunk_index = 0

        for sentence in sentences:
            sentence_len = len(sentence)

            if current_len + sentence_len > self.chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk).strip()
                if chunk_text:
                    chunk_id = self._make_id(doc_name, page_num, chunk_index)
                    chunks.append(DocumentChunk(
                        chunk_id=chunk_id,
                        doc_name=doc_name,
                        text=chunk_text,
                        page_num=page_num,
                        chunk_index=chunk_index,
                        char_start=char_pos - current_len,
                        char_end=char_pos,
                        metadata={"source": doc_name, "page": page_num}
                    ))
                    chunk_index += 1

                # Overlap: keep last N characters worth of sentences
                overlap_text = []
                overlap_len = 0
                for s in reversed(current_chunk):
                    if overlap_len + len(s) <= self.chunk_overlap:
                        overlap_text.insert(0, s)
                        overlap_len += len(s)
                    else:
                        break
                current_chunk = overlap_text
                current_len = overlap_len

            current_chunk.append(sentence)
            current_len += sentence_len
            char_pos += sentence_len + 1  # +1 for space

        # Final chunk
        if current_chunk:
            chunk_text = " ".join(current_chunk).strip()
            if chunk_text:
                chunk_id = self._make_id(doc_name, page_num, chunk_index)
                chunks.append(DocumentChunk(
                    chunk_id=chunk_id,
                    doc_name=doc_name,
                    text=chunk_text,
                    page_num=page_num,
                    chunk_index=chunk_index,
                    char_start=char_pos - current_len,
                    char_end=char_pos,
                    metadata={"source": doc_name, "page": page_num}
                ))

        return chunks

    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences."""
        pattern = r'(?<=[.!?])\s+(?=[A-Z])|(?<=\n)\s*(?=\n)'
        parts = re.split(pattern, text)
        return [p.strip() for p in parts if p.strip()]

    def _clean_text(self, text: str) -> str:
        """Remove noise from text."""
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'[^\x00-\x7F]+', ' ', text)
        return text.strip()

    def _make_id(self, doc_name: str, page_num: int, chunk_index: int) -> str:
        raw = f"{doc_name}:{page_num}:{chunk_index}"
        return hashlib.md5(raw.encode()).hexdigest()[:16]


class EmbeddingEngine:
    """Generates embeddings using sentence-transformers."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None

    def _load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)

    def embed(self, texts: list[str]) -> np.ndarray:
        self._load()
        return self._model.encode(texts, show_progress_bar=False, normalize_embeddings=True)

    def embed_one(self, text: str) -> np.ndarray:
        return self.embed([text])[0]


class VectorStore:
    """In-memory vector store with cosine similarity search."""

    def __init__(self):
        self.chunks: list[DocumentChunk] = []
        self.embeddings: Optional[np.ndarray] = None
        self._doc_index: dict[str, list[int]] = {}  # doc_name -> chunk indices

    def add_chunks(self, chunks: list[DocumentChunk], embeddings: np.ndarray):
        """Add chunks with their embeddings."""
        start_idx = len(self.chunks)
        for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
            chunk.embedding = emb.tolist()
            self.chunks.append(chunk)
            if chunk.doc_name not in self._doc_index:
                self._doc_index[chunk.doc_name] = []
            self._doc_index[chunk.doc_name].append(start_idx + i)

        all_embs = [np.array(c.embedding) for c in self.chunks]
        self.embeddings = np.stack(all_embs)

    def search(self, query_embedding: np.ndarray, top_k: int = 5, doc_filter: Optional[list[str]] = None) -> list[RetrievedContext]:
        """Cosine similarity search."""
        if self.embeddings is None or len(self.chunks) == 0:
            return []

        # Filter by documents if requested
        if doc_filter:
            allowed_indices = []
            for doc in doc_filter:
                allowed_indices.extend(self._doc_index.get(doc, []))
            if not allowed_indices:
                return []
            candidate_embs = self.embeddings[allowed_indices]
            candidate_chunks = [self.chunks[i] for i in allowed_indices]
        else:
            candidate_embs = self.embeddings
            candidate_chunks = self.chunks

        scores = candidate_embs @ query_embedding  # cosine sim (normalized)
        top_indices = np.argsort(scores)[::-1][:top_k]

        results = []
        for idx in top_indices:
            results.append(RetrievedContext(
                chunk=candidate_chunks[idx],
                score=float(scores[idx])
            ))
        return results

    def remove_document(self, doc_name: str):
        """Remove all chunks from a document."""
        if doc_name not in self._doc_index:
            return
        remove_set = set(self._doc_index.pop(doc_name))
        self.chunks = [c for i, c in enumerate(self.chunks) if i not in remove_set]
        # Rebuild index
        self._doc_index = {}
        for i, chunk in enumerate(self.chunks):
            if chunk.doc_name not in self._doc_index:
                self._doc_index[chunk.doc_name] = []
            self._doc_index[chunk.doc_name].append(i)
        if self.chunks:
            self.embeddings = np.stack([np.array(c.embedding) for c in self.chunks])
        else:
            self.embeddings = None

    @property
    def document_names(self) -> list[str]:
        return list(self._doc_index.keys())

    @property
    def total_chunks(self) -> int:
        return len(self.chunks)

    def stats(self) -> dict:
        return {
            doc: len(indices)
            for doc, indices in self._doc_index.items()
        }


class RAGPipeline:
    """End-to-end RAG: ingest → retrieve → generate."""

    def __init__(self, api_key: str):
        self.processor = DocumentProcessor()
        self.embedder = EmbeddingEngine()
        self.store = VectorStore()
        self.api_key = api_key
        self._client = None

    def _get_client(self):
        # Using requests directly for Gemini
        pass

    def ingest_text(self, text: str, doc_name: str, page_num: int = 0) -> int:
        """Process raw text and add to vector store. Returns chunk count."""
        chunks = self.processor.chunk_text(text, doc_name, page_num)
        if not chunks:
            return 0
        texts = [c.text for c in chunks]
        embeddings = self.embedder.embed(texts)
        self.store.add_chunks(chunks, embeddings)
        return len(chunks)

    def ingest_pdf(self, pdf_bytes: bytes, doc_name: str) -> int:
        """Extract text from PDF and ingest all pages."""
        import PyPDF2
        import io
        reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
        total = 0
        for page_num, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if text.strip():
                total += self.ingest_text(text, doc_name, page_num + 1)
        return total

    def ingest_file(self, file_bytes: bytes, file_name: str) -> int:
        """Auto-detect format and ingest."""
        ext = file_name.lower().rsplit(".", 1)[-1]
        if ext == "pdf":
            return self.ingest_pdf(file_bytes, file_name)
        else:
            text = file_bytes.decode("utf-8", errors="replace")
            return self.ingest_text(text, file_name)

    def retrieve(self, query: str, top_k: int = 5, doc_filter: Optional[list[str]] = None) -> list[RetrievedContext]:
        """Retrieve relevant chunks for a query."""
        qemb = self.embedder.embed_one(query)
        return self.store.search(qemb, top_k=top_k, doc_filter=doc_filter)

    def generate(self, query: str, contexts: list[RetrievedContext], chat_history: list[dict] = None) -> str:
        """Generate an answer given retrieved contexts."""
        if not contexts:
            return "I couldn't find relevant information in the uploaded documents to answer your question."

        context_blocks = []
        for i, ctx in enumerate(contexts, 1):
            context_blocks.append(
                f"[Source {i}: {ctx.chunk.doc_name}, Page {ctx.chunk.page_num}]\n{ctx.chunk.text}"
            )
        context_text = "\n\n---\n\n".join(context_blocks)

        system_prompt = """You are DocuMind, a precise technical assistant that answers questions exclusively from provided document context.

Rules:
- Answer ONLY from the provided context. Do not use prior knowledge.
- Always cite your sources using [Source N] notation.
- If the context doesn't contain enough information, say so clearly.
- Be concise but thorough. Use markdown formatting for clarity.
- If multiple sources support a point, cite all of them.
- Never fabricate information."""

        user_message = f"""Context from documents:

{context_text}

---

Question: {query}

Answer based strictly on the above context:"""

        import requests

        contents = []
        full_prompt = f"{system_prompt}\n\n{user_message}"

        if chat_history:
            for msg in chat_history[-6:]:
                role = "user" if msg["role"] == "user" else "model"
                contents.append({
                    "role": role,
                    "parts": [{"text": msg["content"]}]
                })
        contents.append({
            "role": "user",
            "parts": [{"text": full_prompt}]
        })

        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
        headers = {
            "Content-Type": "application/json",
            "X-goog-api-key": self.api_key
        }
        data = {
            "contents": contents
        }

        response = requests.post(url, headers=headers, json=data)
        if response.status_code != 200:
            raise Exception(f"Gemini API Error: {response.text}")
            
        resp_json = response.json()
        try:
            return resp_json["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            return "Error: Could not parse response from Gemini API."

    def query(self, question: str, top_k: int = 5, doc_filter: Optional[list[str]] = None,
              chat_history: list[dict] = None) -> tuple[str, list[RetrievedContext]]:
        """Full RAG pipeline: retrieve then generate."""
        contexts = self.retrieve(question, top_k=top_k, doc_filter=doc_filter)
        answer = self.generate(question, contexts, chat_history)
        return answer, contexts

    def remove_document(self, doc_name: str):
        self.store.remove_document(doc_name)

    @property
    def has_documents(self) -> bool:
        return self.store.total_chunks > 0
