import io
import pypdf
import docx
from app.utils.exceptions import BadRequestException

def parse_pdf(file_bytes: bytes) -> str:
    """Extract text from a PDF file using pypdf."""
    try:
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        return "\n".join(text_parts)
    except Exception as e:
        raise BadRequestException(f"Failed to parse PDF file: {e}")

def parse_docx(file_bytes: bytes) -> str:
    """Extract text from a DOCX file using python-docx."""
    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        text_parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text:
                text_parts.append(paragraph.text)
        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text:
                        text_parts.append(cell.text)
        return "\n".join(text_parts)
    except Exception as e:
        raise BadRequestException(f"Failed to parse DOCX file: {e}")

def parse_txt(file_bytes: bytes) -> str:
    """Extract text from a plain TXT file."""
    try:
        return file_bytes.decode("utf-8", errors="ignore")
    except Exception as e:
        raise BadRequestException(f"Failed to parse TXT file: {e}")

def extract_text_from_file(file_bytes: bytes, filename: str) -> str:
    """Main entrypoint to extract text based on filename extension."""
    ext = filename.split(".")[-1].lower()
    if ext == "pdf":
        return parse_pdf(file_bytes)
    elif ext in ["docx", "doc"]:
        return parse_docx(file_bytes)
    elif ext == "txt":
        return parse_txt(file_bytes)
    else:
        raise BadRequestException(f"Unsupported file format: .{ext}. Supported formats are pdf, docx, txt.")
