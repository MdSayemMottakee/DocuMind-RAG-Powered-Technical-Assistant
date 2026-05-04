# DocuMind - RAG-Powered Technical Assistant

DocuMind is a Retrieval-Augmented Generation (RAG) powered web application designed to act as an intelligent document assistant. You can upload various document formats (PDF, TXT, CSV, MD, PY, JSON), index them, and ask complex technical questions based strictly on the uploaded context.

The application leverages a robust vector search pipeline to retrieve relevant context and the Gemini API to generate accurate, grounded, and highly structured answers.

## 📸 UI Previews

### The DocuMind Interface
![DocuMind UI](images/1.png)

### RAG System in Action
![DocuMind Working](images/2.png)

## 🚀 Features

- **Multi-format Document Uploads:** Support for PDF, Text, Markdown, CSV, Python scripts, and JSON.
- **FastAPI Backend:** A highly performant REST API orchestrating the RAG pipeline.
- **Premium Frontend:** Custom HTML/JS/CSS UI featuring dynamic dark-mode glassmorphism, responsive layouts, and micro-animations.
- **Adjustable Context Retrieval:** Choose the number of retrieved context chunks (Top-K) to optimize context length and answer accuracy.
- **Source Citation:** The system attempts to map responses back to the specific retrieved source documents and page numbers.

## 🛠️ Tech Stack

- **Backend:** Python, FastAPI, Uvicorn
- **AI/LLM:** Google Gemini API (`gemini-flash-latest`), SentenceTransformers (for local embeddings)
- **Vector Store:** Custom in-memory Cosine Similarity Vector Store
- **Frontend:** Vanilla HTML5, CSS3 (Glassmorphism), JavaScript

## 🧠 System Evaluation & RAG Analysis

We have conducted an honest evaluation of our RAG pipeline based on a test scenario involving literary analysis (e.g., *The Tell-Tale Heart*). Here is a breakdown of our current system capabilities and areas for improvement.

### What Works Well (Strengths)

1. **Good Retrieval Quality:** The vector search and chunking logic correctly pull highly relevant sections from the text (e.g., murder planning steps, obsession with the eye, confession logic).
2. **Structured, Human-Like Explanations:** The system successfully produces step-by-step breakdowns, thematic analyses, and citations, showcasing exactly what an LLM + RAG system should do.
3. **Strong Thematic Understanding:** The retrieval context is rich enough that the LLM correctly identifies core themes such as sanity vs. madness, guilt, and paranoia.

### 🔮 Future Improvements (Current Weaknesses)

While the retrieval logic is strong, the **generation** side currently suffers from weak grounding control. The following issues will be addressed in future updates:

1. **Hallucinated or Over-Confident Details:** The LLM sometimes hallucinates details not present in the text (e.g., mentioning "cutting off the head, arms, and legs" which is not in the source text). This is a generation issue, not a retrieval issue.
2. **Fake Source Citations:** The model occasionally generates fake citation placeholders (e.g., `[Source 1]`, `[Source 5]`) instead of mapping to real, verified retrieval chunks.
3. **Over-Verbose Answers:** The system tends to mix summary, analysis, and inference, resulting in overly long responses. RAG outputs should ideally be concise, grounded, and source-accurate.

#### Proposed Fixes for Next Version
To resolve the generation issues, we plan to implement the following changes:
- **Force Strict Grounding:** Update the system prompt to explicitly state: *"Answer ONLY using the provided context. If the answer is not explicitly in context, say: 'I cannot find this in the document.' Do NOT add extra details. Do NOT infer beyond context."*
- **Citation Enforcement:** Require that every statement must be tied to a real, provided chunk, and instruct the LLM to never generate source numbers unless explicitly given in the context wrapper.
- **Reduce Hallucination:** Lower the LLM's creativity parameters (e.g., `temperature → 0.2`) to force more deterministic, grounded outputs.

## 💻 Running Locally

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Start the FastAPI Server:**
   ```bash
   uvicorn app:app --host 127.0.0.1 --port 8000 --reload
   ```

3. **Open Application:**
   Navigate to `http://127.0.0.1:8000` in your web browser. Enter your Gemini API key in the sidebar to get started!
