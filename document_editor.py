from __future__ import annotations

"""J.A.R.V.I.S. — Uploaded Document Editor (PDF, Word DOCX, Excel XLSX)
Edits uploaded files ONLY upon explicit user instruction and after SafetyManager approval.
Saves modified copies inside JARVIS_Workspace so original user files are never overwritten.
"""
import io
import json
import os
import re
from datetime import datetime
from pathlib import Path
from file_manager import get_jarvis_workspace
from safety_manager import ActionRequest, SafetyViolationError, get_safety_manager

EDITABLE_EXTENSIONS = {".pdf", ".docx", ".xlsx"}


def is_document_edit_intent(command: str, uploaded_files: list | None) -> bool:
    """
    Returns True ONLY when the user has uploaded at least one PDF/DOCX/XLSX file
    AND explicitly instructs JARVIS to edit/modify/update it.
    """
    if not uploaded_files:
        return False
    has_editable = any(
        os.path.splitext(f.get("path", ""))[1].lower() in EDITABLE_EXTENSIONS
        for f in uploaded_files
    )
    if not has_editable:
        return False
    cmd = command.lower().strip()
    edit_verbs = (
        "edit ", "modify ", "update ", "change ", "replace ", "fix ",
        "correct ", "add to ", "insert ", "append ", "remove from ",
        "delete from ", "fill ", "rewrite ", "revise ", "alter "
    )
    target_nouns = (
        "file", "document", "doc", "word", "docx", "pdf",
        "excel", "spreadsheet", "sheet", "xlsx", "uploaded", "attached", "this", "it"
    )
    return any(v in cmd for v in edit_verbs) and any(n in cmd for n in target_nouns)


def _select_target_file(command: str, uploaded_files: list) -> dict | None:
    """Picks the specific uploaded file mentioned by name or extension, defaulting to the latest upload."""
    cmd = command.lower()
    editable = [
        f for f in uploaded_files
        if os.path.splitext(f.get("path", ""))[1].lower() in EDITABLE_EXTENSIONS
        and os.path.exists(f.get("path", ""))
    ]
    if not editable:
        return None
    # 1. Exact filename match
    for f in reversed(editable):
        if f["filename"].lower() in cmd:
            return f
    # 2. Extension hint match
    if "pdf" in cmd:
        for f in reversed(editable):
            if f["extension"].lower() == ".pdf":
                return f
    if any(w in cmd for w in ("word", "docx", "doc")):
        for f in reversed(editable):
            if f["extension"].lower() == ".docx":
                return f
    if any(w in cmd for w in ("excel", "xlsx", "sheet", "spreadsheet")):
        for f in reversed(editable):
            if f["extension"].lower() == ".xlsx":
                return f
    return editable[-1]


