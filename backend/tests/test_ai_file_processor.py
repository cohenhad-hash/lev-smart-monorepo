from io import BytesIO
import pytest
from docx import Document
from pptx import Presentation
from app.modules.ai_assistant.file_processor import FileProcessingError, MAX_FILE_SIZE_BYTES, process_assignment_file

def make_docx():
    doc = Document()
    doc.add_paragraph("Assignment answer")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Question"
    table.cell(0, 1).text = "Answer"
    out = BytesIO()
    doc.save(out)
    return out.getvalue()

def make_pptx():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "Slide title"
    shape = slide.shapes.add_textbox(100, 100, 500, 100)
    shape.text = "Slide content"
    out = BytesIO()
    prs.save(out)
    return out.getvalue()

def test_docx_extracts_paragraphs_and_tables():
    result = process_assignment_file("answer.docx", make_docx())
    assert "Assignment answer" in result.extracted_text
    assert "Question | Answer" in result.extracted_text

def test_pptx_extracts_slide_text():
    result = process_assignment_file("slides.pptx", make_pptx())
    assert "[Slide 1]" in result.extracted_text
    assert "Slide title" in result.extracted_text
    assert "Slide content" in result.extracted_text

def test_rejects_unsupported_extension():
    with pytest.raises(FileProcessingError, match="Unsupported"):
        process_assignment_file("answer.txt", b"text")

def test_rejects_over_10mb():
    with pytest.raises(FileProcessingError, match="10MB"):
        process_assignment_file("answer.docx", b"x" * (MAX_FILE_SIZE_BYTES + 1))

def test_rejects_invalid_pdf():
    with pytest.raises(FileProcessingError, match="valid PDF"):
        process_assignment_file("answer.pdf", b"not pdf")
