"""
DocuMind — RAG-Powered Technical Assistant
FastAPI Backend
"""

import os
import sys
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.rag_engine import RAGPipeline

app = FastAPI(title="DocuMind API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
pipeline = None
doc_stats = {}

# Serve static files
# We will create the static directory next
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def read_index():
    try:
        with open("static/index.html", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "Frontend not found. Please create static/index.html."

@app.post("/api/key")
async def set_api_key(key: str = Form(...)):
    global pipeline
    if not key:
        raise HTTPException(status_code=400, detail="API key is required")
    pipeline = RAGPipeline(api_key=key)
    return {"status": "success", "message": "API Key saved"}

@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    global pipeline
    if pipeline is None:
        raise HTTPException(status_code=401, detail="API key not set")
    
    contents = await file.read()
    try:
        n_chunks = pipeline.ingest_file(contents, file.filename)
        doc_stats[file.filename] = {
            "chunks": n_chunks,
            "size": len(contents),
            "type": file.filename.rsplit(".", 1)[-1].upper() if "." in file.filename else "TXT"
        }
        return {"status": "success", "chunks": n_chunks, "filename": file.filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/documents")
async def get_documents():
    return {"documents": doc_stats}

@app.delete("/api/documents/{filename}")
async def delete_document(filename: str):
    global pipeline
    if pipeline is None:
        raise HTTPException(status_code=401, detail="API key not set")
    
    if filename in doc_stats:
        pipeline.remove_document(filename)
        del doc_stats[filename]
        return {"status": "success"}
    raise HTTPException(status_code=404, detail="Document not found")

class QueryRequest(BaseModel):
    query: str
    top_k: int = 5
    chat_history: list = []

@app.post("/api/query")
async def query_rag(request: QueryRequest):
    global pipeline
    if pipeline is None:
        raise HTTPException(status_code=401, detail="API key not set")
    if not pipeline.has_documents:
        raise HTTPException(status_code=400, detail="No documents uploaded")
        
    try:
        answer, contexts = pipeline.query(request.query, top_k=request.top_k, chat_history=request.chat_history)
        
        sources = []
        for ctx in contexts:
            sources.append({
                "doc_name": ctx.chunk.doc_name,
                "page_num": ctx.chunk.page_num,
                "score": ctx.score,
                "text": ctx.chunk.text
            })
            
        return {
            "answer": answer,
            "sources": sources
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
