import pdfplumber
from docx import Document

MAX_SIZE = 2_000_000

def extract_text(upload):
    name = upload.name.lower()
    if upload.size > MAX_SIZE:
        raise ValueError("The file is larger than 2 MB.")
    try:
        if name.endswith(".pdf"):
            with pdfplumber.open(upload) as pdf:
                text = "\n".join(p.extract_text() or "" for p in pdf.pages[:10])
        elif name.endswith(".docx"):
            doc = Document(upload)
            cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
            text = "\n".join([p.text for p in doc.paragraphs] + cells)
        else:
            raise ValueError("Upload a PDF or DOCX file.")
    except ValueError:
        raise
    except Exception:
        raise ValueError("The file could not be read.")
    finally:
        upload.seek(0)
    if not text.strip():
        raise ValueError("No text found. Scanned resumes are not supported.")
    return text
