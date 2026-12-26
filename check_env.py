import sys
for pkg in ['pypdf', 'fitz', 'pdfplumber', 'fastapi', 'flask', 'uvicorn', 'sentence_transformers']:
    try:
        __import__(pkg)
        print(f"{pkg}: AVAILABLE")
    except ImportError:
        print(f"{pkg}: NOT installed")
