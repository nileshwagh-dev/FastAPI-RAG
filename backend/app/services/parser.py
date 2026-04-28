import os
import re
from typing import List, Dict
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


def parse_document(file_path: str, file_type: str) -> str:
    """Parse any supported document type into plain text."""
    parsers = {
        "pdf": parse_pdf,
        "docx": parse_docx,
        "xlsx": parse_xlsx,
        "xls": parse_xlsx,
        "txt": parse_text,
        "md": parse_text,
        "markdown": parse_text,
    }
    parser = parsers.get(file_type.lower())
    if not parser:
        raise ValueError(f"Unsupported file type: {file_type}")
    return parser(file_path)


def parse_pdf(file_path: str) -> str:
    import pdfplumber
    text_parts = []
    with pdfplumber.open(file_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            text = page.extract_text()
            if text:
                text_parts.append(f"[Page {page_num}]\n{text}")
            # Also extract tables
            tables = page.extract_tables()
            for table in tables:
                if table:
                    table_text = format_table(table)
                    text_parts.append(f"[Table on Page {page_num}]\n{table_text}")
    return "\n\n".join(text_parts)


def parse_docx(file_path: str) -> str:
    from docx import Document
    doc = Document(file_path)
    text_parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            text_parts.append(para.text)
    # Extract tables
    for i, table in enumerate(doc.tables, 1):
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(" | ".join(cells))
        if rows:
            text_parts.append(f"[Table {i}]\n" + "\n".join(rows))
    return "\n\n".join(text_parts)


def parse_xlsx(file_path: str) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(file_path, data_only=True)
    text_parts = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []
        for row in ws.iter_rows(values_only=True):
            if any(cell is not None for cell in row):
                row_text = " | ".join(str(c) if c is not None else "" for c in row)
                rows.append(row_text)
        if rows:
            text_parts.append(f"[Sheet: {sheet_name}]\n" + "\n".join(rows))
    return "\n\n".join(text_parts)


def parse_text(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def format_table(table: List[List]) -> str:
    rows = []
    for row in table:
        if row:
            rows.append(" | ".join(str(cell) if cell else "" for cell in row))
    return "\n".join(rows)


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> List[Dict]:
    """
    Smart chunking: tries to split on paragraph/sentence boundaries.
    Returns list of dicts with 'text' and 'chunk_index'.
    """
    # Clean up excessive whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)

    # Split into paragraphs first
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

    chunks = []
    current_chunk = ""
    chunk_index = 0

    for para in paragraphs:
        if len(current_chunk) + len(para) <= chunk_size:
            current_chunk += ("\n\n" if current_chunk else "") + para
        else:
            if current_chunk:
                chunks.append({"text": current_chunk, "chunk_index": chunk_index})
                chunk_index += 1
                # Keep overlap from end of last chunk
                overlap_text = current_chunk[-overlap:] if len(current_chunk) > overlap else current_chunk
                current_chunk = overlap_text + "\n\n" + para
            else:
                # Paragraph itself is too large, split by sentences
                sentences = re.split(r'(?<=[.!?])\s+', para)
                for sent in sentences:
                    if len(current_chunk) + len(sent) <= chunk_size:
                        current_chunk += (" " if current_chunk else "") + sent
                    else:
                        if current_chunk:
                            chunks.append({"text": current_chunk, "chunk_index": chunk_index})
                            chunk_index += 1
                        current_chunk = sent

    if current_chunk:
        chunks.append({"text": current_chunk, "chunk_index": chunk_index})

    return chunks
