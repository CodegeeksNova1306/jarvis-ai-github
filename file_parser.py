"""
J.A.R.V.I.S. — Multi-Format Document & File Parser
Extracts readable text, tables, data, and metadata from diverse user-uploaded files:
PDF, DOCX, XLSX, XLS, CSV, TXT, MD, PY, R, CMD, BAT, PPTX, JSON, images, and other source formats.
"""

import os
import json
import csv
import traceback
from pathlib import Path


def parse_uploaded_file(file_path: str, max_chars: int = 25000) -> dict:
    """
    Intelligently parses any supported user file and extracts structured content.
    Returns a dictionary:
    {
        "filename": str,
        "extension": str,
        "path": str,
        "size_bytes": int,
        "summary": str,
        "content": str,
        "error": None or str
    }
    """
    if not os.path.exists(file_path):
        return {
            "filename": os.path.basename(file_path),
            "extension": "",
            "path": file_path,
            "size_bytes": 0,
            "summary": "File not found.",
            "content": "",
            "error": "File does not exist."
        }

    ext = os.path.splitext(file_path)[1].lower()
    fname = os.path.basename(file_path)
    size = os.path.getsize(file_path)

    result = {
        "filename": fname,
        "extension": ext,
        "path": os.path.abspath(file_path),
        "size_bytes": size,
        "summary": "",
        "content": "",
        "error": None
    }

    try:
        if ext in (".txt", ".md", ".py", ".r", ".cmd", ".bat", ".json", ".js", ".ts", ".html", ".css", ".xml", ".yaml", ".yml", ".sql", ".sh"):
            result["content"] = _parse_text_file(file_path, max_chars)
            result["summary"] = f"Text/Code file ({ext}) with {len(result['content'])} characters."

        elif ext == ".pdf":
            result["content"] = _parse_pdf_file(file_path, max_chars)
            result["summary"] = f"PDF Document ({size // 1024} KB) extracted."

        elif ext in (".docx", ".doc"):
            result["content"] = _parse_docx_file(file_path, max_chars)
            result["summary"] = f"Word Document ({ext}) extracted."

        elif ext in (".xlsx", ".xls"):
            result["content"] = _parse_excel_file(file_path, max_chars)
            result["summary"] = f"Excel Spreadsheet ({ext}) extracted."

        elif ext == ".csv":
            result["content"] = _parse_csv_file(file_path, max_chars)
            result["summary"] = f"CSV Dataset ({size // 1024} KB) extracted."

        elif ext in (".pptx", ".ppt"):
            result["content"] = _parse_pptx_file(file_path, max_chars)
            result["summary"] = f"PowerPoint Presentation ({ext}) extracted."

        elif ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
            result["content"] = f"[IMAGE FILE: {fname} - Size: {size // 1024} KB]"
            result["summary"] = f"Visual Image ({ext}, {size // 1024} KB) ready for multimodal inspection."

        else:
            # Fallback text attempt
            try:
                result["content"] = _parse_text_file(file_path, max_chars)
                result["summary"] = f"Generic file ({ext}) parsed as raw text."
            except Exception:
                result["content"] = f"[BINARY FILE: {fname} ({ext})]"
                result["summary"] = f"Binary file ({ext})."

    except Exception as e:
        result["error"] = str(e)
        result["content"] = f"[Error reading {fname}: {e}]"
        result["summary"] = f"Failed to extract content: {e}"

    # Truncate content safely if exceeding limit
    if len(result["content"]) > max_chars:
        result["content"] = result["content"][:max_chars] + f"\n\n... [Content truncated at {max_chars} characters] ..."

    return result


def _parse_text_file(file_path: str, max_chars: int) -> str:
    """Reads text/code with encoding fallbacks."""
    for enc in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            with open(file_path, "r", encoding=enc, errors="replace") as f:
                return f.read(max_chars + 1000)
        except Exception:
            continue
    return "[Could not read text with standard encodings]"


