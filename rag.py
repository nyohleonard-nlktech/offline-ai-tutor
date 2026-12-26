"""Offline document library and retrieval for Nyoh.
PDF text is extracted locally, chunked, and indexed in SQLite. Retrieval uses
keyword scoring today; this module deliberately makes no vector-embedding claim.
"""
import os
import re
import sqlite3
import hashlib
from typing import List, Dict, Any, Optional

DB_NAME = "tutor_memory.db"
RESOURCES_DIR = "resources"
UPLOAD_DIR = "library_uploads"

def extract_pdf_text(path: str) -> str:
    """Extract text locally with pypdf; use the legacy extractor as fallback."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(path)
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except ImportError:
        try:
            from rag_legacy import extract_streams_text
            return extract_streams_text(path)
        except Exception:
            return ""
    except Exception:
        return ""

def extract_streams_text(pdf_path: str) -> str:
    """Backward-compatible name used by the original PDF extraction smoke test."""
    return extract_pdf_text(pdf_path)

def chunk_text(text: str, source_doc: str, chunk_size: int = 1200, overlap: int = 150) -> List[Dict[str, Any]]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    words = cleaned.split()
    chunks = []
    size = max(80, chunk_size // 5)
    step = max(40, size - overlap // 5)
    for start in range(0, len(words), step):
        part = words[start:start + size]
        if not part:
            break
        chunks.append({"source_doc": source_doc, "chunk_index": len(chunks)+1,
                       "title": " ".join([w for w in part[:8] if len(w)>2])[:80] or f"Section {len(chunks)+1}",
                       "content": " ".join(part)})
        if start + size >= len(words):
            break
    return chunks

class RAGEngine:
    def __init__(self, db_path: str = DB_NAME):
        self.db_path = db_path
        self._init_rag_table()

    def _init_rag_table(self):
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS rag_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT, source_doc TEXT NOT NULL,
                chunk_index INTEGER NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
            columns = {r[1] for r in conn.execute("PRAGMA table_info(rag_chunks)")}
            if "document_id" not in columns:
                conn.execute("ALTER TABLE rag_chunks ADD COLUMN document_id INTEGER")
            conn.execute("""CREATE TABLE IF NOT EXISTS library_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL,
                stored_name TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
                sha256 TEXT NOT NULL UNIQUE, page_count INTEGER DEFAULT 0,
                chunk_count INTEGER DEFAULT 0, status TEXT NOT NULL DEFAULT 'ready',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
            conn.commit()

    def get_chunk_count(self) -> int:
        with sqlite3.connect(self.db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM rag_chunks").fetchone()[0]

    def list_documents(self) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute("SELECT * FROM library_documents ORDER BY id DESC")]

    def add_pdf(self, path: str, filename: str) -> Dict[str, Any]:
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            existing = conn.execute("SELECT * FROM library_documents WHERE sha256=?", (digest,)).fetchone()
            if existing:
                return dict(existing)
        text = extract_pdf_text(path)
        if not text.strip():
            raise ValueError("No selectable text could be extracted. This may be a scanned PDF; OCR is not included yet.")
        try:
            from pypdf import PdfReader
            pages = len(PdfReader(path).pages)
        except Exception:
            pages = 0
        title = os.path.splitext(filename)[0]
        chunks = chunk_text(text, title)
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute("""INSERT INTO library_documents
                (filename, stored_name, title, sha256, page_count, chunk_count, status)
                VALUES (?, ?, ?, ?, ?, ?, 'ready')""",
                (filename, os.path.basename(path), title, digest, pages, len(chunks)))
            doc_id = cur.lastrowid
            conn.executemany("""INSERT INTO rag_chunks
                (source_doc, chunk_index, title, content, document_id)
                VALUES (?, ?, ?, ?, ?)""",
                [(title, c["chunk_index"], c["title"], c["content"], doc_id) for c in chunks])
            conn.commit()
        return next(d for d in self.list_documents() if d["id"] == doc_id)

    def delete_document(self, document_id: int) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT stored_name FROM library_documents WHERE id=?", (document_id,)).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM rag_chunks WHERE document_id=?", (document_id,))
            conn.execute("DELETE FROM library_documents WHERE id=?", (document_id,))
            conn.commit()
        path = os.path.join(UPLOAD_DIR, os.path.basename(row[0]))
        if os.path.isfile(path):
            os.remove(path)
        return True

    def index_resources(self, force: bool = False) -> int:
        files = [f for f in os.listdir(RESOURCES_DIR) if f.lower().endswith(".pdf")] if os.path.isdir(RESOURCES_DIR) else []
        total = 0
        for filename in files:
            path = os.path.join(RESOURCES_DIR, filename)
            try:
                text = extract_pdf_text(path)
                chunks = chunk_text(text, os.path.splitext(filename)[0])
                with sqlite3.connect(self.db_path) as conn:
                    if force:
                        conn.execute("DELETE FROM rag_chunks WHERE source_doc=?", (os.path.splitext(filename)[0],))
                    else:
                        exists = conn.execute("SELECT 1 FROM rag_chunks WHERE source_doc=? LIMIT 1", (os.path.splitext(filename)[0],)).fetchone()
                        if exists:
                            total += conn.execute("SELECT COUNT(*) FROM rag_chunks WHERE source_doc=?", (os.path.splitext(filename)[0],)).fetchone()[0]
                            continue
                    conn.executemany("INSERT INTO rag_chunks (source_doc, chunk_index, title, content) VALUES (?, ?, ?, ?)",
                        [(c["source_doc"], c["chunk_index"], c["title"], c["content"]) for c in chunks])
                    conn.commit()
                total += len(chunks)
            except Exception:
                continue
        return total

    def search(self, query: str, top_k: int = 4, document_id: Optional[int] = None) -> List[Dict[str, Any]]:
        words = [w.lower() for w in re.findall(r"\w+", query) if len(w)>2]
        stop = {"the","and","for","with","that","this","what","how","why","can","you","are","from","about"}
        keywords = [w for w in words if w not in stop]
        if not keywords:
            return []
        sql = "SELECT id, source_doc, title, content, document_id FROM rag_chunks"
        params = ()
        if document_id is not None:
            sql += " WHERE document_id=?"
            params = (document_id,)
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, params).fetchall()
        scored = []
        for row in rows:
            body, title = row["content"].lower(), row["title"].lower()
            score = sum(title.count(k)*4 + body.count(k) for k in keywords)
            if score:
                item = dict(row)
                item["score"] = score
                scored.append(item)
        scored.sort(key=lambda x:x["score"], reverse=True)
        return scored[:top_k]

    def get_rag_context_prompt(self, query: str, source_doc: Optional[str] = None,
                               document_id: Optional[int] = None) -> str:
        results = self.search(query, top_k=4, document_id=document_id)
        if source_doc:
            results = [r for r in results if r["source_doc"] == source_doc]
        if not results:
            return ""
        excerpts = "\n\n".join(
            f"[{r['source_doc']} — {r['title']}]\n{r['content'][:900]}" for r in results
        )
        return ("# LOCAL STUDY LIBRARY CONTEXT\nUse these retrieved passages as supporting source material. "
                "Distinguish what the document says from your general explanation. If the passages do not answer "
                "the question, say so.\n\n" + excerpts)
