"""
Resume text extraction using pdfplumber.

Only PDF files are supported. Pass raw bytes and get plain text back.
"""
import io
import pdfplumber


def extract_text(file_bytes: bytes, filename: str = "") -> str:
    """
    Extract plain text from a PDF resume.

    Parameters
    ----------
    file_bytes : raw bytes of the uploaded PDF file
    filename   : original filename (kept for API compatibility; not used internally)

    Returns
    -------
    Extracted text joined across all pages, or an empty string on failure.
    """
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
        return "\n".join(pages).strip()
    except Exception:
        return ""