def _parse_pdf_file(file_path: str, max_chars: int) -> str:
    """Extracts text from PDF using pypdf or PyPDF2."""
    text_chunks = []
    try:
        import pypdf
        reader = pypdf.PdfReader(file_path)
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            text_chunks.append(f"--- Page {i + 1} ---\n{page_text}")
            if sum(len(c) for c in text_chunks) > max_chars:
                break
        return "\n\n".join(text_chunks)
    except Exception:
        pass

    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(file_path)
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            text_chunks.append(f"--- Page {i + 1} ---\n{page_text}")
            if sum(len(c) for c in text_chunks) > max_chars:
                break
        return "\n\n".join(text_chunks)
    except Exception as e:
        return f"[PDF Parser notice: {e}]"


def _parse_docx_file(file_path: str, max_chars: int) -> str:
    """Extracts text, headings, and tables from DOCX."""
    try:
        from docx import Document
        doc = Document(file_path)
        lines = []
        for p in doc.paragraphs:
            if p.text.strip():
                if p.style and p.style.name.startswith("Heading"):
                    lines.append(f"### {p.text.strip()}")
                else:
                    lines.append(p.text.strip())

        # Extract tables
        for t_idx, table in enumerate(doc.tables):
            lines.append(f"\n[Table {t_idx + 1}]")
            for row in table.rows[:30]:  # limit rows
                row_vals = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                lines.append(" | ".join(row_vals))

        return "\n\n".join(lines)
    except Exception as e:
        return f"[Word Document parse error: {e}]"


def _parse_excel_file(file_path: str, max_chars: int) -> str:
    """Extracts sheets and formatted preview from Excel."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(file_path, data_only=True)
        chunks = []
        for sheetname in wb.sheetnames:
            ws = wb[sheetname]
            chunks.append(f"=== Sheet: {sheetname} ===")
            max_r = min(ws.max_row or 0, 50)
            max_c = min(ws.max_column or 0, 20)
            for r in range(1, max_r + 1):
                row_vals = []
                for c in range(1, max_c + 1):
                    val = ws.cell(row=r, column=c).value
                    row_vals.append(str(val) if val is not None else "")
                if any(row_vals):
                    chunks.append(" | ".join(row_vals))
            chunks.append("")
        wb.close()
        return "\n".join(chunks)
    except Exception as e:
        return f"[Excel parse error: {e}]"


def _parse_csv_file(file_path: str, max_chars: int) -> str:
    """Extracts CSV header, summary statistics, and sample rows."""
    try:
        lines = []
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            headers = next(reader, None)
            if headers:
                lines.append(f"CSV Columns ({len(headers)}): {', '.join(headers)}\nSample Rows:")
                for i, row in enumerate(reader):
                    if i >= 40:
                        lines.append(f"... and more rows.")
                        break
                    lines.append(f"Row {i+1}: " + " | ".join(row))
        return "\n".join(lines)
    except Exception as e:
        return f"[CSV parse error: {e}]"


def _parse_pptx_file(file_path: str, max_chars: int) -> str:
    """Extracts slides and text shapes from PowerPoint."""
    try:
        from pptx import Presentation
        prs = Presentation(file_path)
        slides_text = []
        for i, slide in enumerate(prs.slides):
            texts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    for paragraph in shape.text_frame.paragraphs:
                        if paragraph.text.strip():
                            texts.append(paragraph.text.strip())
            title = slide.shapes.title.text if slide.shapes.title else f"Slide {i+1}"
            slides_text.append(f"--- Slide {i+1}: {title} ---\n" + "\n".join(texts))
        return "\n\n".join(slides_text)
    except Exception as e:
        return f"[PowerPoint parse error: {e}]"


def format_multi_file_context(parsed_files: list) -> str:
    """Combines multiple parsed files into a clean markdown context block for Gemini."""
    if not parsed_files:
        return ""

    context_lines = [
        "==================================================================",
        f"ATTACHED USER FILES ({len(parsed_files)} files uploaded into this context):",
        "=================================================================="
    ]

    for i, f in enumerate(parsed_files, 1):
        context_lines.append(f"\n--- [FILE {i}: {f['filename']}] ---")
        context_lines.append(f"Path: {f['path']}")
        context_lines.append(f"Type: {f['extension'].upper()} | Size: {f['size_bytes'] // 1024} KB")
        context_lines.append("Content Extracted:")
        context_lines.append(f['content'])
        context_lines.append("--- [END OF FILE] ---")

    context_lines.append("==================================================================")
    context_lines.append("Please reference, analyze, and synthesize data across all the above uploaded files.")
    return "\n".join(context_lines)