def _extract_json_plan(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def _edit_docx(src_path: str, out_path: str, instruction: str, content_preview: str, gemini_brain) -> str:
    from docx import Document
    doc = Document(src_path)
    prompt = (
        "You are editing a Word (.docx) document per the user's exact instruction.\n"
        f"User Instruction: {instruction}\n\n"
        f"Current Document Content:\n{content_preview[:15000]}\n\n"
        "Return ONLY valid JSON with this schema:\n"
        "{\n"
        '  "replacements": [{"find": "exact old text", "replace": "new text"}],\n'
        '  "append_paragraphs": ["optional new paragraph to add at end"],\n'
        '  "change_summary": "short 1-sentence summary of edits made"\n'
        "}"
    )
    resp = gemini_brain.model.generate_content(prompt)
    plan = _extract_json_plan(resp.text)
    replaced_count = 0
    for item in plan.get("replacements", []):
        old_txt = item.get("find", "")
        new_txt = item.get("replace", "")
        if not old_txt:
            continue
        for p in doc.paragraphs:
            if old_txt in p.text:
                for run in p.runs:
                    if old_txt in run.text:
                        run.text = run.text.replace(old_txt, new_txt)
                        replaced_count += 1
                if old_txt in p.text:
                    p.text = p.text.replace(old_txt, new_txt)
                    replaced_count += 1
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if old_txt in cell.text:
                        cell.text = cell.text.replace(old_txt, new_txt)
                        replaced_count += 1
    for para_text in plan.get("append_paragraphs", []):
        if para_text.strip():
            doc.add_paragraph(para_text.strip())
    doc.save(out_path)
    return plan.get("change_summary", f"Applied {replaced_count} text updates to Word document.")


def _edit_excel(src_path: str, out_path: str, instruction: str, content_preview: str, gemini_brain) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(src_path)
    prompt = (
        "You are editing an Excel (.xlsx) workbook per the user's exact instruction.\n"
        f"Sheet names: {wb.sheetnames}\n"
        f"User Instruction: {instruction}\n\n"
        f"Current Workbook Preview:\n{content_preview[:15000]}\n\n"
        "Return ONLY valid JSON with this schema:\n"
        "{\n"
        '  "cell_updates": [{"sheet": "Sheet1", "cell": "B2", "value": 123}],\n'
        '  "append_rows": [{"sheet": "Sheet1", "values": ["col1", "col2"]}],\n'
        '  "change_summary": "short 1-sentence summary of spreadsheet edits"\n'
        "}"
    )
    resp = gemini_brain.model.generate_content(prompt)
    plan = _extract_json_plan(resp.text)
    for upd in plan.get("cell_updates", []):
        sname = upd.get("sheet") or wb.sheetnames[0]
        ws = wb[sname] if sname in wb.sheetnames else wb.active
        cell_ref = upd.get("cell")
        if cell_ref:
            ws[cell_ref] = upd.get("value")
    for row_item in plan.get("append_rows", []):
        sname = row_item.get("sheet") or wb.sheetnames[0]
        ws = wb[sname] if sname in wb.sheetnames else wb.active
        vals = row_item.get("values", [])
        if vals:
            ws.append(vals)
    wb.save(out_path)
    wb.close()
    return plan.get("change_summary", "Updated Excel workbook cells/rows per your instructions.")


def _edit_pdf(src_path: str, out_path: str, instruction: str, content_preview: str, gemini_brain) -> str:
    import pypdf
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    reader = pypdf.PdfReader(src_path)
    total_pages = len(reader.pages)
    prompt = (
        "You are editing a PDF file per the user's exact instruction.\n"
        f"Total pages: {total_pages}\n"
        f"User Instruction: {instruction}\n\n"
        f"Extracted PDF Text:\n{content_preview[:15000]}\n\n"
        "Return ONLY valid JSON with this schema:\n"
        "{\n"
        '  "delete_pages_1_indexed": [],\n'
        '  "append_page_title": "Optional Title for New Page or empty string",\n'
        '  "append_page_body": "Optional text to append as a new page or empty string",\n'
        '  "header_note": "Optional short note stamped at top of page 1 or empty string",\n'
        '  "change_summary": "short 1-sentence summary of PDF modifications"\n'
        "}"
    )
    resp = gemini_brain.model.generate_content(prompt)
    plan = _extract_json_plan(resp.text)
    delete_set = {int(p) - 1 for p in plan.get("delete_pages_1_indexed", []) if str(p).isdigit()}
    writer = pypdf.PdfWriter()
    header_note = (plan.get("header_note") or "").strip()
    for idx, page in enumerate(reader.pages):
        if idx in delete_set:
            continue
        if idx == 0 and header_note:
            packet = io.BytesIO()
            can = canvas.Canvas(packet, pagesize=letter)
            can.setFont("Helvetica-Bold", 10)
            can.drawString(40, 760, header_note[:110])
            can.save()
            packet.seek(0)
            overlay_pdf = pypdf.PdfReader(packet)
            page.merge_page(overlay_pdf.pages[0])
        writer.add_page(page)
    new_title = (plan.get("append_page_title") or "").strip()
    new_body = (plan.get("append_page_body") or "").strip()
    if new_title or new_body:
        packet = io.BytesIO()
        can = canvas.Canvas(packet, pagesize=letter)
        y = 740
        if new_title:
            can.setFont("Helvetica-Bold", 14)
            can.drawString(50, y, new_title[:90])
            y -= 28
        can.setFont("Helvetica", 11)
        for line in new_body.splitlines():
            for chunk in [line[i : i + 88] for i in range(0, max(len(line), 1), 88)]:
                if y < 60:
                    can.showPage()
                    y = 740
                    can.setFont("Helvetica", 11)
                can.drawString(50, y, chunk)
                y -= 16
        can.save()
        packet.seek(0)
        extra_reader = pypdf.PdfReader(packet)
        for p in extra_reader.pages:
            writer.add_page(p)
    with open(out_path, "wb") as f_out:
        writer.write(f_out)
    return plan.get("change_summary", "Updated PDF document per your instructions.")


def edit_uploaded_document(
    command: str,
    uploaded_files: list,
    gemini_brain,
    session_id: str = "desktop:local",
) -> dict:
    """
    Main entrypoint called by commands.py when user explicitly requests editing an uploaded file.
    Returns: {"success": bool, "summary": str, "speak_text": str, "output_path": str | None}
    """
    target_file = _select_target_file(command, uploaded_files)
    if not target_file:
        return {
            "success": False,
            "summary": "❌ Please upload a `.pdf`, `.docx`, or `.xlsx` file first before asking me to edit it.",
            "speak_text": "Please upload a PDF, Word, or Excel file first, sir.",
            "output_path": None,
        }
    if not gemini_brain or not gemini_brain.is_configured:
        return {
            "success": False,
            "summary": "❌ Gemini AI must be connected to plan and apply document edits.",
            "speak_text": "My AI core is currently offline, sir.",
            "output_path": None,
        }
    src_path = target_file["path"]
    fname = target_file["filename"]
    ext = target_file["extension"].lower()

    # 1. Enforce Safety Manager Permission ("Ask first" before editing documents)
    safety = get_safety_manager()
    try:
        safety.authorize_sync(
            ActionRequest(
                action_type="edit_document",
                target=f"{fname} — Instruction: {command}",
                session_id=session_id,
            )
        )
    except SafetyViolationError as err:
        return {
            "success": False,
            "summary": f"🛑 **Edit Cancelled:** {err}",
            "speak_text": "Document edit cancelled per safety policy, sir.",
            "output_path": None,
        }

    # 2. Build safe output path inside JARVIS_Workspace
    workspace = get_jarvis_workspace()
    stem = Path(fname).stem
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_name = f"{stem}_edited_{stamp}{ext}"
    out_path = os.path.join(workspace, out_name)

    try:
        content_preview = target_file.get("content", "")
        if ext == ".docx":
            change_summary = _edit_docx(src_path, out_path, command, content_preview, gemini_brain)
        elif ext == ".xlsx":
            change_summary = _edit_excel(src_path, out_path, command, content_preview, gemini_brain)
        elif ext == ".pdf":
            change_summary = _edit_pdf(src_path, out_path, command, content_preview, gemini_brain)
        else:
            return {
                "success": False,
                "summary": f"❌ Unsupported file type `{ext}` for editing.",
                "speak_text": "That file format cannot be edited yet, sir.",
                "output_path": None,
            }
        return {
            "success": True,
            "output_path": out_path,
            "summary": (
                f"✅ **Document Edited Successfully**\n\n"
                f"📄 **Original:** `{fname}`\n"
                f"📝 **Changes:** {change_summary}\n"
                f"📂 **Saved Copy:** `{out_path}`\n\n"
                f"💡 *Say 'open {out_name}' to inspect it.*"
            ),
            "speak_text": f"I have edited {fname} according to your instructions and saved the updated copy, sir.",
        }
    except Exception as e:
        return {
            "success": False,
            "summary": f"❌ Failed to edit `{fname}`: {e}",
            "speak_text": "I encountered an error while editing the document, sir.",
            "output_path": None,
        }
