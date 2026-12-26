"""Smoke-test PDF text extraction using the project's RAG implementation."""
from rag import extract_streams_text

if __name__ == "__main__":
    import sys
    for path in sys.argv[1:]:
        text = extract_streams_text(path)
        print(f"{path}: extracted {len(text)} characters")
        print(text[:300].replace("\n", " "))
