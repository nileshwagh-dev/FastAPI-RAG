import os
import re
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# MAIN ENTRY
# ─────────────────────────────────────────────
def parse_document(file_path: str, file_type: str) -> str:
    """Parse any supported document type into plain text."""

    logger.info(f"[PARSER] Starting parse")
    logger.info(f"[PARSER] File path: {file_path}")
    logger.info(f"[PARSER] File type: {file_type}")

    parsers = {
        "pdf": parse_pdf,
        "docx": parse_docx,
        "xlsx": parse_xlsx,
        "xls": parse_xlsx,
        "txt": parse_text,
        "md": parse_text,
        "markdown": parse_text,
        "csv": parse_csv
    }

    parser = parsers.get(file_type.lower())

    if not parser:
        raise ValueError(f"Unsupported file type: {file_type}")

    if not os.path.exists(file_path):
        raise FileNotFoundError(file_path)

    text = parser(file_path)

    logger.info(f"[PARSER] Extracted characters: {len(text)}")
    logger.info(f"[PARSER SAMPLE]\n{text[:500]}")

    return text


# ─────────────────────────────────────────────
# PDF PARSER
# ─────────────────────────────────────────────
def parse_pdf(file_path: str) -> str:
    import pdfplumber

    logger.info(f"[PDF] Opening file: {file_path}")

    text_parts = []

    with pdfplumber.open(file_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            text = page.extract_text()

            if text:
                text_parts.append(f"[Page {page_num}]\n{text}")

            tables = page.extract_tables()
            if tables:
                for table in tables:
                    text_parts.append(f"[Table Page {page_num}]\n{format_table(table)}")

    return "\n\n".join(text_parts)


# ─────────────────────────────────────────────
# DOCX PARSER
# ─────────────────────────────────────────────
def parse_docx(file_path: str) -> str:
    from docx import Document

    doc = Document(file_path)

    text_parts = []

    for para in doc.paragraphs:
        if para.text.strip():
            text_parts.append(para.text.strip())

    for table in doc.tables:
        rows = []
        for row in table.rows:
            rows.append(" | ".join(cell.text.strip() for cell in row.cells))
        text_parts.append("[TABLE]\n" + "\n".join(rows))

    return "\n\n".join(text_parts)


# ─────────────────────────────────────────────
# XLSX PARSER
# ─────────────────────────────────────────────
def parse_xlsx(file_path: str) -> str:
    import openpyxl

    logger.info(f"[XLSX] Opening file: {file_path}")

    wb = openpyxl.load_workbook(file_path, data_only=True)

    text_parts = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []

        for row in ws.iter_rows(values_only=True):
            if any(cell is not None for cell in row):
                rows.append(" | ".join(str(c) if c is not None else "" for c in row))

        logger.info(f"[XLSX] Sheet {sheet_name} rows: {len(rows)}")

        if rows:
            text_parts.append(f"[Sheet: {sheet_name}]\n" + "\n".join(rows))

    return "\n\n".join(text_parts)


# ─────────────────────────────────────────────
# TXT / MD
# ─────────────────────────────────────────────
def parse_text(file_path: str) -> str:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


# ─────────────────────────────────────────────
# TABLE FORMATTER
# ─────────────────────────────────────────────
def format_table(table: List[List]) -> str:
    rows = []
    for row in table:
        if row:
            rows.append(" | ".join(str(cell) if cell else "" for cell in row))
    return "\n".join(rows)


# ─────────────────────────────────────────────
# SAFE CHUNKING (FIXED FOR EMBEDDINGS)
# ─────────────────────────────────────────────
def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> List[Dict]:

    logger.info(f"[CHUNK] Starting chunking")
    logger.info(f"[CHUNK] Input length: {len(text)}")

    # clean noise
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)

    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

    logger.info(f"[CHUNK] Paragraphs found: {len(paragraphs)}")

    chunks = []
    current_chunk = ""
    chunk_index = 0

    for para in paragraphs:

        # ─────────────────────────────
        # 🚨 HARD SPLIT VERY LARGE PARAGRAPHS
        # ─────────────────────────────
        if len(para) > chunk_size:
            for i in range(0, len(para), chunk_size):
                part = para[i:i + chunk_size]
                chunks.append({
                    "text": part,
                    "chunk_index": chunk_index
                })
                chunk_index += 1
            continue

        # normal packing
        if len(current_chunk) + len(para) <= chunk_size:
            current_chunk += ("\n\n" if current_chunk else "") + para
        else:
            if current_chunk:
                chunks.append({
                    "text": current_chunk,
                    "chunk_index": chunk_index
                })
                chunk_index += 1

                overlap_text = current_chunk[-overlap:] if len(current_chunk) > overlap else current_chunk
                current_chunk = overlap_text + "\n\n" + para
            else:
                current_chunk = para

    if current_chunk:
        chunks.append({
            "text": current_chunk,
            "chunk_index": chunk_index
        })

    logger.info(f"[CHUNK] Final chunks created: {len(chunks)}")

    return chunks



def parse_csv(file_path: str) -> str:
    import pandas as pd

    logger.info(f"[CSV] Opening file: {file_path}")

    df = pd.read_csv(file_path)

    # convert to RAG-friendly text format
    rows = []

    for i, row in df.iterrows():
        row_text = " | ".join([f"{col}:{row[col]}" for col in df.columns])
        rows.append(f"[Row {i}] {row_text}")

    return "\n".join(rows)
