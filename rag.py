"""
rag.py - Retrieval-Augmented Generation (RAG) module for Local Python Tutor.
Extracts course content from PDF resources, indexes them into SQLite,
and provides semantic/keyword retrieval for grounding tutor responses.
"""

import os
import re
import zlib
import sqlite3
from typing import List, Dict, Any, Optional

DB_NAME = "tutor_memory.db"
RESOURCES_DIR = "resources"

def extract_streams_text(pdf_path: str) -> str:
    """Extracts text streams from a PDF file using standard library."""
    if not os.path.exists(pdf_path):
        return ""
    
    with open(pdf_path, "rb") as f:
        content = f.read()

    extracted_chunks = []
    idx = 0
    total_len = len(content)

    while idx < total_len:
        start_idx = content.find(b"stream", idx)
        if start_idx == -1:
            break

        stream_data_start = start_idx + 6
        if stream_data_start < total_len and content[stream_data_start:stream_data_start+1] == b"\r":
            stream_data_start += 1
        if stream_data_start < total_len and content[stream_data_start:stream_data_start+1] == b"\n":
            stream_data_start += 1

        end_idx = content.find(b"endstream", stream_data_start)
        if end_idx == -1:
            break

        raw_stream = content[stream_data_start:end_idx].rstrip(b"\r\n")
        idx = end_idx + 9

        # Filter out large image/binary streams
        if len(raw_stream) > 150000:
            continue

        data = None
        try:
            data = zlib.decompress(raw_stream)
        except Exception:
            try:
                data = zlib.decompress(raw_stream, -15)
            except Exception:
                continue

        try:
            text_block = data.decode("latin1", errors="ignore")
            if "BT" not in text_block:
                continue

            # Extract Tj text
            tjs = re.findall(r"\((.*?)\)\s*Tj", text_block)
            for t in tjs:
                clean_t = t.replace("\\(", "(").replace("\\)", ")").replace("\\n", " ")
                clean_t = clean_t.encode('latin1', errors='ignore').decode('utf-8', errors='ignore')
                if len(clean_t.strip()) > 1:
                    extracted_chunks.append(clean_t.strip())

            # Extract TJ array text
            tj_arrays = re.findall(r"\[(.*?)\]\s*TJ", text_block)
            for arr in tj_arrays:
                items = re.findall(r"\((.*?)\)", arr)
                merged = "".join(items).replace("\\(", "(").replace("\\)", ")")
                merged = merged.encode('latin1', errors='ignore').decode('utf-8', errors='ignore')
                if len(merged.strip()) > 1:
                    extracted_chunks.append(merged.strip())
        except Exception:
            continue

    return " ".join(extracted_chunks)


def chunk_text(text: str, source_doc: str, chunk_size: int = 1200, overlap: int = 150) -> List[Dict[str, Any]]:
    """Splits raw text into overlapping chunks suitable for local RAG retrieval."""
    # Clean excessive whitespace
    cleaned = re.sub(r"\s+", " ", text).strip()
    words = cleaned.split(" ")
    chunks = []
    
    start = 0
    chunk_id = 1
    
    while start < len(words):
        end = min(start + chunk_size // 5, len(words))
        chunk_words = words[start:end]
        chunk_str = " ".join(chunk_words)
        
        # Derive a short title / heading from first few words
        title_words = [w for w in chunk_words[:8] if len(w) > 2]
        title = " ".join(title_words) if title_words else f"Section {chunk_id}"
        
        chunks.append({
            "source_doc": source_doc,
            "chunk_index": chunk_id,
            "title": title[:80],
            "content": chunk_str
        })
        
        if end >= len(words):
            break
        start += (chunk_size // 5) - (overlap // 5)
        chunk_id += 1
        
    return chunks


class RAGEngine:
    def __init__(self, db_path: str = DB_NAME):
        self.db_path = db_path
        self._init_rag_table()

    def _init_rag_table(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS rag_chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_doc TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def get_chunk_count(self) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM rag_chunks")
            return cursor.fetchone()[0]

    def index_resources(self, force: bool = False) -> int:
        """Indexes all PDFs in the resources folder into SQLite."""
        if not force and self.get_chunk_count() > 0:
            return self.get_chunk_count()

        pdf_files = [
            ("Algorithm and programming languages UNIT 1.pdf", "Unit 1: Algorithms & Languages"),
            ("Unit 2 Python_Programming.pdf", "Unit 2: Python Programming")
        ]

        total_indexed = 0
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            if force:
                cursor.execute("DELETE FROM rag_chunks")

            for filename, label in pdf_files:
                pdf_path = os.path.join(RESOURCES_DIR, filename)
                if not os.path.exists(pdf_path):
                    continue

                print(f"Extracting and chunking {label} ({filename})...")
                text = extract_streams_text(pdf_path)
                if not text:
                    continue

                chunks = chunk_text(text, source_doc=label)
                for c in chunks:
                    cursor.execute("""
                        INSERT INTO rag_chunks (source_doc, chunk_index, title, content)
                        VALUES (?, ?, ?, ?)
                    """, (c["source_doc"], c["chunk_index"], c["title"], c["content"]))
                    total_indexed += 1

            conn.commit()

        print(f"RAG indexing complete: {total_indexed} chunks stored.")
        return total_indexed

    def search(self, query: str, top_k: int = 2) -> List[Dict[str, Any]]:
        """
        Fast keyword/BM25-style search over course document chunks.
        """
        # Tokenize query into meaningful search keywords
        query_words = [w.lower() for w in re.findall(r"\w+", query) if len(w) > 2]
        stopwords = {"the", "and", "for", "with", "that", "this", "what", "how", "why", "can", "you", "are"}
        keywords = [w for w in query_words if w not in stopwords]

        if not keywords:
            return []

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT id, source_doc, title, content FROM rag_chunks")
            rows = cursor.fetchall()

        # Score chunks based on keyword frequencies
        scored_chunks = []
        for r in rows:
            content_lower = r["content"].lower()
            title_lower = r["title"].lower()
            score = 0
            for kw in keywords:
                # Title matches have higher weight
                score += title_lower.count(kw) * 3
                score += content_lower.count(kw)
            
            if score > 0:
                scored_chunks.append((score, dict(r)))

        # Sort descending by score
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored_chunks[:top_k]]

    def get_rag_context_prompt(self, query: str) -> str:
        """Formats retrieved chunks into a compact prompt injection for Nyoh (~150 tokens)."""
        results = self.search(query, top_k=1)
        if not results:
            return ""

        top = results[0]
        # Return a concise excerpt
        snippet = top["content"][:400].strip()
        return (
            f"# OFFICIAL COURSE MATERIAL REFERENCE ({top['source_doc']})\n"
            f"\"{snippet}...\"\n"
            f"- Ground your explanation in this verified course concept where applicable."
        )
