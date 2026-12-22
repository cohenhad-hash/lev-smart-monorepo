from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from docx import Document
from pptx import Presentation

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024
SUPPORTED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

class FileProcessingError(ValueError):
    pass

@dataclass(frozen=True)
class ProcessedAssignment:
    filename: str
    extension: str
    mime_type: str
    raw_bytes: bytes
    extracted_text: str | None = None

def process_assignment_file(filename: str, content: bytes) -> ProcessedAssignment:
    extension = Path(filename or "").suffix.lower()
    if extension not in SUPPORTED:
        raise FileProcessingError("Unsupported file type. Upload PDF, DOCX, or PPTX.")
    if not content:
        raise FileProcessingError("The uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise FileProcessingError("The file exceeds the 10MB limit.")
    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise FileProcessingError("The uploaded file is not a valid PDF.")
        return ProcessedAssignment(Path(filename).name, extension, SUPPORTED[extension], content)

    _validate_office_package(content)
    text = _extract_docx(content) if extension == ".docx" else _extract_pptx(content)
    if not text.strip():
        raise FileProcessingError("No readable text was found in the uploaded document.")
    return ProcessedAssignment(Path(filename).name, extension, SUPPORTED[extension], content, text)

def _validate_office_package(content: bytes) -> None:
    try:
        with ZipFile(BytesIO(content)) as archive:
            infos = archive.infolist()
            if len(infos) > 2000 or sum(i.file_size for i in infos) > 50 * 1024 * 1024:
                raise FileProcessingError("The Office document expands to an unsafe size.")
    except BadZipFile as exc:
        raise FileProcessingError("The uploaded Office document is invalid.") from exc

def _extract_docx(content: bytes) -> str:
    try:
        doc = Document(BytesIO(content))
    except Exception as exc:
        raise FileProcessingError("Could not read the Word document.") from exc
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for index, table in enumerate(doc.tables, 1):
        parts.append(f"[Table {index}]")
        parts.extend(" | ".join(c.text.strip() for c in row.cells) for row in table.rows)
    return "\n".join(parts)

def _extract_pptx(content: bytes) -> str:
    try:
        presentation = Presentation(BytesIO(content))
    except Exception as exc:
        raise FileProcessingError("Could not read the PowerPoint presentation.") from exc
    parts = []
    for number, slide in enumerate(presentation.slides, 1):
        parts.append(f"[Slide {number}]")
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False) and shape.text.strip():
                parts.append(shape.text.strip())
            if getattr(shape, "has_table", False):
                parts.extend(" | ".join(c.text.strip() for c in row.cells) for row in shape.table.rows)
    return "\n".join(parts)
