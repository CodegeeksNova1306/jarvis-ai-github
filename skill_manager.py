from __future__ import annotations

"""
J.A.R.V.I.S. — Skill Manager
Registers, persists, and dynamically executes skills for local LLMs (Qwen 3.5 2B) and Jarvis.
Features:
- Registry persistence in skills_registry.json
- Dynamic Python custom skills stored in custom_skills/ that survive restarts
- Permanent document editor skills: PDF, Word (docx), Excel (xlsx), PowerPoint (pptx)
- Ollama / OpenAI function-calling format export (get_ollama_tools)
"""

import importlib.util
import inspect
import json
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pypdf import PdfReader, PdfWriter
from docx import Document
import openpyxl
from pptx import Presentation


class SkillManager:
    def __init__(
        self,
        registry_path: str = "skills_registry.json",
        custom_skills_dir: str = "custom_skills",
    ):
        base_dir = Path(__file__).resolve().parent
        self.registry_path = Path(registry_path) if Path(registry_path).is_absolute() else base_dir / registry_path
        self.custom_skills_dir = Path(custom_skills_dir) if Path(custom_skills_dir).is_absolute() else base_dir / custom_skills_dir
        self.custom_skills_dir.mkdir(parents=True, exist_ok=True)

        self.handlers: Dict[str, Callable[..., Any]] = {}
        self.metadata: Dict[str, Dict[str, Any]] = {}

        self._load_registry()
        self._register_permanent_skills()
        self._load_persisted_custom_skills()

    # ---------------------------------------------------------
    # 1. Registry Persistence & Dynamic Add / Update
    # ---------------------------------------------------------
    def _load_registry(self) -> None:
        if self.registry_path.exists():
            try:
                self.metadata = json.loads(self.registry_path.read_text(encoding="utf-8"))
            except Exception:
                self.metadata = {}
        else:
            self.metadata = {}

    def _save_registry(self) -> None:
        self.registry_path.write_text(
            json.dumps(self.metadata, indent=2), encoding="utf-8"
        )

    def register_skill(
        self,
        name: str,
        description: str,
        func: Callable[..., Any],
        parameters_schema: Dict[str, Any],
        permanent: bool = False,
        source_code: Optional[str] = None,
    ) -> str:
        """Registers a new skill or updates an existing non-permanent skill."""
        if name in self.metadata and self.metadata[name].get("permanent") and not permanent:
            raise PermissionError(
                f"Skill '{name}' is a PERMANENT skill and cannot be overwritten."
            )

        self.handlers[name] = func
        self.metadata[name] = {
            "name": name,
            "description": description,
            "permanent": permanent,
            "parameters": parameters_schema,
            "code_file": None,
        }

        # Persist dynamic Python code to disk so custom skills survive restarts
        if not permanent and source_code:
            code_path = self.custom_skills_dir / f"{name}.py"
            code_path.write_text(source_code, encoding="utf-8")
            self.metadata[name]["code_file"] = str(code_path)

        self._save_registry()
        return f"Skill '{name}' registered successfully (permanent={permanent})."

    def add_or_update_dynamic_skill(
        self,
        name: str,
        description: str,
        python_code: str,
        parameters_schema: Dict[str, Any],
    ) -> str:
        """
        Allows Jarvis to create or update a custom Python skill at runtime.
        The python_code MUST define a function named `run(**kwargs)`.
        """
        if name in self.metadata and self.metadata[name].get("permanent"):
            return f"Blocked: '{name}' is a permanent system skill."

        code_path = self.custom_skills_dir / f"{name}.py"
        code_path.write_text(python_code, encoding="utf-8")

        func = self._import_run_function(name, code_path)
        return self.register_skill(
            name=name,
            description=description,
            func=func,
            parameters_schema=parameters_schema,
            permanent=False,
            source_code=python_code,
        )

    def _import_run_function(self, skill_name: str, file_path: Path) -> Callable[..., Any]:
        spec = importlib.util.spec_from_file_location(f"custom_{skill_name}", file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load module from {file_path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not hasattr(module, "run"):
            raise AttributeError(f"Skill '{skill_name}' must define a `run(...)` function.")
        return getattr(module, "run")

    def _load_persisted_custom_skills(self) -> None:
        for name, info in list(self.metadata.items()):
            if not info.get("permanent") and info.get("code_file"):
                path = Path(info["code_file"])
                if path.exists():
                    try:
                        self.handlers[name] = self._import_run_function(name, path)
                    except Exception as e:
                        print(f"[SkillManager] Failed to reload custom skill '{name}': {e}")

    def execute(self, name: str, **kwargs: Any) -> Any:
        if name not in self.handlers:
            return {"status": "error", "message": f"Unknown skill: '{name}'"}
        try:
            result = self.handlers[name](**kwargs)
            return {"status": "success", "result": result}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_ollama_tools(self) -> List[Dict[str, Any]]:
        """Exports all registered skills in Ollama / OpenAI tool-calling format."""
        tools = []
        for name, info in self.metadata.items():
            tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": info["description"],
                        "parameters": info["parameters"],
                    },
                }
            )
        return tools

    def list_skills(self) -> List[Dict[str, Any]]:
        """Returns a list of metadata for all registered skills."""
        return list(self.metadata.values())

    # ---------------------------------------------------------
    # 2. Permanent Document Editor Skills (PDF, Word, Excel, PPT)
    # ---------------------------------------------------------
    def _register_permanent_skills(self) -> None:
        # --- SKILL 1: PDF EDITOR ---
        self.register_skill(
            name="pdf_editor",
            description="Read text, merge PDFs, extract pages, or rotate pages in a PDF file.",
            func=self.skill_pdf_editor,
            permanent=True,
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["read", "merge", "extract_pages", "rotate"],
                    },
                    "file_path": {"type": "string", "description": "Primary input PDF path"},
                    "output_path": {"type": "string", "description": "Output PDF path"},
                    "extra_files": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Additional PDF paths for merging",
                    },
                    "pages": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "1-based page numbers to extract or rotate",
                    },
                    "angle": {"type": "integer", "description": "Rotation angle (90, 180, 270)"},
                },
                "required": ["action", "file_path"],
            },
        )

        # --- SKILL 2: WORD EDITOR ---
        self.register_skill(
            name="word_editor",
            description="Read, create, append headings/paragraphs/tables, or find-and-replace text in a .docx Word file.",
            func=self.skill_word_editor,
            permanent=True,
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["read", "create", "append_text", "replace_text", "add_table"],
                    },
                    "file_path": {"type": "string", "description": "Path to .docx file"},
                    "text": {"type": "string", "description": "Paragraph or heading text"},
                    "heading_level": {"type": "integer", "description": "0 for body text, 1-3 for headings"},
                    "find_text": {"type": "string", "description": "Text to search for"},
                    "replace_with": {"type": "string", "description": "Replacement text"},
                    "table_data": {
                        "type": "array",
                        "items": {"type": "array", "items": {"type": "string"}},
                        "description": "2D list of strings representing rows and columns",
                    },
                },
                "required": ["action", "file_path"],
            },
        )

        # --- SKILL 3: EXCEL EDITOR ---
        self.register_skill(
            name="excel_editor",
            description="Read cells/sheets, create workbooks, update cells/formulas, or append rows in an .xlsx Excel file.",
            func=self.skill_excel_editor,
            permanent=True,
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["read", "create", "update_cell", "append_row", "list_sheets"],
                    },
                    "file_path": {"type": "string", "description": "Path to .xlsx file"},
                    "sheet_name": {"type": "string", "description": "Target worksheet name"},
                    "cell": {"type": "string", "description": "Cell coordinate like 'B4'"},
                    "value": {"type": "string", "description": "Value or formula (e.g. '=SUM(B2:B10)')"},
                    "row_values": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of values to append as a new row",
                    },
                },
                "required": ["action", "file_path"],
            },
        )

        # --- SKILL 4: PPT EDITOR ---
        self.register_skill(
            name="ppt_editor",
            description="Read slides, create a presentation, add slides with bullets, or replace text in a .pptx PowerPoint file.",
            func=self.skill_ppt_editor,
            permanent=True,
            parameters_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["read", "create", "add_slide", "replace_text"],
                    },
                    "file_path": {"type": "string", "description": "Path to .pptx file"},
                    "title": {"type": "string", "description": "Slide title"},
                    "bullets": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of bullet points for the slide body",
                    },
                    "find_text": {"type": "string"},
                    "replace_with": {"type": "string"},
                },
                "required": ["action", "file_path"],
            },
        )

        # --- SKILL 5: CURRENCY CONVERTER ---
        self.register_skill(
            name="currency_converter",
            description="Converts USD amount to INR (Indian Rupees) using exchange rate.",
            func=self.skill_currency_converter,
            permanent=True,
            parameters_schema={
                "type": "object",
                "properties": {
                    "usd_amount": {"type": "number", "description": "USD amount to convert"},
                    "rate": {"type": "number", "description": "Exchange rate (default 84.5)"},
                },
                "required": ["usd_amount"],
            },
        )

    # ---------------------------------------------------------
    # Implementations of Permanent Skills
    # ---------------------------------------------------------
    @staticmethod
    def _resolve_file_path(path_str: str) -> str:
        if not path_str:
            path_str = "document"
        p = Path(path_str)
        if not p.is_absolute():
            try:
                from file_manager import get_jarvis_workspace
                ws = Path(get_jarvis_workspace())
                ws.mkdir(parents=True, exist_ok=True)
                return str(ws / p.name)
            except Exception:
                pass
        p.parent.mkdir(parents=True, exist_ok=True)
        return str(p)

    @staticmethod
    def skill_currency_converter(usd_amount: float = 0.0, rate: float = 84.5, **kwargs: Any) -> Any:
        try:
            amt = float(usd_amount or kwargs.get("amount") or kwargs.get("usd") or 0.0)
        except Exception:
            amt = 0.0
        try:
            rt = float(rate or kwargs.get("exchange_rate") or 84.5)
        except Exception:
            rt = 84.5
        inr = amt * rt
        return f"${amt:,.2f} USD = ₹{inr:,.2f} INR (Exchange rate: {rt})"

    @staticmethod
    def skill_pdf_editor(
        action: str,
        file_path: str,
        output_path: Optional[str] = None,
        extra_files: Optional[List[str]] = None,
        pages: Optional[List[int]] = None,
        angle: int = 90,
        **kwargs: Any,
    ) -> Any:
        file_path = SkillManager._resolve_file_path(file_path)
        out = SkillManager._resolve_file_path(output_path) if output_path else file_path

        if action == "read":
            reader = PdfReader(file_path)
            target_pages = pages if pages else list(range(1, len(reader.pages) + 1))
            extracted = {}
            for p in target_pages:
                if 1 <= p <= len(reader.pages):
                    extracted[f"page_{p}"] = reader.pages[p - 1].extract_text() or ""
            return {"total_pages": len(reader.pages), "content": extracted}

        writer = PdfWriter()

        if action == "merge":
            for pdf in [file_path] + (extra_files or []):
                resolved_pdf = SkillManager._resolve_file_path(pdf)
                reader = PdfReader(resolved_pdf)
                for page in reader.pages:
                    writer.add_page(page)
        elif action == "extract_pages":
            reader = PdfReader(file_path)
            for p in pages or []:
                if 1 <= p <= len(reader.pages):
                    writer.add_page(reader.pages[p - 1])
        elif action == "rotate":
            reader = PdfReader(file_path)
            rotate_set = set(pages or range(1, len(reader.pages) + 1))
            for idx, page in enumerate(reader.pages, start=1):
                if idx in rotate_set:
                    page.rotate(angle)
                writer.add_page(page)
        else:
            raise ValueError(f"Unsupported PDF action: {action}")

        with open(out, "wb") as f:
            writer.write(f)
        return f"PDF '{action}' completed -> {out}"

    @staticmethod
    def skill_word_editor(
        action: str,
        file_path: str,
        text: str = "",
        heading_level: int = 0,
        find_text: str = "",
        replace_with: str = "",
        table_data: Optional[List[List[str]]] = None,
        **kwargs: Any,
    ) -> Any:
        file_path = SkillManager._resolve_file_path(file_path)
        # Handle loose LLM argument aliases
        content = text or kwargs.get("heading") or kwargs.get("title") or kwargs.get("content") or kwargs.get("body") or ""
        h_level = heading_level
        if h_level == 0 and ("heading" in kwargs or "title" in kwargs):
            h_level = 1

        if action == "create":
            doc = Document()
            if content:
                if h_level > 0:
                    doc.add_heading(content, level=min(h_level, 9))
                else:
                    doc.add_paragraph(content)
            doc.save(file_path)
            return f"Created Word document -> {file_path}"

        doc = Document(file_path)

        if action == "read":
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            tables = [
                [[cell.text.strip() for cell in row.cells] for row in tbl.rows]
                for tbl in doc.tables
            ]
            return {"paragraphs": paragraphs, "tables": tables}

        elif action == "append_text":
            if h_level > 0:
                doc.add_heading(content, level=min(h_level, 9))
            else:
                doc.add_paragraph(content)

        elif action == "replace_text":
            ft = find_text or kwargs.get("find") or ""
            rw = replace_with or kwargs.get("replace") or ""
            for p in doc.paragraphs:
                if ft in p.text:
                    p.text = p.text.replace(ft, rw)
            for tbl in doc.tables:
                for row in tbl.rows:
                    for cell in row.cells:
                        if ft in cell.text:
                            cell.text = cell.text.replace(ft, rw)

        elif action == "add_table" and table_data:
            rows = len(table_data)
            cols = max(len(r) for r in table_data)
            table = doc.add_table(rows=rows, cols=cols)
            table.style = "Table Grid"
            for r_idx, row in enumerate(table_data):
                for c_idx, val in enumerate(row):
                    table.cell(r_idx, c_idx).text = str(val)
        else:
            raise ValueError(f"Unsupported Word action: {action}")

        doc.save(file_path)
        return f"Word '{action}' completed -> {file_path}"

    @staticmethod
    def skill_excel_editor(
        action: str,
        file_path: str,
        sheet_name: Optional[str] = None,
        cell: Optional[str] = None,
        value: Optional[Any] = None,
        row_values: Optional[List[Any]] = None,
        **kwargs: Any,
    ) -> Any:
        file_path = SkillManager._resolve_file_path(file_path)
        sheet = sheet_name or kwargs.get("sheet") or kwargs.get("sheet_title")
        coord = cell or kwargs.get("coordinate") or kwargs.get("cell_name")
        val = value if value is not None else kwargs.get("val")
        r_vals = row_values or kwargs.get("row") or kwargs.get("values")

        if action == "create":
            wb = openpyxl.Workbook()
            ws = wb.active
            if sheet:
                ws.title = sheet
            wb.save(file_path)
            return f"Created Excel workbook -> {file_path}"

        wb = openpyxl.load_workbook(file_path)

        if action == "list_sheets":
            return {"sheets": wb.sheetnames}

        ws = wb[sheet] if (sheet and sheet in wb.sheetnames) else wb.active

        if action == "read":
            rows = []
            for row in ws.iter_rows(values_only=True):
                rows.append(list(row))
            return {"sheet": ws.title, "rows": rows[:100]}

        elif action == "update_cell" and coord:
            parsed_val = val
            if isinstance(val, str) and not val.startswith("="):
                try:
                    parsed_val = float(val) if "." in val else int(val)
                except ValueError:
                    parsed_val = val
            ws[coord] = parsed_val

        elif action == "append_row" and r_vals:
            ws.append(r_vals)

        else:
            raise ValueError(f"Unsupported Excel action: {action}")

        wb.save(file_path)
        return f"Excel '{action}' completed on sheet '{ws.title}' -> {file_path}"

    @staticmethod
    def skill_ppt_editor(
        action: str,
        file_path: str,
        title: str = "",
        bullets: Optional[List[str]] = None,
        find_text: str = "",
        replace_with: str = "",
        **kwargs: Any,
    ) -> Any:
        file_path = SkillManager._resolve_file_path(file_path)
        s_title = title or kwargs.get("heading") or kwargs.get("text") or kwargs.get("name") or ""
        b_list = bullets or kwargs.get("bullet_points") or kwargs.get("points")
        if isinstance(b_list, str):
            b_list = [b.strip() for b in b_list.split("\n") if b.strip()]

        if action == "create":
            prs = Presentation()
            if s_title:
                slide_layout = prs.slide_layouts[0]  # Title Slide
                slide = prs.slides.add_slide(slide_layout)
                slide.shapes.title.text = s_title
                if b_list and len(slide.placeholders) > 1:
                    slide.placeholders[1].text = "\n".join(b_list)
            prs.save(file_path)
            return f"Created PowerPoint -> {file_path}"

        prs = Presentation(file_path)

        if action == "read":
            slides_out = []
            for idx, slide in enumerate(prs.slides, start=1):
                texts = [
                    shape.text.strip()
                    for shape in slide.shapes
                    if shape.has_text_frame and shape.text.strip()
                ]
                slides_out.append({"slide": idx, "text": texts})
            return {"total_slides": len(prs.slides), "slides": slides_out}

        elif action == "add_slide":
            layout = prs.slide_layouts[1]  # Title and Content
            slide = prs.slides.add_slide(layout)
            if slide.shapes.title:
                slide.shapes.title.text = s_title
            if b_list and len(slide.placeholders) > 1:
                tf = slide.placeholders[1].text_frame
                tf.clear()
                for idx, bullet in enumerate(b_list):
                    p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
                    p.text = bullet

        elif action == "replace_text":
            ft = find_text or kwargs.get("find") or ""
            rw = replace_with or kwargs.get("replace") or ""
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for p in shape.text_frame.paragraphs:
                            for run in p.runs:
                                if ft in run.text:
                                    run.text = run.text.replace(ft, rw)
        else:
            raise ValueError(f"Unsupported PPT action: {action}")

        prs.save(file_path)
        return f"PowerPoint '{action}' completed -> {file_path}"


# Global singleton instance
_skill_manager_instance: Optional[SkillManager] = None


def get_skill_manager() -> SkillManager:
    """Provides application-wide access to the SkillManager singleton."""
    global _skill_manager_instance
    if _skill_manager_instance is None:
        _skill_manager_instance = SkillManager()
    return _skill_manager_instance
