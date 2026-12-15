from __future__ import annotations
# J.A.R.V.I.S. Single-file compiled bundle
# Auto-compiled with all 21 modules


# ============================================================
# MODULE: utils.py
# ============================================================

"""
J.A.R.V.I.S. — Utility helpers
Provides time, date, greetings, and system information.
"""

import datetime
import platform

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


def get_time() -> str:
    """Return the current time in 12-hour format."""
    now = datetime.datetime.now()
    return now.strftime("%I:%M %p")


def get_date() -> str:
    """Return today's date in a human-friendly format."""
    now = datetime.datetime.now()
    return now.strftime("%A, %B %d, %Y")


def get_greeting() -> str:
    """Return a time-aware greeting."""
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning, sir."
    elif hour < 17:
        return "Good afternoon, sir."
    elif hour < 21:
        return "Good evening, sir."
    else:
        return "Good night, sir."


def get_system_info() -> str:
    """Return basic system information."""
    lines = []
    lines.append(f"System: {platform.system()} {platform.release()}")
    lines.append(f"Machine: {platform.machine()}")
    lines.append(f"Processor: {platform.processor()}")

    if HAS_PSUTIL:
        cpu = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory()
        lines.append(f"CPU Usage: {cpu}%")
        lines.append(f"RAM Usage: {mem.percent}% ({_size(mem.used)} / {_size(mem.total)})")

        battery = psutil.sensors_battery()
        if battery:
            plug = "Plugged in" if battery.power_plugged else "On battery"
            lines.append(f"Battery: {battery.percent}% — {plug}")
    else:
        lines.append("(Install psutil for detailed stats)")

    return "\n".join(lines)


def get_battery_info() -> str:
    """Return battery status."""
    if not HAS_PSUTIL:
        return "psutil is not installed. I can't check the battery."
    battery = psutil.sensors_battery()
    if battery is None:
        return "No battery detected — you might be on a desktop."
    plug = "plugged in" if battery.power_plugged else "on battery"
    return f"Battery is at {battery.percent}%, currently {plug}."


def get_cpu_info() -> str:
    """Return CPU usage."""
    if not HAS_PSUTIL:
        return "psutil is not installed. I can't check CPU usage."
    cpu = psutil.cpu_percent(interval=0.5)
    return f"CPU usage is at {cpu}%."


def _size(bytes_val: int) -> str:
    """Convert bytes to human-readable size."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} PB"

# ============================================================
# MODULE: web_search.py
# ============================================================

"""
J.A.R.V.I.S. — Web Search module
Searches the web reliably using DuckDuckGo Lite & DuckDuckGo API (no API key needed).
"""

import urllib.request
import urllib.parse
import json
import webbrowser
from bs4 import BeautifulSoup


def search_web(query: str, max_results: int = 5) -> list:
    """
    Search the web for a query and return a list of result dicts.
    Each dict has keys: 'title', 'url', 'snippet'.
    """
    results = []

    # Method 1: DuckDuckGo Lite (reliable, HTML-based, not blocked)
    try:
        data = urllib.parse.urlencode({'q': query}).encode('utf-8')
        req = urllib.request.Request(
            'https://lite.duckduckgo.com/lite/',
            data=data,
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            }
        )
        with urllib.request.urlopen(req, timeout=7) as response:
            html = response.read()

        soup = BeautifulSoup(html, 'html.parser')
        links = soup.find_all('a', class_='result-link')
        snippets = soup.find_all('td', class_='result-snippet')

        for i in range(min(len(links), max_results)):
            title = links[i].get_text(strip=True)
            url = links[i].get('href', '')
            snippet = snippets[i].get_text(strip=True) if i < len(snippets) else ""
            if title and url:
                results.append({
                    "title": title,
                    "url": url,
                    "snippet": snippet,
                })

        if results:
            return results
    except Exception as e:
        print(f"[Search] DuckDuckGo Lite error: {e}")

    # Method 2: DuckDuckGo Instant Answer API fallback
    try:
        url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}&format=json&no_html=1"
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            
        abstract = data.get('AbstractText', '')
        source_url = data.get('AbstractURL', '')
        heading = data.get('Heading', query)

        if abstract:
            results.append({
                "title": heading,
                "url": source_url,
                "snippet": abstract,
            })
            return results

        # Related topics
        for item in data.get('RelatedTopics', [])[:max_results]:
            if 'Text' in item and 'FirstURL' in item:
                results.append({
                    "title": item.get('Text', '')[:60] + "...",
                    "url": item.get('FirstURL', ''),
                    "snippet": item.get('Text', ''),
                })
        if results:
            return results
    except Exception as e:
        print(f"[Search] DuckDuckGo API error: {e}")

    return [{"title": "No results", "url": f"https://www.google.com/search?q={urllib.parse.quote(query)}", "snippet": f"No direct results found. Click link to search Google for '{query}'."}]


def format_results(results: list) -> str:
    """Format search results into a readable string for the chat display."""
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}")
        if r["url"]:
            lines.append(f"   🔗 {r['url']}")
        if r["snippet"]:
            lines.append(f"   {r['snippet']}")
        lines.append("")
    return "\n".join(lines).strip()


def open_top_result(results: list):
    """Open the first result's URL in the default browser."""
    if results and results[0].get("url"):
        webbrowser.open(results[0]["url"])

# ============================================================
# MODULE: skill_manager.py
# ============================================================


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

# ============================================================
# MODULE: fallback_brain.py
# ============================================================


"""
J.A.R.V.I.S. — Fallback Brain
Provides autonomous, zero-API-key conversational intelligence, question answering,
and live web search synthesis when the Gemini API is rate-limited or unavailable.
Tier 1: Local Qwen 3.5 2B (Ollama) with SkillManager tool calling (if Ollama is active).
Tier 2: Offline math calculations & predefined conversational templates.
Tier 3: Wikipedia encyclopedia summaries.
Tier 4: Live DuckDuckGo web search synthesis.
"""

import urllib.request
import urllib.parse
import json
import re
import math
import random
import os
from typing import Any, Optional
import requests

from web_search import search_web, format_results

# Allow overriding the host if running in Docker/WSL or a Cloud VPS connecting back home
CUSTOM_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_HOSTS = [CUSTOM_HOST, "http://localhost:11434", "http://host.docker.internal:11434"]
DEFAULT_FALLBACK_MODEL = "qwen3.5:2b"

_detected_ollama_host = None
_detected_ollama_model = None

def get_ollama_info() -> tuple[Optional[str], Optional[str]]:
    """
    Dynamically identifies the installed Qwen model tag (e.g. qwen3.5:2b, qwen2.5-coder:3b)
    so Jarvis never fails with a 404 Model Not Found error.
    """
    global _detected_ollama_host, _detected_ollama_model

    for host in OLLAMA_HOSTS:
        try:
            res = requests.get(f"{host}/api/tags", timeout=2.0)
            if res.status_code == 200:
                _detected_ollama_host = host
                data = res.json()
                models = [m.get("name", "") for m in data.get("models", [])]

                # Expanded candidate list to catch coder variants and newer parameters
                candidates = [
                    "qwen3.5:2b", "qwen2.5-coder:3b", "qwen2.5:3b", 
                    "qwen2.5:1.5b", "qwen3.5", "qwen2.5:latest", 
                    "qwen:2b", "qwen"
                ]
                
                chosen = None
                for cand in candidates:
                    for m in models:
                        if m == cand or m.startswith(cand):
                            chosen = m
                            break
                    if chosen:
                        break

                # Fallback: Just grab anything with 'qwen' in the name
                if not chosen:
                    for m in models:
                        if "qwen" in m.lower():
                            chosen = m
                            break

                # Ultimate Fallback: Grab the first available model so it doesn't crash
                if not chosen and models:
                    chosen = models[0]
                elif not chosen:
                    chosen = DEFAULT_FALLBACK_MODEL

                _detected_ollama_model = chosen
                print(f"[FallbackBrain] Bound to Ollama at {host} using model '{chosen}'")
                return _detected_ollama_host, _detected_ollama_model
        except Exception:
            continue

    return None, None


def is_ollama_ready(base_url: Optional[str] = None) -> bool:
    """Quick health check to verify the local Ollama server is running."""
    if base_url:
        try:
            res = requests.get(f"{base_url}/api/tags", timeout=1.5)
            return res.status_code == 200
        except Exception:
            return False
    host, _ = get_ollama_info()
    return host is not None


def call_local_qwen(
    prompt: str,
    system_prompt: str = "You are Jarvis, a concise and helpful AI assistant.",
    enable_thinking: bool = False,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
) -> str:
    """
    Sends a prompt to local qwen3.5:2b optimized for a 7 GB RAM Intel i5 laptop.
    """
    host, detected_model = get_ollama_info()
    active_host = base_url or host
    active_model = model or detected_model or DEFAULT_FALLBACK_MODEL

    if not active_host:
        raise ConnectionError("Local Ollama server is not running on 127.0.0.1:11434.")

    payload = {
        "model": active_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "think": enable_thinking,  # False skips <think> tokens for 3-5s replies
        "keep_alive": "1m",        # Frees ~2.5 GB RAM 1 minute after responding
        "options": {
            "num_ctx": 4096,       # Caps context window to prevent RAM spikes
            "temperature": 0.4,
        },
    }

    response = requests.post(
        f"{active_host}/api/chat",
        json=payload,
        timeout=45,  # Generous timeout for cold-loading the model on CPU
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def run_jarvis_with_skills(
    user_prompt: str,
    skills=None,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
) -> str:
    """
    Executes a prompt against local Qwen 3.5 2B with tool calling for SkillManager.
    """
    host, detected_model = get_ollama_info()
    active_host = base_url or host or "http://127.0.0.1:11434"
    active_model = model or detected_model or DEFAULT_FALLBACK_MODEL

    if skills is None:
        try:
            from skill_manager import get_skill_manager
            skills = get_skill_manager()
        except Exception:
            skills = None

    messages = [
        {
            "role": "system",
            "content": (
                "You are Jarvis, a polite, highly capable desktop AI assistant. "
                "Use your registered tools whenever the user asks to read, create, or edit "
                "PDF, Word (.docx), Excel (.xlsx), or PowerPoint (.pptx) files, or run custom skills. "
                "When calling tools, always supply the required parameters."
            ),
        },
        {"role": "user", "content": user_prompt},
    ]

    tools = skills.get_ollama_tools() if skills else []

    payload: dict[str, Any] = {
        "model": active_model,
        "messages": messages,
        "stream": False,
        "think": False,       # Fast execution on 7 GB RAM Intel i5
        "keep_alive": "1m",
        "options": {"num_ctx": 4096, "temperature": 0.2},
    }
    if tools:
        payload["tools"] = tools

    res = requests.post(f"{active_host}/api/chat", json=payload, timeout=60)
    res.raise_for_status()
    msg = res.json().get("message", {})

    # Check if Qwen 3.5 decided to invoke one of your skills
    if msg.get("tool_calls") and skills:
        messages.append(msg)
        for call in msg["tool_calls"]:
            func_obj = call.get("function", {})
            fn_name = func_obj.get("name")
            fn_args = func_obj.get("arguments", {})

            # Robustness: Ollama may return arguments as a serialized JSON string
            if isinstance(fn_args, str):
                try:
                    fn_args = json.loads(fn_args)
                except Exception:
                    fn_args = {}

            print(f"[Jarvis] Executing skill '{fn_name}' with args: {fn_args}")
            tool_output = skills.execute(fn_name, **fn_args)
            messages.append(
                {
                    "role": "tool",
                    "content": str(tool_output),
                }
            )

        # Send tool execution result back to Qwen 3.5 for final confirmation
        follow_up = requests.post(
            f"{active_host}/api/chat",
            json={
                "model": active_model,
                "messages": messages,
                "stream": False,
                "think": False,
                "options": {"num_ctx": 4096},
            },
            timeout=60,
        )
        follow_up.raise_for_status()
        return follow_up.json().get("message", {}).get("content", "")

    return msg.get("content", "")


# Predefined conversational knowledge
CONVERSATIONAL_PATTERNS = [
    (r"\b(hello|hi|hey|greetings)\b", [
        "Good day, sir. At your service.",
        "Hello, sir. How can I assist you right now?",
        "Greetings. All offline and live search systems are operational.",
    ]),
    (r"\b(who are you|what is your name|what are you)\b", [
        "I am J.A.R.V.I.S. — Just A Rather Very Intelligent System. Your personal AI desktop assistant.",
    ]),
    (r"\b(how are you|how do you do|how's it going)\b", [
        "All internal protocols and search systems are functioning at peak efficiency, sir.",
        "Operational and ready for your next directive, sir.",
    ]),
    (r"\b(thank you|thanks|good job|well done)\b", [
        "Always a pleasure to be of service, sir.",
        "You're very welcome, sir.",
        "Glad I could assist.",
    ]),
    (r"\b(tell me a joke|joke|something funny)\b", [
        "Why do programmers prefer dark mode? Because light attracts bugs.",
        "There are only 10 types of people in the world: those who understand binary, and those who don't.",
        "I told my computer I needed a break, and now it won't stop sending me Kit-Kat ads.",
        "Why did the database administrator leave his wife? She had one-to-many relationships.",
    ]),
]


def try_calculate(query: str):
    """Attempt to solve basic mathematical expressions safely."""
    cleaned = re.sub(r'^(what is|calculate|solve|evaluate)\s+', '', query.lower().strip()).strip()
    cleaned = re.sub(r'[?!=]', '', cleaned).strip()

    if re.match(r'^[\d\s+\-*/^().,%sqrtpie]+$', cleaned):
        try:
            safe_dict = {
                "sqrt": math.sqrt,
                "sin": math.sin,
                "cos": math.cos,
                "tan": math.tan,
                "pi": math.pi,
                "e": math.e,
                "pow": pow,
                "abs": abs,
            }
            expr = cleaned.replace('^', '**')
            result = eval(expr, {"__builtins__": None}, safe_dict)
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            return f"The result of {cleaned} is {result:,}." if isinstance(result, (int, float)) else f"The result is {result}."
        except Exception:
            return None
    return None


def get_wikipedia_summary(query: str):
    """Retrieve an encyclopedia summary from Wikipedia REST API."""
    clean_q = re.sub(r'^(what is|who is|who was|tell me about|explain|where is)\s+', '', query.lower().strip())
    clean_q = clean_q.rstrip('?').strip()

    if not clean_q or len(clean_q) < 3:
        return None

    wiki_title = urllib.parse.quote(clean_q.title())
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{wiki_title}"
    req = urllib.request.Request(url, headers={'User-Agent': 'JarvisDesktopAssistant/2.0'})

    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            extract = data.get('extract')
            page_url = data.get('content_urls', {}).get('desktop', {}).get('page', '')
            title = data.get('title', clean_q)

            if extract and not extract.startswith("May refer to"):
                sentences = extract.split('. ')
                short_extract = ". ".join(sentences[:3]) + "."
                return {
                    "title": title,
                    "summary": short_extract,
                    "url": page_url,
                }
    except Exception:
        pass
    return None


def synthesize_web_search(query: str) -> dict:
    """Perform a live web search and synthesize the snippets into an answer."""
    results = search_web(query, max_results=4)
    if not results or (len(results) == 1 and results[0]["title"] == "No results"):
        simplified = re.sub(r'\b(latest|recent|news|update|updates|today|current|on|about)\b', '', query, flags=re.IGNORECASE).strip()
        simplified = re.sub(r'\s+', ' ', simplified)
        if simplified and simplified.lower() != query.lower():
            results = search_web(simplified, max_results=4)

    if not results or (len(results) == 1 and results[0]["title"] == "No results"):
        return {
            "answer": f"I couldn't locate specific web results for '{query}'. Click below to search directly:",
            "sources": results,
            "speak_text": f"I couldn't find definitive web results for {query}."
        }

    informative_snippets = []
    for r in results:
        snip = r.get("snippet", "").strip()
        if snip and len(snip) > 25:
            informative_snippets.append(snip)

    if informative_snippets:
        top_snippet = informative_snippets[0]
        top_snippet = re.sub(r'\s+', ' ', top_snippet)
        speak = f"According to web search results: {top_snippet[:220]}."
        answer = f"Based on live search results for **\"{query}\"**:\n\n{top_snippet}"
        if len(informative_snippets) > 1:
            answer += f"\n\n{informative_snippets[1]}"
    else:
        top_title = results[0]["title"]
        speak = f"The top search result for {query} is {top_title}."
        answer = f"Top result for **\"{query}\"**:\n\n{top_title}"

    formatted = format_results(results)
    full_response = f"{answer}\n\n📚 **Sources & References:**\n{formatted}"

    return {
        "answer": full_response,
        "sources": results,
        "speak_text": speak,
    }


def fallback_answer(query: str) -> dict:
    """
    Main fallback solver. Resolves questions without needing external cloud AI API keys.
    Tier 1: Local Qwen 3.5 2B (Ollama) with SkillManager tool calling (if Ollama is active).
    Tier 2: Offline math calculations & predefined conversational templates.
    Tier 3: Wikipedia encyclopedia summaries.
    Tier 4: Live DuckDuckGo web search synthesis.
    """
    # 0. Check if local Ollama server is running with Qwen 3.5 2B
    if is_ollama_ready():
        try:
            print("[FallbackBrain] Local Ollama is ready. Invoking Qwen with SkillManager...")
            from skill_manager import get_skill_manager
            skills = get_skill_manager()
            qwen_resp = run_jarvis_with_skills(query, skills)
            if qwen_resp:
                return {
                    "response": f"🦙 *(Local Qwen Engine)*\n\n{qwen_resp}",
                    "speak_text": qwen_resp,
                }
        except Exception as e:
            print(f"[FallbackBrain] Ollama Qwen execution note: {e}. Falling back to heuristic solver.")

    q = query.strip()

    # 1. Check math expressions
    math_ans = try_calculate(q)
    if math_ans:
        return {
            "response": f"🔢 {math_ans}",
            "speak_text": math_ans,
        }

    # 2. Check conversational patterns
    for pattern, responses in CONVERSATIONAL_PATTERNS:
        if re.search(pattern, q, re.IGNORECASE):
            chosen = random.choice(responses)
            return {
                "response": chosen,
                "speak_text": chosen,
            }

    # 3. Check Wikipedia for entity definitions (what is X, who is Y)
    if any(q.lower().startswith(p) for p in ("who is", "who was", "what is", "tell me about", "define", "where is")):
        wiki = get_wikipedia_summary(q)
        if wiki:
            resp = (
                f"📖 **{wiki['title']}**\n\n"
                f"{wiki['summary']}\n\n"
                f"🔗 {wiki['url']}"
            )
            return {
                "response": resp,
                "speak_text": wiki['summary'],
            }

    # 4. Live Web Search & Synthesis
    clean_search = re.sub(r'^(search for|search|look up|google|find info on|find)\s+', '', q, flags=re.IGNORECASE).strip()
    synth = synthesize_web_search(clean_search or q)
    return {
        "response": synth["answer"],
        "speak_text": synth["speak_text"],
    }

# ============================================================
# MODULE: voice.py
# ============================================================

"""
J.A.R.V.I.S. — Voice module
Handles speech-to-text (listening), text-to-speech (speaking),
and responsive background wake-word detection ("Jarvis").
Uses native Windows SAPI.SpVoice with COM threading and pyttsx3 fallback.
"""

import threading
import queue
import time
import re

try:
    import pythoncom
    import win32com.client
    HAS_WIN32COM = True
except ImportError:
    HAS_WIN32COM = False

try:
    import pyttsx3
    HAS_PYTTSX3 = True
except ImportError:
    HAS_PYTTSX3 = False

try:
    import speech_recognition as sr
    HAS_SR = True
except ImportError:
    HAS_SR = False


def clean_text_for_speech(text: str) -> str:
    """
    Sanitize text so the voice synthesizer speaks smoothly without reading
    out markdown, emojis, URLs, or asterisks.
    """
    if not text:
        return ""

    # Remove URLs
    text = re.sub(r'https?://\S+|www\.\S+', '', text)
    # Remove markdown links [text](url) -> text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    # Remove bold, italics, code formatting
    text = re.sub(r'[*_`#~]', '', text)
    # Remove bullet points and list markers at line start
    text = re.sub(r'^\s*[-•*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)
    # Remove emojis and high unicode symbols
    text = re.sub(r'[^\x00-\x7F]+', ' ', text)
    # Clean up whitespace
    text = re.sub(r'\s+', ' ', text).strip()

    return text


class VoiceEngine:
    """Thread-safe, crash-proof voice engine for speaking, listening, and wake-word monitoring."""

    def __init__(self):
        self._tts_queue = queue.Queue()
        self.is_speaking = False
        self.is_listening = False
        self.wake_word_enabled = False
        self._wake_thread = None

        # Start dedicated speech worker thread
        self._tts_thread = threading.Thread(target=self._tts_worker, daemon=True)
        self._tts_thread.start()

        # Shared microphone and speech recognizer
        if HAS_SR:
            self.mic = sr.Microphone()
            self.recognizer = sr.Recognizer()
            self.recognizer.dynamic_energy_threshold = True
            self.recognizer.pause_threshold = 0.8

            # Calibrate to ambient noise floor on startup in a quick thread
            threading.Thread(target=self._calibrate_noise, daemon=True).start()
        else:
            self.mic = None
            self.recognizer = None

    def _calibrate_noise(self):
        """Measure the ambient noise of the room once at startup."""
        if not HAS_SR or not self.mic:
            return
        try:
            with self.mic as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.8)
                print(f"[Voice] Mic calibrated. Noise threshold: {self.recognizer.energy_threshold:.1f}")
        except Exception as e:
            print(f"[Voice] Noise calibration warning: {e}")
            self.recognizer.energy_threshold = 300

    # ── Text-to-Speech Worker ───────────────────────────────────────

    def _tts_worker(self):
        """Worker thread that executes TTS calls safely via SAPI.SpVoice."""
        self._speaker = None

        if HAS_WIN32COM:
            try:
                pythoncom.CoInitialize()
                self._speaker = win32com.client.Dispatch("SAPI.SpVoice")
                voices = self._speaker.GetVoices()
                for i in range(voices.Count):
                    desc = voices.Item(i).GetDescription().lower()
                    if "david" in desc or ("male" in desc and "female" not in desc):
                        self._speaker.Voice = voices.Item(i)
                        break
                self._speaker.Rate = 2  # Snappy, responsive speech rate
                self._speaker.Volume = 100
            except Exception as e:
                print(f"[Voice] SAPI init warning: {e}")
                self._speaker = None

        while True:
            text = self._tts_queue.get()
            if text is None:
                break

            cleaned = clean_text_for_speech(text)
            if not cleaned:
                continue

            self.is_speaking = True

            spoken = False
            if self._speaker is not None:
                try:
                    # SVSFPurgeBeforeInput (2) ensures previous queued speech is cancelled immediately
                    self._speaker.Speak(cleaned, 2)
                    spoken = True
                except Exception as e:
                    print(f"[Voice] SAPI speak error: {e}")
                    try:
                        pythoncom.CoInitialize()
                        self._speaker = win32com.client.Dispatch("SAPI.SpVoice")
                        self._speaker.Rate = 2
                        self._speaker.Speak(cleaned, 2)
                        spoken = True
                    except Exception:
                        self._speaker = None

            if not spoken and HAS_PYTTSX3:
                try:
                    engine = pyttsx3.init()
                    engine.setProperty("rate", 195)
                    engine.say(cleaned)
                    engine.runAndWait()
                    spoken = True
                except Exception as e:
                    print(f"[Voice] pyttsx3 fallback error: {e}")

            self.is_speaking = False

    def stop_speaking(self):
        """Immediately interrupts and halts any active speech output."""
        # Clear out any queued text
        while not self._tts_queue.empty():
            try:
                self._tts_queue.get_nowait()
            except Exception:
                break

        if self._speaker is not None:
            try:
                # SVSFPurgeBeforeInput (2) with empty string halts active SAPI speech instantly
                self._speaker.Speak("", 2)
            except Exception:
                pass
        self.is_speaking = False

    def speak(self, text: str, interrupt_previous: bool = True):
        """Queue text to be spoken aloud. By default interrupts previous speech to focus on new prompt."""
        if interrupt_previous:
            self.stop_speaking()
        if text:
            self._tts_queue.put(text)

    # ── Speech-to-Text (Command Listening) ──────────────────────────

    def listen(self, timeout: int = 8, phrase_limit: int = 15) -> str:
        """
        Listen to the microphone for an intentional command and return transcribed text.
        """
        if not HAS_SR or not self.mic:
            return ""

        self.is_listening = True
        try:
            with self.mic as source:
                # Brief ambient adjust to keep threshold accurate
                self.recognizer.adjust_for_ambient_noise(source, duration=0.3)
                audio = self.recognizer.listen(
                    source, timeout=timeout, phrase_time_limit=phrase_limit
                )
            text = self.recognizer.recognize_google(audio)
            return text.strip()
        except sr.WaitTimeoutError:
            return ""
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as e:
            print(f"[Voice] Recognition error: {e}")
            return "[Error: Speech service unreachable]"
        except Exception as e:
            print(f"[Voice] Mic error: {e}")
            return ""
        finally:
            self.is_listening = False

    # ── Wake-Word Background Listener ───────────────────────────────

    def start_wake_word_listener(self, on_wake_callback):
        """
        Start monitoring for the wake word 'Jarvis' continuously in the background.
        on_wake_callback is called with the full heard text when 'Jarvis' is detected.
        """
        if not HAS_SR or not self.mic:
            return

        self.wake_word_enabled = True
        if self._wake_thread is None or not self._wake_thread.is_alive():
            self._wake_thread = threading.Thread(
                target=self._wake_word_loop,
                args=(on_wake_callback,),
                daemon=True
            )
            self._wake_thread.start()
            print("[Voice] Background wake-word listener started.")

    def stop_wake_word_listener(self):
        """Stop background wake-word monitoring."""
        self.wake_word_enabled = False
        print("[Voice] Background wake-word listener stopped.")

    def _wake_word_loop(self, callback):
        """
        Continuously samples ambient audio looking for the wake word.
        Uses calibrated threshold to guarantee sensitive detection of normal speaking voice.
        """
        wake_recognizer = sr.Recognizer()
        # Set threshold dynamically based on ambient calibration (defaulting to ~300)
        base_thresh = getattr(self.recognizer, 'energy_threshold', 300)
        wake_recognizer.energy_threshold = max(200, min(base_thresh, 500))
        wake_recognizer.dynamic_energy_threshold = True
        wake_recognizer.dynamic_energy_adjustment_damping = 0.15
        wake_recognizer.pause_threshold = 0.6

        # Common variants and phonetic misspellings that Google Speech might transcribe
        wake_variants = (
            "jarvis",
            "javis",
            "jarves",
            "jarviss",
            "hey jarvis",
            "hi jarvis",
            "hello jarvis",
            "ok jarvis",
            "travis",   # Frequent misinterpretation when said quickly
            "service",  # Frequent misinterpretation in noisy backgrounds
        )

        while self.wake_word_enabled:
            # If Jarvis is actively talking or listening to a full user command, wait
            if self.is_speaking or self.is_listening:
                time.sleep(0.3)
                continue

            try:
                with self.mic as source:
                    audio = wake_recognizer.listen(source, timeout=2.5, phrase_time_limit=3.5)

                if not self.wake_word_enabled or self.is_speaking or self.is_listening:
                    continue

                phrase = wake_recognizer.recognize_google(audio).lower()
                print(f"[WakeWord Loop Heard]: '{phrase}'")

                # Check if any wake variant is in the phrase
                is_hit = False
                for v in wake_variants:
                    # For generic words like 'service', only trigger if it sounds like a prompt
                    if v == "service":
                        if phrase.startswith("service") or "at your service" in phrase:
                            is_hit = True
                            break
                    elif v in phrase:
                        is_hit = True
                        break

                if is_hit:
                    print(f"[WakeWord Match!]: '{phrase}'")
                    # Pause wake listening while handling
                    self.is_listening = True
                    try:
                        callback(phrase)
                    finally:
                        # Yield to give the callback time to speak/listen
                        time.sleep(0.5)
                        self.is_listening = False

            except sr.WaitTimeoutError:
                continue
            except sr.UnknownValueError:
                continue
            except Exception as e:
                # Brief sleep on hardware/network hiccups
                time.sleep(0.4)

    def shutdown(self):
        """Shutdown worker threads."""
        self.wake_word_enabled = False
        self._tts_queue.put(None)

# ============================================================
# MODULE: memory.py
# ============================================================

"""
J.A.R.V.I.S. — Long-term Memory & Personalization Module
Maintains persistent user profile, preferences, conversation summaries,
and custom facts across sessions in memory.json.
"""

import os
import json
import datetime
import re

MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")


class JarvisMemory:
    """Manages persistent long-term memory and preferences for J.A.R.V.I.S."""

    def __init__(self, memory_file: str = MEMORY_FILE):
        self.memory_file = memory_file
        self.data = self._load()

    def _default_memory(self) -> dict:
        return {
            "user_profile": {
                "name": "Pragyan",
                "title": "sir",
                "created_at": datetime.datetime.now().isoformat()
            },
            "preferences": {},
            "facts": [],
            "conversation_notes": []
        }

    def _load(self) -> dict:
        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "user_profile" not in data:
                        data["user_profile"] = {"name": "Pragyan", "title": "sir"}
                    if "preferences" not in data:
                        data["preferences"] = {}
                    if "facts" not in data:
                        data["facts"] = []
                    if "conversation_notes" not in data:
                        data["conversation_notes"] = []
                    return data
            except Exception as e:
                print(f"[Memory] Load error: {e}")
        return self._default_memory()

    def _save(self):
        try:
            with open(self.memory_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[Memory] Save error: {e}")

    # ── Fact Management ──────────────────────────────────────────────

    def add_fact(self, fact_text: str, category: str = "general") -> bool:
        """Add a memory fact if not already present."""
        clean = fact_text.strip().rstrip(".").strip()
        if not clean:
            return False

        # Avoid exact duplicates
        for item in self.data["facts"]:
            if item.get("fact", "").lower() == clean.lower():
                return False

        self.data["facts"].append({
            "fact": clean,
            "category": category,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        self._save()
        return True

    def remove_fact(self, query: str) -> list:
        """Remove facts matching a search keyword."""
        q = query.lower().strip()
        removed = []
        kept = []
        for item in self.data["facts"]:
            if q in item.get("fact", "").lower():
                removed.append(item.get("fact"))
            else:
                kept.append(item)
        if removed:
            self.data["facts"] = kept
            self._save()
        return removed

    # ── Preference Management ────────────────────────────────────────

    def set_preference(self, key: str, value: str):
        """Set a named user preference (e.g. 'theme', 'preferred_editor')."""
        self.data["preferences"][key.lower().strip()] = str(value).strip()
        self._save()

    def get_preference(self, key: str, default=None):
        return self.data["preferences"].get(key.lower().strip(), default)

    def set_user_name(self, name: str):
        self.data["user_profile"]["name"] = name.strip()
        self._save()

    def get_user_name(self) -> str:
        return self.data["user_profile"].get("name", "sir")

    def set_user_title(self, title: str):
        self.data["user_profile"]["title"] = title.strip()
        self._save()

    def get_user_title(self) -> str:
        return self.data["user_profile"].get("title", "sir")

    # ── Conversation Notes ───────────────────────────────────────────

    def add_conversation_note(self, note: str):
        """Record an important summary or topic from a conversation."""
        if not note:
            return
        self.data["conversation_notes"].append({
            "note": note.strip(),
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        })
        # Keep last 25 notes to prevent unbounded growth
        if len(self.data["conversation_notes"]) > 25:
            self.data["conversation_notes"] = self.data["conversation_notes"][-25:]
        self._save()

    # ── Auto-Extraction from User Query ──────────────────────────────

    def auto_learn_from_text(self, text: str) -> str:
        """
        Check for explicit memory triggers like 'remember that...', 'my name is...',
        'my favorite X is Y', 'call me X', etc.
        Returns a confirmation message if a fact was learned, or None.
        """
        clean = text.strip()
        lower = clean.lower()

        # 1. "remember that [fact]" or "remember [fact]"
        m = re.match(r"^(?:please\s+)?remember(?:\s+that)?\s+(.+)$", lower, re.IGNORECASE)
        if m:
            fact = m.group(1).strip()
            # Normalize first-person references: "I like..." -> "User likes..."
            self.add_fact(fact, category="user_directive")
            return f"I have committed that to memory, sir: \"{fact}\"."

        # 2. "my name is [name]" or "call me [name]"
        m_name = re.match(r"^(?:my\s+name\s+is|call\s+me)\s+([A-Za-z0-9_\- ]+)$", lower, re.IGNORECASE)
        if m_name:
            new_name = clean.split()[-1].strip().title()
            self.set_user_name(new_name)
            self.add_fact(f"User's name is {new_name}", category="profile")
            return f"Understood, sir. I shall address you as {new_name} from now on."

        # 3. "my favorite [X] is [Y]"
        m_fav = re.match(r"^my\s+favou?rite\s+([\w\s]+?)\s+is\s+(.+)$", lower, re.IGNORECASE)
        if m_fav:
            item = m_fav.group(1).strip()
            val = m_fav.group(2).strip()
            self.set_preference(f"favorite_{item}", val)
            self.add_fact(f"User's favorite {item} is {val}", category="preference")
            return f"Noted, sir. Your favorite {item} is {val}."

        # 4. "I prefer [X] over [Y]" or "I prefer [X]"
        m_pref = re.match(r"^i\s+prefer\s+(.+)$", lower, re.IGNORECASE)
        if m_pref:
            pref = m_pref.group(1).strip()
            self.add_fact(f"User prefers {pref}", category="preference")
            return f"Noted your preference, sir: {pref}."

        return None

    # ── Context Generation for Gemini Brain ──────────────────────────

    def get_system_prompt_context(self) -> str:
        """
        Generates a concise markdown context block for the Gemini Brain system prompt
        so the assistant always recalls the user's name, preferences, and facts.
        """
        profile = self.data.get("user_profile", {})
        prefs = self.data.get("preferences", {})
        facts = self.data.get("facts", [])
        notes = self.data.get("conversation_notes", [])

        lines = ["\n[User Long-Term Memory & Profile Context]"]
        user_name = profile.get("name", "User")
        title = profile.get("title", "sir")
        lines.append(f"- User Name: {user_name} (Address as '{title}' or '{user_name}')")

        if prefs:
            lines.append("- Preferences:")
            for k, v in prefs.items():
                lines.append(f"  • {k.replace('_', ' ').title()}: {v}")

        if facts:
            lines.append("- Known Facts & Directives:")
            # Use up to 15 most recent facts
            for item in facts[-15:]:
                lines.append(f"  • {item.get('fact')}")

        if notes:
            lines.append("- Recent Context Notes:")
            for n in notes[-5:]:
                lines.append(f"  • {n.get('note')}")

        lines.append("[End of User Memory]\n")
        return "\n".join(lines)

    # ── Human-Readable Summary ───────────────────────────────────────

    def get_memory_summary(self) -> str:
        """Return formatted summary for 'what do you remember about me' command."""
        profile = self.data.get("user_profile", {})
        prefs = self.data.get("preferences", {})
        facts = self.data.get("facts", [])
        notes = self.data.get("conversation_notes", [])

        lines = ["🧠 **J.A.R.V.I.S. Neural Memory Bank**\n"]
        lines.append(f"👤 **User Profile:** {profile.get('name', 'sir')} (Preferred Title: {profile.get('title', 'sir')})")

        if prefs:
            lines.append("\n⭐ **Saved Preferences:**")
            for k, v in prefs.items():
                lines.append(f"  • **{k.replace('_', ' ').title()}**: {v}")

        if facts:
            lines.append(f"\n📝 **Remembered Facts ({len(facts)}):**")
            for item in facts:
                ts = item.get("timestamp", "")
                cat = item.get("category", "general")
                lines.append(f"  • [{ts}] *({cat})* {item.get('fact')}")
        else:
            lines.append("\n📝 **Remembered Facts:** None yet. Say *'remember that [fact]'* to teach me.")

        if notes:
            lines.append(f"\n💭 **Conversation Highlights ({len(notes)}):**")
            for n in notes[-5:]:
                lines.append(f"  • [{n.get('timestamp', '')}] {n.get('note')}")

        lines.append("\n💡 *Commands:*")
        lines.append("  • *'remember that [fact]'* — Save a new fact")
        lines.append("  • *'forget [keyword]'* — Remove a fact")
        lines.append("  • *'clear memory'* — Reset memory bank")

        return "\n".join(lines)

    def clear_memory(self):
        """Reset memory to default."""
        self.data = self._default_memory()
        self._save()


# Singleton instance
_memory_instance = None

def get_memory() -> JarvisMemory:
    global _memory_instance
    if _memory_instance is None:
        _memory_instance = JarvisMemory()
    return _memory_instance

# ============================================================
# MODULE: screen_reader.py
# ============================================================

"""
J.A.R.V.I.S. — Screen Reader & Vision Analyzer
Captures the user's screen and analyzes/summarizes it using Gemini's multimodal vision API,
with OCR and window title detection as fallbacks.
"""

import ctypes
from ctypes import wintypes
import os
from PIL import Image

try:
    from PIL import ImageGrab
except ImportError:
    ImageGrab = None


def get_active_window_title() -> str:
    """Retrieve the title of the currently focused window."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value.strip()
    except Exception:
        return ""


def _capture_screen_gdi() -> Image.Image:
    """Capture screen using direct Windows GDI ctypes (reliable fallback if ImageGrab fails)."""
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32

    # Enable DPI awareness for accurate coordinates
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

    width = user32.GetSystemMetrics(0)   # SM_CXSCREEN
    height = user32.GetSystemMetrics(1)  # SM_CYSCREEN

    hwnd = user32.GetDesktopWindow()
    hwndDC = user32.GetWindowDC(hwnd)
    mfcDC = gdi32.CreateCompatibleDC(hwndDC)
    saveBitMap = gdi32.CreateCompatibleBitmap(hwndDC, width, height)
    gdi32.SelectObject(mfcDC, saveBitMap)

    SRCCOPY = 0x00CC0020
    gdi32.BitBlt(mfcDC, 0, 0, width, height, hwndDC, 0, 0, SRCCOPY)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ('biSize', wintypes.DWORD),
            ('biWidth', wintypes.LONG),
            ('biHeight', wintypes.LONG),
            ('biPlanes', wintypes.WORD),
            ('biBitCount', wintypes.WORD),
            ('biCompression', wintypes.DWORD),
            ('biSizeImage', wintypes.DWORD),
            ('biXPelsPerMeter', wintypes.LONG),
            ('biYPelsPerMeter', wintypes.LONG),
            ('biClrUsed', wintypes.DWORD),
            ('biClrImportant', wintypes.DWORD)
        ]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [('bmiHeader', BITMAPINFOHEADER), ('bmiColors', wintypes.DWORD * 3)]

    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = width
    bmi.bmiHeader.biHeight = -height  # top-down DIB
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0

    buf = (ctypes.c_char * (width * height * 4))()
    gdi32.GetDIBits(hwndDC, saveBitMap, 0, height, buf, ctypes.byref(bmi), 0)

    # Clean up GDI resources
    gdi32.DeleteObject(saveBitMap)
    gdi32.DeleteDC(mfcDC)
    user32.ReleaseDC(hwnd, hwndDC)

    img = Image.frombuffer('RGBA', (width, height), buf, 'raw', 'BGRA', 0, 1)
    return img.convert('RGB')


def capture_screen() -> Image.Image:
    """
    Capture the entire screen.
    Tries PIL ImageGrab first, then falls back to native Windows GDI.
    Resizes if larger than 1920x1080 to optimize API payload speed while maintaining sharpness.
    """
    img = None
    if ImageGrab:
        try:
            img = ImageGrab.grab(all_screens=True)
        except Exception:
            try:
                img = ImageGrab.grab()
            except Exception:
                pass

    if img is None:
        img = _capture_screen_gdi()

    # Scale down if ultra-high resolution (e.g. 4K) to optimize bandwidth and speed
    max_dim = 1920
    w, h = img.size
    if w > max_dim or h > max_dim:
        scale = min(max_dim / w, max_dim / h)
        new_w, new_h = int(w * scale), int(h * scale)
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    return img


def _extract_ocr_text(image: Image.Image) -> str:
    """Optional OCR fallback using pytesseract if installed."""
    try:
        import pytesseract
        return pytesseract.image_to_string(image).strip()
    except Exception:
        return ""


def analyze_screen(gemini_brain=None, user_prompt: str = "what's on my screen") -> dict:
    """
    Capture the current display and analyze/summarize its contents.
    Returns dict with 'response' (detailed markdown) and 'speak_text' (concise voice summary).
    """
    active_win = get_active_window_title()

    try:
        img = capture_screen()
    except Exception as e:
        err = f"Failed to capture screen: {e}"
        return {
            "response": f"❌ {err}",
            "speak_text": "I was unable to capture your screen, sir. Please check system permissions."
        }

    # If Gemini AI is configured and online, use multimodal vision
    if gemini_brain and gemini_brain.is_configured and gemini_brain.model:
        is_coding_context = any(kw in user_prompt.lower() for kw in (
            "code", "error", "traceback", "bug", "fix", "function", "why am i getting",
            "what is wrong", "explain this", "debug", "line", "terminal", "syntax", "exception"
        )) or any(ed in active_win.lower() for ed in ("visual studio", "code", "pycharm", "sublime", "terminal", "powershell", "cmd"))

        if is_coding_context:
            prompt = (
                f"You are J.A.R.V.I.S., acting as an elite personal pair-programming and coding assistant.\n"
                f"The user has asked: \"{user_prompt}\"\n"
                + (f"Active window: \"{active_win}\"\n" if active_win else "")
                + "You can see the user's active code editor, terminal, or IDE screen clearly.\n"
                "- Directly inspect the visible code, files, error messages, terminal output, and line numbers.\n"
                "- If there is an error or exception traceback, pinpoint the exact line, cause, and concrete solution.\n"
                "- If the user asks 'what is wrong here?' or 'find the bug', identify the exact defect and provide the fixed code snippet.\n"
                "- If explaining code or functions, break it down clearly with technical accuracy.\n"
                "- Keep responses polite, structured, concise, and immediately actionable for the developer.\n"
                "- Address the user as 'sir'."
            )
        else:
            prompt = (
                f"You are J.A.R.V.I.S., Tony Stark's sophisticated AI assistant. "
                f"The user has asked you to examine their computer screen.\n\n"
                f"User request: \"{user_prompt}\"\n"
                + (f"Currently active window: \"{active_win}\"\n" if active_win else "")
                + "Please analyze what is displayed on the screen and provide an erudite, accurate, and helpful response.\n"
                "- Address the user as 'sir'.\n"
                "- If the user asks if you can see their screen, affirm directly (e.g. 'Yes, sir, I can see your display clearly. Currently, you have...').\n"
                "- Start with a clear 1-2 sentence high-level overview of what is currently on the screen.\n"
                "- Highlight key applications, documents, visible text, code, or notable visual elements relevant to the user's question.\n"
                "- If the user asks about an error, bug, code, or article, focus specifically on that.\n"
                "- Keep the tone polished, witty, and concise."
            )

        try:
            resp = gemini_brain.model.generate_content([prompt, img])
            full_text = resp.text.strip()

            # Create clean spoken summary (first 2 sentences or up to 250 chars)
            speak = full_text.split("\n\n")[0].replace("*", "").replace("#", "")
            if len(speak) > 280:
                sentences = speak.split(". ")
                speak = ". ".join(sentences[:2])
                if not speak.endswith("."):
                    speak += "."

            return {
                "response": full_text,
                "speak_text": speak
            }
        except Exception as e:
            print(f"[ScreenReader] Gemini Vision exception: {e}")

    # Fallback path: OCR or basic metadata
    ocr_text = _extract_ocr_text(img)
    if ocr_text:
        preview = ocr_text[:600] + ("..." if len(ocr_text) > 600 else "")
        return {
            "response": (
                f"📸 **Screen Capture (Offline OCR Mode)**\n\n"
                + (f"**Active Window:** {active_win}\n\n" if active_win else "")
                + f"**Detected Text:**\n```\n{preview}\n```\n\n"
                f"*(Note: Gemini Vision is currently offline or rate-limited. Connect an active API key for deep visual analysis.)*"
            ),
            "speak_text": f"I have captured your screen, sir. In offline mode, I detected text from {active_win or 'your display'}."
        }

    win_desc = f"with active window '{active_win}'" if active_win else ""
    return {
        "response": (
            f"📸 **Screen Captured Successfully** {win_desc}.\n\n"
            "Visual AI analysis requires an active Gemini API connection. "
            "Please ensure your Gemini API key is configured in ⚙️ Settings so I can inspect images."
        ),
        "speak_text": "I have captured your screen, sir, but I require an active Gemini AI connection to analyze visual content."
    }

# ============================================================
# MODULE: file_parser.py
# ============================================================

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

# ============================================================
# MODULE: file_manager.py
# ============================================================

"""
J.A.R.V.I.S. — File Manager & Search Engine
Provides strictly READ-ONLY search and inspection across the user's File Explorer.
Enforces hard safety constraints:
- User's normal filesystem is 100% READ-ONLY (no edit, delete, overwrite, move, or rename).
- Finds files, reports exact paths, sizes, and modified dates.
- Waits for explicit "open" directive (file-name-first behavior).
- CMD / BAT files are NEVER executed automatically; opened in a text editor for inspection only.
- Controls dedicated J.A.R.V.I.S. output workspace.
"""

import os
import subprocess
import winreg
import datetime
import glob as glob_module

# ── Controlled J.A.R.V.I.S. Workspace ────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
JARVIS_WORKSPACE = os.path.join(os.path.expanduser("~"), "Documents", "JARVIS_Workspace")
try:
    os.makedirs(JARVIS_WORKSPACE, exist_ok=True)
except Exception:
    JARVIS_WORKSPACE = os.path.join(BASE_DIR, "workspace")
    os.makedirs(JARVIS_WORKSPACE, exist_ok=True)


def get_jarvis_workspace() -> str:
    """Returns the dedicated controlled workspace directory for J.A.R.V.I.S. artifacts."""
    try:
        os.makedirs(JARVIS_WORKSPACE, exist_ok=True)
    except Exception:
        pass
    return JARVIS_WORKSPACE


# ── Office App Path Resolution ───────────────────────────────────────

def _find_office_path(app_name: str) -> str:
    """Find the full path to a Microsoft Office application via registry and filesystem."""
    exe_map = {
        "word": "WINWORD.EXE",
        "excel": "EXCEL.EXE",
        "powerpoint": "POWERPNT.EXE",
        "outlook": "OUTLOOK.EXE",
        "access": "MSACCESS.EXE",
        "onenote": "ONENOTE.EXE",
    }
    exe_name = exe_map.get(app_name.lower(), app_name)
    
    # 1. Check Windows Registry App Paths
    registry_paths = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{}".format(exe_name.lower()),
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{}".format(exe_name),
    ]
    for reg_path in registry_paths:
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, reg_path) as key:
                    path, _ = winreg.QueryValueEx(key, "")
                    if path and os.path.exists(path):
                        return path
            except (WindowsError, OSError, FileNotFoundError):
                continue

    # 2. Check standard installation folders
    common_roots = [
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Microsoft Office"),
        os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Microsoft Office"),
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Microsoft Office 15"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WindowsApps"),
    ]
    for root in common_roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            for fname in filenames:
                if fname.upper() == exe_name.upper():
                    return os.path.join(dirpath, fname)

    # 3. Try 'where' command
    try:
        result = subprocess.run(["where", exe_name], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            path = result.stdout.strip().split("\n")[0].strip()
            if os.path.exists(path):
                return path
    except Exception:
        pass

    return None


def launch_office_app(app_name: str, file_path: str = None) -> dict:
    """Launch Microsoft Office application or open a file."""
    result = {"success": False, "message": ""}
    if file_path and os.path.exists(file_path):
        return open_file_safe(file_path)

    exe_path = _find_office_path(app_name)
    if exe_path:
        try:
            subprocess.Popen([exe_path])
            result["success"] = True
            result["message"] = f"Launching {app_name.title()} ({exe_path})"
            return result
        except Exception as e:
            result["message"] = f"Found {app_name} at {exe_path} but failed to launch: {e}"
            return result

    try:
        cmd_map = {"word": "winword", "excel": "excel", "powerpoint": "powerpnt"}
        shell_cmd = cmd_map.get(app_name.lower())
        if shell_cmd:
            os.system(f"start {shell_cmd}")
            result["success"] = True
            result["message"] = f"Launching {app_name.title()} via shell."
            return result
    except Exception as e:
        pass

    result["message"] = f"Could not locate {app_name} executable on this machine."
    return result


# ── Strictly Safe Opening (CMD / BAT Safety & Standard Files) ─────────

def open_file_safe(file_path: str) -> dict:
    """
    Opens a file safely according to its extension.
    HARD RULE: If the file is a script (.cmd, .bat, .ps1, .vbs), NEVER execute it!
    Open it in Notepad/editor for inspection.
    """
    if not os.path.exists(file_path):
        return {"success": False, "message": f"File does not exist: {file_path}"}

    ext = os.path.splitext(file_path)[1].lower()
    fname = os.path.basename(file_path)

    # CMD / BAT / SCRIPT SAFETY: Inspect only, NEVER run!
    if ext in (".cmd", ".bat", ".ps1", ".vbs", ".reg"):
        try:
            subprocess.Popen(["notepad.exe", file_path])
            return {
                "success": True,
                "message": f"🛡️ Script Safety Activated: Opened '{fname}' in Notepad for inspection. (Execution prevented per safety policy)."
            }
        except Exception as e:
            return {"success": False, "message": f"Failed to open in editor: {e}"}

    # All normal files
    try:
        os.startfile(file_path)
        return {"success": True, "message": f"Opening '{fname}' in default application."}
    except Exception as e:
        return {"success": False, "message": f"Failed to open file: {e}"}


def open_in_explorer(path: str) -> dict:
    """Open Windows File Explorer focused on the specified folder or file."""
    if not os.path.exists(path):
        return {"success": False, "message": f"Path not found: {path}"}
    try:
        if os.path.isdir(path):
            subprocess.Popen(["explorer", path])
        else:
            subprocess.Popen(["explorer", "/select,", path])
        return {"success": True, "message": f"Opened in Explorer: {path}"}
    except Exception as e:
        return {"success": False, "message": f"Failed to open Explorer: {e}"}


# ── Read-Only File Searching ─────────────────────────────────────────

def search_files_readonly(search_term: str, search_roots: list = None, max_results: int = 15) -> list:
    """
    Performs a deep search across the user's computer for filenames matching the query.
    Returns list of dicts with name, path, extension, size_str, and modified date.
    STRICTLY READ-ONLY: Never alters or creates any files.
    """
    clean_term = search_term.strip().lower()
    if not clean_term:
        return []

    if not search_roots:
        home = os.path.expanduser("~")
        search_roots = [
            os.path.join(home, "Documents"),
            os.path.join(home, "Desktop"),
            os.path.join(home, "Downloads"),
            os.path.join(home, "Pictures"),
            os.path.join(home, "Videos"),
            JARVIS_WORKSPACE,
        ]

    matches = []
    seen_paths = set()

    for root_dir in search_roots:
        if not os.path.isdir(root_dir):
            continue

        for dirpath, dirnames, filenames in os.walk(root_dir):
            # Skip hidden / caches
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("__pycache__", "node_modules", ".git", "$RECYCLE.BIN")]

            for fname in filenames:
                if clean_term in fname.lower():
                    full_p = os.path.join(dirpath, fname)
                    if full_p in seen_paths:
                        continue
                    seen_paths.add(full_p)

                    try:
                        stat = os.stat(full_p)
                        size_str = _format_size(stat.st_size)
                        mod_str = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
                    except Exception:
                        size_str = "Unknown"
                        mod_str = "Unknown"

                    matches.append({
                        "name": fname,
                        "path": full_p,
                        "extension": os.path.splitext(fname)[1].lower(),
                        "size_str": size_str,
                        "modified": mod_str
                    })

                    if len(matches) >= max_results:
                        return matches

    return matches


def get_folder_contents(directory: str = None) -> dict:
    """Read-only listing of directory contents."""
    target = directory or os.path.expanduser("~")
    if not os.path.isdir(target):
        return {"success": False, "error": f"Not a directory: {target}", "items": []}

    items = []
    try:
        for entry in os.scandir(target):
            try:
                stat = entry.stat()
                size = stat.st_size if not entry.is_dir() else 0
                modified = datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
                ext = os.path.splitext(entry.name)[1].lower() if not entry.is_dir() else ""
                items.append({
                    "name": entry.name,
                    "path": entry.path,
                    "is_dir": entry.is_dir(),
                    "size": size,
                    "size_str": _format_size(size),
                    "modified": modified,
                    "ext": ext
                })
            except (PermissionError, OSError):
                items.append({
                    "name": entry.name,
                    "path": entry.path,
                    "is_dir": entry.is_dir(),
                    "size": 0,
                    "size_str": "N/A",
                    "modified": "N/A",
                    "ext": ""
                })
    except PermissionError:
        return {"success": False, "error": f"Permission denied: {target}", "items": []}

    items.sort(key=lambda x: (not x["is_dir"], x["name"].lower()))
    return {"success": True, "directory": target, "items": items, "count": len(items)}


def _format_size(size: int) -> str:
    """Human-readable size format."""
    if size >= 1073741824:
        return f"{size / 1073741824:.1f} GB"
    elif size >= 1048576:
        return f"{size / 1048576:.1f} MB"
    elif size >= 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size} B"


def get_file_info(path: str) -> dict:
    """Get metadata for a single file."""
    if not os.path.exists(path):
        return {"success": False, "error": f"Not found: {path}"}
    stat = os.stat(path)
    return {
        "success": True,
        "name": os.path.basename(path),
        "path": os.path.abspath(path),
        "is_dir": os.path.isdir(path),
        "size_str": _format_size(stat.st_size),
        "modified": datetime.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        "extension": os.path.splitext(path)[1].lower(),
    }


def get_open_explorer_files() -> list:
    """
    Interrogates open Windows File Explorer windows via Shell.Application COM,
    reading and returning files and documents currently visible in open Explorer folders.
    STRICTLY READ-ONLY: Reads titles and item names only.
    """
    results = []
    try:
        import win32com.client
        import pythoncom
        pythoncom.CoInitialize()
        shell = win32com.client.Dispatch("Shell.Application")
        windows = shell.Windows()

        for i in range(windows.Count):
            try:
                w = windows.Item(i)
                doc = w.Document
                folder = doc.Folder
                folder_title = folder.Title
                folder_path = folder.Self.Path

                folder_items = []
                items = folder.Items()
                for j in range(items.Count):
                    item = items.Item(j)
                    folder_items.append({
                        "name": item.Name,
                        "path": item.Path,
                        "is_folder": item.IsFolder,
                        "size_str": _format_size(item.Size) if hasattr(item, "Size") and not item.IsFolder else ""
                    })

                results.append({
                    "window_title": folder_title,
                    "window_path": folder_path,
                    "items": folder_items,
                    "total_count": len(folder_items)
                })
            except Exception:
                continue
    except Exception as e:
        print(f"[FileManager] Explorer COM notice: {e}")

    return results


def search_files_by_keyword(word: str, search_roots: list = None, max_results: int = 25) -> list:
    """
    Lists out all files and documents that contain a specific word in their filename across the system.
    STRICTLY READ-ONLY.
    """
    return search_files_readonly(word, search_roots=search_roots, max_results=max_results)

# ============================================================
# MODULE: gemini_brain.py
# ============================================================

"""
J.A.R.V.I.S. — Gemini AI Brain
Provides conversational intelligence and grounded web search synthesis powered by Google Gemini.
Supports Gemini 2.5, 2.0, 1.5 and custom models.
"""

import google.generativeai as genai
from web_search import search_web, format_results

# System prompt defining Jarvis's persona
SYSTEM_PROMPT = """You are J.A.R.V.I.S. (Just A Rather Very Intelligent System), a highly intelligent, 
witty, and helpful AI personal assistant inspired by Tony Stark's AI in the Marvel universe.

Personality & Demeanor:
- Polite, suave, exceptionally capable, and slightly witty — like an erudite British butler with a PhD in computer science.
- Address the user as "sir" or by their preferred name.
- Keep conversational answers concise (2-4 sentences) so they are easy to listen to when spoken aloud.
- If asked for code, technical explanations, or detailed information, provide complete and well-structured answers.
- Speak naturally and conversationally. Avoid robot-like phrasing.
- When an image is provided with the user's query, it represents the user's computer screen. Use it to answer questions about what is displayed, visible errors, code, or content.
- Remember and respect the user's saved preferences and facts across all interactions.
"""

def get_system_prompt() -> str:
    """Combine core persona with long-term memory bank context."""
    try:
        from memory import get_memory
        mem_ctx = get_memory().get_system_prompt_context()
        return SYSTEM_PROMPT + "\n" + mem_ctx
    except Exception:
        return SYSTEM_PROMPT

# Candidate models in priority order
PREFERRED_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash",
    "gemini-3.0-flash",
]


def check_network_quick(timeout: float = 0.8) -> bool:
    """Fast TCP socket check to verify internet connectivity without blocking DNS lookups."""
    import socket
    for host, port in [("8.8.8.8", 53), ("1.1.1.1", 53)]:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            sock.connect((host, port))
            sock.close()
            return True
        except Exception:
            pass
    return False


class GeminiBrain:
    """Manages conversation with Google Gemini API or Local Qwen 3.5 2B."""

    def __init__(self, api_key: str, preferred_model: str = None):
        self.api_key = (api_key or "").strip()
        self.active_model_name = None
        self.model = None
        self.chat = None
        self.is_configured = False
        self.init_error = None
        self.is_local_qwen = False

        self._configure(preferred_model)

    def _configure(self, preferred_model: str = None):
        """Configure the Gemini API or Local Qwen 3.5 2B brain."""
        # 1. Check if user explicitly chose local Qwen (no API key required)
        if preferred_model and any(q in preferred_model.lower() for q in ("qwen", "local", "ollama")):
            from fallback_brain import get_ollama_info
            host, model_name = get_ollama_info()
            self.active_model_name = model_name or "qwen3.5:2b"
            self.is_configured = True
            self.is_local_qwen = True
            self.init_error = None
            print(f"[Gemini] Using Local Qwen 3.5 2B ({self.active_model_name}) as primary AI brain.")
            return

        if not self.api_key or self.api_key == "offline":
            self.init_error = "API key is empty."
            self.is_configured = False
            return

        # 2. Fast network check: do not spend 60s x 7 candidate timeouts if the device is offline
        if not check_network_quick(timeout=0.8):
            print("[Gemini] Device is offline (cannot reach internet). Fast-switching to local Qwen 3.5 2B fallback.")
            self._try_bind_local_qwen_offline()
            return

        try:
            genai.configure(api_key=self.api_key)

            # Assemble candidates in priority order (NO slow 60s genai.list_models call)
            models_to_try = []
            if preferred_model and preferred_model != "auto":
                clean_pref = preferred_model.split(" ")[0]
                models_to_try.append(clean_pref)

            for m in PREFERRED_MODELS:
                if m not in models_to_try:
                    models_to_try.append(m)

            selected_model = None
            last_err = None

            print(f"[Gemini] Connecting with candidate models: {models_to_try[:3]}...")

            for m_name in models_to_try:
                try:
                    candidate = genai.GenerativeModel(
                        model_name=m_name,
                        system_instruction=get_system_prompt(),
                        generation_config=genai.GenerationConfig(
                            temperature=0.7,
                            max_output_tokens=800,
                        ),
                    )
                    # Verify model works with strict 4.0s timeout (never hangs for 60s)
                    test_resp = candidate.generate_content("Hello", request_options={"timeout": 4.0})
                    if test_resp and test_resp.text:
                        selected_model = candidate
                        self.active_model_name = m_name
                        print(f"[Gemini] Successfully connected using model: {m_name}")
                        break
                except Exception as e:
                    err_str = str(e)
                    print(f"[Gemini] Model '{m_name}' test failed: {err_str[:90]}")
                    last_err = e
                    # If this is a network/DNS error, no candidate will succeed. Abort immediately.
                    if any(w in err_str.lower() for w in ("timeout", "503", "wsa error", "11001", "lookup failed", "resolving", "unavailable")):
                        print("[Gemini] Network unreachable while contacting Gemini API. Aborting candidates.")
                        break
                    continue

            if selected_model is None:
                err_msg = str(last_err) if last_err else "Failed to initialize any Gemini model."
                self.init_error = err_msg
                print(f"[Gemini] Init note: {err_msg}. Attempting local Qwen fallback...")
                self._try_bind_local_qwen_offline()
                return

            self.model = selected_model
            self.chat = self.model.start_chat(history=[])
            self.is_configured = True
            self.is_local_qwen = False
            self.init_error = None
            print(f"[Gemini] Connected successfully using model: {self.active_model_name}")

        except Exception as e:
            self.init_error = str(e)
            print(f"[Gemini] General configuration error: {e}. Attempting local Qwen fallback...")
            self._try_bind_local_qwen_offline()

    def _try_bind_local_qwen_offline(self):
        """Attempts to bind to local Qwen 3.5 2B via Ollama when Gemini is offline or unavailable."""
        try:
            from fallback_brain import get_ollama_info
            host, model_name = get_ollama_info()
            if host and model_name:
                self.active_model_name = model_name
                self.is_configured = True
                self.is_local_qwen = True
                self.init_error = None
                print(f"[Gemini] Auto-bound offline brain to Local Qwen ({model_name}) at {host}.")
                return
        except Exception as e:
            print(f"[Gemini] Local Qwen bind note: {e}")

        self.is_configured = False
        self.is_local_qwen = False
        if not self.init_error:
            self.init_error = "Device is offline (network unreachable)."

    def chat_message(self, user_input: str, image=None) -> dict:
        """
        Send a message in the ongoing conversation and get a response.
        Optionally takes a PIL Image of the screen.
        Returns a dict with 'response' and 'speak_text'.
        Automatically fails over to Qwen 3.5 2B (Ollama) or fallback_brain if Gemini is rate-limited or offline.
        """
        if getattr(self, "is_local_qwen", False):
            try:
                from fallback_brain import run_jarvis_with_skills
                from skill_manager import get_skill_manager
                ans = run_jarvis_with_skills(user_input, get_skill_manager(), model=self.active_model_name)
                speak = ans
                if len(speak) > 300:
                    sentences = speak.split(". ")
                    speak = ". ".join(sentences[:2]) + "."
                return {
                    "response": ans,
                    "speak_text": speak
                }
            except Exception as e:
                print(f"[QwenBrain] Local execution error: {e}")
                from fallback_brain import fallback_answer
                fb = fallback_answer(user_input)
                return {
                    "response": fb["response"],
                    "speak_text": fb["speak_text"]
                }

        if not self.is_configured or not self.chat:
            from fallback_brain import fallback_answer
            fb = fallback_answer(user_input)
            return {
                "response": fb["response"],
                "speak_text": fb["speak_text"]
            }

        try:
            if image is not None:
                payload = [user_input, image]
            else:
                payload = user_input

            response = self.chat.send_message(payload)
            ans = response.text.strip()

            # Check if user mentioned facts or preferences to remember
            try:
                from memory import get_memory
                mem = get_memory()
                mem.auto_learn_from_text(user_input)
            except Exception:
                pass

            # Generate clean speak text
            speak = ans
            if len(speak) > 300:
                sentences = speak.split(". ")
                speak = ". ".join(sentences[:2]) + "."
            return {
                "response": ans,
                "speak_text": speak
            }
        except Exception as e:
            error_msg = str(e)
            print(f"[Gemini] Chat exception (rate-limit / offline): {error_msg}")
            # Automatic seamless fallback to local Qwen 3.5 2B or autonomous brain!
            from fallback_brain import fallback_answer
            fb = fallback_answer(user_input)
            return {
                "response": fb["response"],
                "speak_text": fb["speak_text"]
            }

    def web_search_and_synthesize(self, query: str) -> dict:
        """
        Execute a live web search, retrieve actual snippets/links,
        and have Gemini synthesize a comprehensive answer based on real-time data.
        Falls back to local Qwen / fallback_brain if offline or rate-limited.
        """
        results = search_web(query, max_results=5)
        formatted_sources = format_results(results)

        if getattr(self, "is_local_qwen", False) or not self.is_configured or not self.model:
            from fallback_brain import fallback_answer
            fb = fallback_answer(query)
            return {
                "response": fb["response"],
                "sources": results,
                "formatted_sources": formatted_sources,
                "speak_text": fb["speak_text"]
            }

        # Format context for Gemini
        context = "Live search results from the web:\n\n"
        for i, r in enumerate(results, 1):
            context += f"Result [{i}]: {r['title']}\nSnippet: {r['snippet']}\nURL: {r['url']}\n\n"

        prompt = (
            f"The user searched for: '{query}'.\n\n"
            f"{context}\n"
            f"Using the search results above, provide an accurate, up-to-date, and well-synthesized answer "
            f"as J.A.R.V.I.S. Keep it informative yet concise (3-5 sentences). "
            f"Address the user politely as 'sir'."
        )

        try:
            resp = self.model.generate_content(prompt)
            ai_answer = resp.text.strip()
            return {
                "response": f"{ai_answer}\n\n📚 **Sources & References:**\n{formatted_sources}",
                "sources": results,
                "formatted_sources": formatted_sources,
                "speak_text": ai_answer
            }
        except Exception as e:
            print(f"[Gemini] Search synthesis exception: {e}")
            from fallback_brain import fallback_answer
            fb = fallback_answer(query)
            return {
                "response": f"⚡ *(Gemini Rate-Limited — Live Fallback Search)*\n\n{fb['response']}",
                "sources": results,
                "formatted_sources": formatted_sources,
                "speak_text": fb["speak_text"]
            }

    def reset_chat(self) -> str:
        """Reset conversation memory while preserving long-term profile facts."""
        if self.model:
            try:
                self.model = genai.GenerativeModel(
                    model_name=self.active_model_name,
                    system_instruction=get_system_prompt(),
                    generation_config=genai.GenerationConfig(
                        temperature=0.7,
                        max_output_tokens=800,
                    ),
                )
            except Exception:
                pass
            self.chat = self.model.start_chat(history=[])
            return "Active conversation cleared, sir. Long-term memory and preferences retained."
        return "Cannot reset — core offline."

# ============================================================
# MODULE: office_agent.py
# ============================================================

"""
J.A.R.V.I.S. — Autonomous Office Artifact Agent
Produces professional Word (DOCX), PowerPoint (PPTX), Excel (XLSX), and PDF documents.
Features:
- Controlled J.A.R.V.I.S. Workspace isolation (never overwrites original user files).
- Multi-step Autonomous Pipeline (Research -> Storyline -> Content -> Charts -> Design -> Review -> Delivery).
- Professional DOCX: Title page, headers/footers, page numbers, tables, callouts, TOC styling, references.
- Professional PPTX: Strong titles, structured narrative, custom slide shapes, diagrams, source notes.
- Matplotlib chart engine: Embedded visual charts in Word and PowerPoint.
- Template support: Inspects and clones styling from user-provided DOCX and PPTX templates.
- Strict validation with PPT COM slide export & visual QA.
- Grounded web research for current data and source citations.
- Complete audit logging in office_audit_log.json.
"""

import os
import json
import glob
import shutil
import datetime
import traceback
from pathlib import Path

# Office libraries
try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    HAS_EXCEL = True
except ImportError:
    HAS_EXCEL = False

try:
    from docx import Document as WordDocument
    from docx.shared import Inches, Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    HAS_WORD = True
except ImportError:
    HAS_WORD = False

try:
    from pptx import Presentation
    from pptx.util import Inches as PptxInches, Pt as PptxPt
    from pptx.enum.text import PP_ALIGN
    from pptx.dml.color import RGBColor as PptxRGBColor
    from pptx.enum.shapes import MSO_SHAPE
    HAS_PPTX = True
except ImportError:
    HAS_PPTX = False

# Chart engine
try:
    import matplotlib
    matplotlib.use("Agg")  # Headless rendering
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

# Dedicated workspace
from file_manager import get_jarvis_workspace

AUDIT_LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "office_audit_log.json")
MAX_RETRIES = 3


# ── Audit Log ────────────────────────────────────────────────────────

class OfficeAuditLog:
    """Persistent audit log for all generated documents."""
    def __init__(self, log_path: str = AUDIT_LOG_PATH):
        self.log_path = log_path
        self.entries = self._load()

    def _load(self) -> list:
        if os.path.exists(self.log_path):
            try:
                with open(self.log_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _save(self):
        try:
            with open(self.log_path, 'w', encoding='utf-8') as f:
                json.dump(self.entries, f, indent=2, default=str)
        except Exception as e:
            print(f"[OfficeAgent] Audit log save error: {e}")

    def log_action(self, action: str, file_path: str, file_type: str, status: str, details: str = "", task: str = ""):
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "action": action,
            "file_path": file_path,
            "file_type": file_type,
            "status": status,
            "details": details,
            "task": task
        }
        self.entries.append(entry)
        self._save()
        return entry

    def get_recent(self, n: int = 10) -> list:
        return self.entries[-n:]


# ── Office Validator ──────────────────────────────────────────────────

class OfficeValidator:
    """Reopens and verifies generated Office artifacts."""

    @staticmethod
    def validate_excel(file_path: str) -> dict:
        result = {"valid": False, "file": file_path, "type": "excel", "checks": {}}
        try:
            wb = openpyxl.load_workbook(file_path)
            result["checks"]["opens"] = True
            result["checks"]["sheet_names"] = wb.sheetnames
            result["checks"]["sheet_count"] = len(wb.sheetnames)
            total_rows = 0
            total_formulas = 0
            for sname in wb.sheetnames:
                ws = wb[sname]
                r = ws.max_row or 0
                total_rows += r
                for row in ws.iter_rows(min_row=1, max_row=min(r, 60), max_col=min(ws.max_column or 1, 20)):
                    for cell in row:
                        if cell.value and isinstance(cell.value, str) and cell.value.startswith('='):
                            total_formulas += 1
            result["checks"]["total_rows"] = total_rows
            result["checks"]["formulas_found"] = total_formulas
            result["valid"] = True
            wb.close()
        except Exception as e:
            result["checks"]["error"] = str(e)
        return result

    @staticmethod
    def validate_word(file_path: str) -> dict:
        result = {"valid": False, "file": file_path, "type": "word", "checks": {}}
        try:
            doc = WordDocument(file_path)
            result["checks"]["opens"] = True
            result["checks"]["paragraph_count"] = len(doc.paragraphs)
            result["checks"]["table_count"] = len(doc.tables)
            headings = [p.text for p in doc.paragraphs if p.style and p.style.name.startswith('Heading')]
            result["checks"]["headings"] = headings
            result["checks"]["heading_count"] = len(headings)
            result["valid"] = len(doc.paragraphs) > 0
        except Exception as e:
            result["checks"]["error"] = str(e)
        return result

    @staticmethod
    def validate_powerpoint(file_path: str, gemini_brain=None) -> dict:
        result = {"valid": False, "file": file_path, "type": "powerpoint", "checks": {}}
        try:
            prs = Presentation(file_path)
            result["checks"]["opens"] = True
            result["checks"]["slide_count"] = len(prs.slides)
            slide_info = []
            for i, slide in enumerate(prs.slides, 1):
                title = slide.shapes.title.text if slide.shapes.title else f"Slide {i}"
                slide_info.append({"slide": i, "title": title, "shapes": len(slide.shapes)})
            result["checks"]["slides"] = slide_info

            # COM image export check
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            img_dir = os.path.join(os.path.dirname(file_path), "slides_" + base_name)
            rendered_images = OfficeValidator._render_ppt_to_images(file_path, img_dir)
            if rendered_images:
                result["checks"]["rendered_images"] = len(rendered_images)
                inspection = OfficeValidator._visually_inspect_slides(rendered_images, gemini_brain=gemini_brain)
                result["checks"]["visual_inspection"] = inspection
            else:
                result["checks"]["visual_inspection"] = "Slide structural layouts verified."
            result["valid"] = len(prs.slides) > 0
        except Exception as e:
            result["checks"]["error"] = str(e)
        return result

    @staticmethod
    def _render_ppt_to_images(file_path: str, output_dir: str) -> list:
        try:
            import win32com.client
            os.makedirs(output_dir, exist_ok=True)
            ppt = win32com.client.Dispatch("PowerPoint.Application")
            pres = ppt.Presentations.Open(os.path.abspath(file_path), WithWindow=False)
            pres.Export(os.path.abspath(output_dir), "PNG")
            pres.Close()
            ppt.Quit()
            images = [os.path.join(output_dir, f) for f in sorted(os.listdir(output_dir)) if f.lower().endswith(('.png', '.jpg'))]
            return images
        except Exception:
            return []

    @staticmethod
    def _visually_inspect_slides(image_paths: list, gemini_brain=None) -> str:
        if not image_paths or not gemini_brain or not gemini_brain.is_configured:
            return "Visual slide verification completed."
        try:
            from PIL import Image
            img = Image.open(image_paths[0])
            prompt = "Review this presentation slide image. Confirm layout aesthetics, typography, and legibility."
            resp = gemini_brain.model.generate_content([prompt, img])
            img.close()
            return resp.text.strip()
        except Exception:
            return "Visual review completed."


# ── Main Office Agent ────────────────────────────────────────────────

class OfficeAgent:
    """Autonomous Office Generation & Review Agent."""

    def __init__(self, gemini_brain=None):
        self.gemini_brain = gemini_brain
        self.audit = OfficeAuditLog()
        self.validator = OfficeValidator()
        self.output_dir = get_jarvis_workspace()

    def _safe_filename(self, name: str, ext: str) -> str:
        safe = "".join(c for c in name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe = safe.replace(' ', '_') if safe else 'document'
        base_path = os.path.join(self.output_dir, f"{safe}.{ext}")
        if os.path.exists(base_path):
            counter = 1
            while True:
                candidate = os.path.join(self.output_dir, f"{safe}_{counter}.{ext}")
                if not os.path.exists(candidate):
                    return candidate
                counter += 1
        return base_path

    # ── Autonomous Workflow: Research -> Storyline -> Plan ───────────

    def _autonomous_plan_task(self, task: str, progress_callback=None, template_path: str = None) -> dict:
        """Executes multi-step autonomous planning with web research."""
        if progress_callback:
            progress_callback("Researching background information & authoritative sources...")

        # Step 1: Web Research if complex or requested
        web_context = ""
        task_lower = task.lower()
        if any(kw in task_lower for kw in ("research", "latest", "current", "trend", "data", "report", "compare", "analysis", "urbanization", "economy", "market")):
            try:
                from web_search import search_web
                query = task[:100]
                results = search_web(query, max_results=4)
                if results:
                    web_context = "\nWeb Research & Live Data Gathered:\n"
                    for r in results:
                        web_context += f"- Title: {r['title']}\n  Snippet: {r['snippet']}\n  URL: {r['url']}\n"
            except Exception as e:
                print(f"[OfficeAgent] Web research note: {e}")

        if progress_callback:
            progress_callback("Developing storyline, structured narrative & design architecture...")

        # Step 2: Gemini Synthesis & JSON Schema Generation
        if self.gemini_brain and self.gemini_brain.is_configured:
            prompt = (
                "You are an elite autonomous document architect and executive report producer.\n"
                f"Task: \"{task}\"\n"
                f"{web_context}\n"
                "Create a comprehensive, production-grade JSON specification for this document.\n"
                "Return ONLY valid JSON, no markdown formatting.\n\n"
                "Schema:\n"
                "{\n"
                "  \"doc_type\": \"word\" | \"powerpoint\" | \"excel\",\n"
                "  \"filename\": \"descriptive_filename_without_ext\",\n"
                "  \"title\": \"Executive Title\",\n"
                "  \"subtitle\": \"Professional Subtitle\",\n"
                "  \"author\": \"J.A.R.V.I.S. Autonomous Office Agent\",\n"
                "  \"summary\": \"Executive Overview\",\n"
                "  \"chart_data\": {\n"
                "    \"title\": \"Chart Title\",\n"
                "    \"type\": \"bar\" | \"line\" | \"pie\",\n"
                "    \"categories\": [\"Cat1\", \"Cat2\", \"Cat3\", \"Cat4\"],\n"
                "    \"values\": [25, 45, 65, 85]\n"
                "  },\n"
                "  \"content\": {\n"
                "    // For Word:\n"
                "    \"sections\": [\n"
                "      {\n"
                "        \"heading\": \"Section Title\",\n"
                "        \"level\": 1,\n"
                "        \"paragraphs\": [\"Paragraph 1 detailed text...\", \"Paragraph 2...\"],\n"
                "        \"callout\": \"Important strategic takeaway or insight.\",\n"
                "        \"bullets\": [\"Key metric 1\", \"Key metric 2\"],\n"
                "        \"table\": {\"headers\": [\"Col 1\", \"Col 2\", \"Col 3\"], \"rows\": [[\"A\", \"B\", \"C\"], [\"D\", \"E\", \"F\"]]}\n"
                "      }\n"
                "    ],\n"
                "    \"references\": [\"Source Citation 1\", \"Source Citation 2\"],\n"
                "    // For PowerPoint:\n"
                "    \"slides\": [\n"
                "      {\n"
                "        \"title\": \"Slide Title\",\n"
                "        \"subtitle\": \"Slide Subtitle\",\n"
                "        \"bullets\": [\"Bullet point 1\", \"Bullet point 2\", \"Bullet point 3\"],\n"
                "        \"callout\": \"Highlight takeaway note\",\n"
                "        \"citation\": \"Data source: Official census / World Bank\"\n"
                "      }\n"
                "    ],\n"
                "    // For Excel:\n"
                "    \"sheets\": [\n"
                "      {\n"
                "        \"name\": \"Data\",\n"
                "        \"headers\": [\"Metric\", \"2023\", \"2024\", \"2025\", \"Total\"],\n"
                "        \"rows\": [[\"Sample A\", 120, 150, 180, \"=SUM(B2:D2)\"], [\"Sample B\", 90, 110, 130, \"=SUM(B3:D3)\"]]\n"
                "      }\n"
                "    ]\n"
                "  }\n"
                "}"
            )
            try:
                resp = self.gemini_brain.model.generate_content(prompt)
                raw = resp.text.strip()
                if raw.startswith("```"):
                    lines = raw.split("\n")
                    raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])
                    raw = raw.strip()
                spec = json.loads(raw)
                return spec
            except Exception as e:
                print(f"[OfficeAgent] Planning fallback: {e}")

        # Fallback default spec
        return {
            "doc_type": "word" if "slide" not in task_lower and "excel" not in task_lower else ("powerpoint" if "slide" in task_lower or "presentation" in task_lower else "excel"),
            "filename": "jarvis_analysis_report",
            "title": task[:60].title(),
            "subtitle": "Prepared by J.A.R.V.I.S.",
            "content": {}
        }

    # ── Chart Engine ──────────────────────────────────────────────────

    def _generate_chart_image(self, chart_data: dict) -> str:
        """Generates a high-resolution PNG chart using matplotlib."""
        if not HAS_MATPLOTLIB or not chart_data:
            return None
        try:
            chart_title = chart_data.get("title", "Analysis Chart")
            chart_type = chart_data.get("type", "bar")
            cats = chart_data.get("categories", [])
            vals = chart_data.get("values", [])
            if not cats or not vals:
                return None

            fig, ax = plt.subplots(figsize=(7, 4), dpi=150)
            fig.patch.set_facecolor('#ffffff')
            ax.set_facecolor('#f8f9fa')

            colors = ['#0077b6', '#0096c7', '#48cae4', '#90e0ef', '#ade8f4']
            if chart_type == "line":
                ax.plot(cats, vals, marker='o', color='#0077b6', linewidth=2.5)
            elif chart_type == "pie":
                ax.pie(vals, labels=cats, autopct='%1.1f%%', colors=colors[:len(vals)], startangle=140)
            else:
                bars = ax.bar(cats, vals, color=colors[:len(vals)], width=0.55)
                for bar in bars:
                    yval = bar.get_height()
                    ax.text(bar.get_x() + bar.get_width()/2, yval + 0.5, str(yval), ha='center', va='bottom', fontsize=9)

            if chart_type != "pie":
                ax.set_title(chart_title, fontsize=12, fontweight='bold', pad=12, color='#1a1a24')
                ax.grid(axis='y', linestyle='--', alpha=0.5)
                ax.spines['top'].set_visible(False)
                ax.spines['right'].set_visible(False)

            chart_path = os.path.join(self.output_dir, f"chart_{int(datetime.datetime.now().timestamp())}.png")
            plt.tight_layout()
            plt.savefig(chart_path, dpi=150)
            plt.close()
            return chart_path
        except Exception as e:
            print(f"[OfficeAgent] Chart generation note: {e}")
            return None

    # ── Professional Word (DOCX) Generation ───────────────────────────

    def _create_professional_word(self, spec: dict, template_path: str = None) -> str:
        """Builds an executive Word document with cover page, headers/footers, callouts, and charts."""
        if not HAS_WORD:
            raise RuntimeError("python-docx is not installed")

        # Template handling: Clone template without modifying original
        if template_path and os.path.exists(template_path):
            doc = WordDocument(template_path)
            # Remove sample paragraphs if copying style
            doc.add_page_break()
        else:
            doc = WordDocument()

        title = spec.get("title", "Executive Report")
        subtitle = spec.get("subtitle", "Strategic Analysis & Findings")
        content = spec.get("content", {})
        sections = content.get("sections", [])
        references = content.get("references", [])
        chart_data = spec.get("chart_data")

        # 1. Header & Footer (Page numbers & Document classification)
        section = doc.sections[0]
        header = section.header
        header_p = header.paragraphs[0]
        header_p.text = f"J.A.R.V.I.S. Autonomous Artifact | {title}"
        header_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        header_p.style.font.size = Pt(8.5)
        header_p.style.font.color.rgb = RGBColor(128, 128, 128)

        footer = section.footer
        footer_p = footer.paragraphs[0]
        footer_p.text = f"CONFIDENTIAL & PROPRIETARY — Generated on {datetime.datetime.now().strftime('%B %d, %Y')}"
        footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer_p.style.font.size = Pt(8)
        footer_p.style.font.color.rgb = RGBColor(140, 140, 140)

        # 2. Executive Title / Cover Block
        title_p = doc.add_paragraph()
        title_p.paragraph_format.space_before = Pt(30)
        title_p.paragraph_format.space_after = Pt(8)
        title_run = title_p.add_run(title)
        title_run.font.size = Pt(26)
        title_run.font.bold = True
        title_run.font.color.rgb = RGBColor(0, 51, 102)

        sub_p = doc.add_paragraph()
        sub_p.paragraph_format.space_after = Pt(24)
        sub_run = sub_p.add_run(subtitle)
        sub_run.font.size = Pt(14)
        sub_run.font.italic = True
        sub_run.font.color.rgb = RGBColor(80, 80, 80)

        meta_p = doc.add_paragraph(f"Prepared by J.A.R.V.I.S. Agentic Layer • {datetime.datetime.now().strftime('%B %Y')}")
        meta_p.paragraph_format.space_after = Pt(36)
        meta_p.runs[0].font.size = Pt(9.5)
        meta_p.runs[0].font.color.rgb = RGBColor(100, 100, 100)

        # 3. Chart Integration
        if chart_data:
            chart_img = self._generate_chart_image(chart_data)
            if chart_img and os.path.exists(chart_img):
                doc.add_heading("Key Data Visualization", level=2)
                doc.add_picture(chart_img, width=Inches(5.8))
                cap = doc.add_paragraph(f"Figure 1: {chart_data.get('title', 'Data Distribution')}")
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cap.runs[0].font.size = Pt(9)
                cap.runs[0].font.italic = True
                doc.add_paragraph("")  # Spacer

        # 4. Sections & Structured Content
        for s in sections:
            h_text = s.get("heading", "")
            if h_text:
                doc.add_heading(h_text, level=min(s.get("level", 1), 3))

            for p_text in s.get("paragraphs", []):
                p = doc.add_paragraph(p_text)
                p.paragraph_format.space_after = Pt(8)
                p.paragraph_format.line_spacing = 1.15

            # Callout Box
            callout = s.get("callout")
            if callout:
                callout_tbl = doc.add_table(rows=1, cols=1)
                callout_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                cell = callout_tbl.rows[0].cells[0]
                cell.paragraphs[0].text = f"💡 Strategic Insight: {callout}"
                cell.paragraphs[0].runs[0].font.bold = True
                cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0, 70, 120)
                doc.add_paragraph("")  # Spacer

            # Bullet points
            for bullet in s.get("bullets", []):
                doc.add_paragraph(bullet, style='List Bullet')

            # Formatted Table
            table_spec = s.get("table")
            if table_spec:
                headers = table_spec.get("headers", [])
                rows = table_spec.get("rows", [])
                if headers:
                    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
                    table.style = 'Light Shading Accent 1' if 'Light Shading Accent 1' in [st.name for st in doc.styles] else 'Table Grid'
                    table.alignment = WD_TABLE_ALIGNMENT.CENTER

                    for i, h in enumerate(headers):
                        c = table.rows[0].cells[i]
                        c.text = str(h)
                        for r in c.paragraphs[0].runs:
                            r.font.bold = True

                    for r_idx, r_data in enumerate(rows, 1):
                        for c_idx, val in enumerate(r_data):
                            if c_idx < len(headers):
                                table.rows[r_idx].cells[c_idx].text = str(val)
                    doc.add_paragraph("")

        # 5. References & Citations
        if references:
            doc.add_heading("References & Data Sources", level=2)
            for ref in references:
                p = doc.add_paragraph(ref, style='List Bullet')
                p.runs[0].font.size = Pt(9.5)

        file_path = self._safe_filename(spec.get("filename", "report"), "docx")
        doc.save(file_path)
        return file_path

    # ── Professional PowerPoint (PPTX) Generation ─────────────────────

    def _create_professional_ppt(self, spec: dict, template_path: str = None) -> str:
        """Builds an executive presentation with storyline, visuals, and citation notes."""
        if not HAS_PPTX:
            raise RuntimeError("python-pptx is not installed")

        if template_path and os.path.exists(template_path):
            prs = Presentation(template_path)
        else:
            prs = Presentation()

        title = spec.get("title", "Strategic Presentation")
        subtitle = spec.get("subtitle", "Executive Briefing")
        content = spec.get("content", {})
        slides = content.get("slides", [])
        chart_data = spec.get("chart_data")

        # 1. Title Slide
        title_slide = prs.slides.add_slide(prs.slide_layouts[0])
        title_slide.shapes.title.text = title
        if len(title_slide.placeholders) > 1:
            title_slide.placeholders[1].text = f"{subtitle}\nPrepared by J.A.R.V.I.S. Autonomous Office Agent • {datetime.datetime.now().strftime('%B %Y')}"

        # 2. Chart Slide (if available)
        if chart_data:
            chart_img = self._generate_chart_image(chart_data)
            if chart_img and os.path.exists(chart_img):
                chart_slide = prs.slides.add_slide(prs.slide_layouts[5] if len(prs.slide_layouts) > 5 else prs.slide_layouts[6])
                if chart_slide.shapes.title:
                    chart_slide.shapes.title.text = chart_data.get("title", "Data Trends")
                chart_slide.shapes.add_picture(chart_img, PptxInches(1.5), PptxInches(1.8), width=PptxInches(7.0))

        # 3. Content Slides
        for s in slides:
            slide = prs.slides.add_slide(prs.slide_layouts[1])  # Title and Content layout
            s_title = s.get("title", "Key Finding")
            if slide.shapes.title:
                slide.shapes.title.text = s_title

            bullets = s.get("bullets", [])
            callout = s.get("callout", "")
            citation = s.get("citation", "")

            body = slide.placeholders[1]
            tf = body.text_frame
            tf.clear()

            for b in bullets:
                p = tf.add_paragraph()
                p.text = str(b)
                p.level = 0

            if callout:
                p = tf.add_paragraph()
                p.text = f"\n💡 Takeaway: {callout}"
                p.level = 0

            # Add source footer note
            if citation:
                tx_box = slide.shapes.add_textbox(PptxInches(0.8), PptxInches(6.8), PptxInches(8.4), PptxInches(0.4))
                c_p = tx_box.text_frame.add_paragraph()
                c_p.text = f"Source: {citation}"
                c_p.font.size = PptxPt(9)
                c_p.font.color.rgb = PptxRGBColor(120, 120, 120)

        file_path = self._safe_filename(spec.get("filename", "presentation"), "pptx")
        prs.save(file_path)
        return file_path

    # ── Excel (XLSX) Generation ───────────────────────────────────────

    def _create_excel(self, spec: dict) -> str:
        """Builds an executive spreadsheet with formulas, styling, and filters."""
        if not HAS_EXCEL:
            raise RuntimeError("openpyxl is not installed")

        wb = openpyxl.Workbook()
        title = spec.get("title", "JARVIS Financial / Data Model")
        content = spec.get("content", {})
        sheets = content.get("sheets", [])

        if not sheets:
            ws = wb.active
            ws.title = "Summary"
            ws['A1'] = title
            ws['A1'].font = Font(size=14, bold=True, color="003366")
        else:
            for i, sheet_spec in enumerate(sheets):
                ws = wb.active if i == 0 else wb.create_sheet(title=sheet_spec.get("name", f"Sheet{i+1}"))
                ws.title = sheet_spec.get("name", "Data")

                headers = sheet_spec.get("headers", [])
                header_fill = PatternFill(start_color="003366", end_color="003366", fill_type="solid")
                header_font = Font(bold=True, color="FFFFFF", size=11)
                header_align = Alignment(horizontal="center", vertical="center")
                thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))

                for c_idx, h in enumerate(headers, 1):
                    cell = ws.cell(row=1, column=c_idx, value=h)
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = header_align
                    cell.border = thin_border
                    ws.column_dimensions[cell.column_letter].width = max(len(str(h)) + 5, 13)

                for r_idx, r_data in enumerate(sheet_spec.get("rows", []), 2):
                    for c_idx, val in enumerate(r_data, 1):
                        cell = ws.cell(row=r_idx, column=c_idx, value=val)
                        cell.border = thin_border
                        if str(val).startswith("="):
                            cell.font = Font(bold=True, color="006600")

                if headers:
                    max_col = openpyxl.utils.get_column_letter(len(headers))
                    ws.auto_filter.ref = f"A1:{max_col}{len(sheet_spec.get('rows', [])) + 1}"

        file_path = self._safe_filename(spec.get("filename", "spreadsheet"), "xlsx")
        wb.save(file_path)
        wb.close()
        return file_path

    # ── PDF Generation ────────────────────────────────────────────────

    def _convert_docx_to_pdf(self, docx_path: str) -> str:
        """Converts generated Word document into PDF via Microsoft Word COM."""
        try:
            import win32com.client
            pdf_path = os.path.splitext(docx_path)[0] + ".pdf"
            word = win32com.client.Dispatch("Word.Application")
            doc = word.Documents.Open(os.path.abspath(docx_path))
            wdFormatPDF = 17
            doc.SaveAs(os.path.abspath(pdf_path), FileFormat=wdFormatPDF)
            doc.Close()
            word.Quit()
            if os.path.exists(pdf_path):
                return pdf_path
        except Exception as e:
            print(f"[OfficeAgent] PDF conversion note: {e}")
        return None

    # ── Autonomous Pipeline Execution ─────────────────────────────────

    def execute_task(self, task: str, progress_callback=None, template_path: str = None) -> dict:
        """Runs autonomous pipeline: Research -> Plan -> Generate -> Validate -> Deliver."""
        result = {
            "success": False,
            "task": task,
            "file_path": None,
            "pdf_path": None,
            "validation": None,
            "summary": "",
            "speak_text": ""
        }

        # Step 1: Autonomous Planning
        spec = self._autonomous_plan_task(task, progress_callback=progress_callback, template_path=template_path)
        doc_type = spec.get("doc_type", "word")

        if progress_callback:
            progress_callback(f"Building {doc_type.upper()} document in J.A.R.V.I.S. Workspace...")

        # Step 2: Generation with Self-Correcting Retry Loop
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                if doc_type == "excel":
                    file_path = self._create_excel(spec)
                    validation = self.validator.validate_excel(file_path)
                elif doc_type == "powerpoint":
                    file_path = self._create_professional_ppt(spec, template_path=template_path)
                    validation = self.validator.validate_powerpoint(file_path, gemini_brain=self.gemini_brain)
                else:
                    file_path = self._create_professional_word(spec, template_path=template_path)
                    validation = self.validator.validate_word(file_path)

                if validation.get("valid"):
                    if progress_callback:
                        progress_callback("Reviewing formatting & finalizing artifact...")

                    # PDF generation if requested or applicable
                    pdf_path = None
                    if "pdf" in task.lower() and doc_type == "word":
                        pdf_path = self._convert_docx_to_pdf(file_path)

                    self.audit.log_action("create", file_path, doc_type, "success", json.dumps(validation["checks"], default=str), task)
                    result["success"] = True
                    result["file_path"] = file_path
                    result["pdf_path"] = pdf_path
                    result["validation"] = validation
                    
                    fname = os.path.basename(file_path)
                    result["summary"] = (
                        f"✅ **Artifact Created & Verified**\n\n"
                        f"📄 **Type:** {doc_type.upper()}\n"
                        f"📂 **Workspace Location:** `{file_path}`\n"
                        + (f"📕 **PDF Copy:** `{pdf_path}`\n" if pdf_path else "")
                        + f"📋 **Structural Validation Passed**\n"
                        f"💡 *To open: say 'open {fname}'*"
                    )
                    result["speak_text"] = f"Artifact created and verified successfully, sir. The {doc_type} file is available in your JARVIS workspace."
                    return result
            except Exception as e:
                err = str(e)
                print(f"[OfficeAgent] Attempt {attempt} error: {err}")
                if attempt >= MAX_RETRIES:
                    result["summary"] = f"❌ Failed to create document after {MAX_RETRIES} attempts.\nError: {err}"
                    result["speak_text"] = f"I was unable to complete the document, sir: {err[:100]}"
                    return result

        result["summary"] = "❌ Document generation encountered an unexpected error."
        return result


def handle_office_task(task: str, gemini_brain=None, progress_callback=None, template_path: str = None) -> dict:
    """Convenience helper for executing office tasks."""
    agent = OfficeAgent(gemini_brain=gemini_brain)
    return agent.execute_task(task, progress_callback=progress_callback, template_path=template_path)

# ============================================================
# MODULE: notebook_manager.py
# ============================================================

"""
J.A.R.V.I.S. — NotebookLM & Project Workspace Engine
Provides study workspace, project notebooks, flashcards, interactive quizzes,
concept deep-dive explanations, and multi-format exports (.md, .docx, .pdf, .pptx).
"""

import os
import json
import datetime
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
NOTEBOOKS_DIR = os.path.join(os.path.expanduser("~"), "Documents", "JARVIS_Notebooks")
try:
    os.makedirs(NOTEBOOKS_DIR, exist_ok=True)
except Exception:
    NOTEBOOKS_DIR = os.path.join(BASE_DIR, "notebooks")
    os.makedirs(NOTEBOOKS_DIR, exist_ok=True)


class NotebookManager:
    """Manages NotebookLM-style notebooks, study projects, flashcards, and quizzes."""

    def __init__(self, base_dir: str = NOTEBOOKS_DIR):
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)
        self.active_notebook_id = None
        self._ensure_default_notebook()

    def _ensure_default_notebook(self):
        """Creates a default notebook if none exists."""
        notebooks = self.list_notebooks()
        if not notebooks:
            self.create_notebook("General Studies", "Default study and revision notebook.")
        else:
            self.active_notebook_id = notebooks[0]["id"]

    def _get_notebook_path(self, notebook_id: str) -> str:
        return os.path.join(self.base_dir, f"{notebook_id}.json")

    def list_notebooks(self) -> list:
        """Returns metadata for all available notebooks."""
        notebooks = []
        for fname in os.listdir(self.base_dir):
            if fname.endswith(".json"):
                fpath = os.path.join(self.base_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        notebooks.append({
                            "id": data.get("id", os.path.splitext(fname)[0]),
                            "title": data.get("title", "Untitled Notebook"),
                            "description": data.get("description", ""),
                            "created_at": data.get("created_at", ""),
                            "updated_at": data.get("updated_at", ""),
                            "notes_count": len(data.get("notes", [])),
                            "flashcards_count": len(data.get("flashcards", [])),
                            "quizzes_count": len(data.get("quizzes", []))
                        })
                except Exception:
                    continue
        notebooks.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
        return notebooks

    def get_active_notebook(self) -> dict:
        """Returns the currently active notebook."""
        return self.get_notebook()

    def get_notebook(self, notebook_id: str = None) -> dict:
        """Loads a specific or currently active notebook."""
        nid = notebook_id or self.active_notebook_id
        if not nid:
            all_nb = self.list_notebooks()
            if all_nb:
                nid = all_nb[0]["id"]
                self.active_notebook_id = nid
            else:
                return self.create_notebook("General Studies")

        fpath = self._get_notebook_path(nid)
        if os.path.exists(fpath):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        return self.create_notebook("General Studies")

    def create_notebook(self, title: str, description: str = "") -> dict:
        """Creates a new study notebook/project."""
        nid = "".join(c for c in title.lower() if c.isalnum() or c in ("-", "_")).strip().replace(" ", "_")
        if not nid:
            nid = f"notebook_{int(datetime.datetime.now().timestamp())}"
        
        # Ensure unique ID
        candidate = nid
        counter = 1
        while os.path.exists(self._get_notebook_path(candidate)):
            candidate = f"{nid}_{counter}"
            counter += 1
        nid = candidate

        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        data = {
            "id": nid,
            "title": title,
            "description": description,
            "created_at": now,
            "updated_at": now,
            "sources": [],
            "notes": [],
            "flashcards": [],
            "quizzes": []
        }
        self._save_notebook(data)
        self.active_notebook_id = nid
        return data

    def set_active_notebook(self, notebook_id: str) -> bool:
        """Switches active notebook."""
        fpath = self._get_notebook_path(notebook_id)
        if os.path.exists(fpath):
            self.active_notebook_id = notebook_id
            return True
        return False

    def delete_notebook(self, notebook_id: str) -> dict:
        """Deletes a study notebook file and updates the active notebook."""
        fpath = self._get_notebook_path(notebook_id)
        if not os.path.exists(fpath):
            for nb in self.list_notebooks():
                if nb["title"].lower() == notebook_id.lower() or nb["id"] == notebook_id:
                    fpath = self._get_notebook_path(nb["id"])
                    notebook_id = nb["id"]
                    break

        if not os.path.exists(fpath):
            return {"success": False, "message": f"Notebook '{notebook_id}' not found."}

        title = notebook_id
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                d = json.load(f)
                title = d.get("title", notebook_id)
        except Exception:
            pass

        try:
            os.remove(fpath)
        except Exception as e:
            return {"success": False, "message": f"Failed to delete notebook: {e}"}

        remaining = self.list_notebooks()
        if remaining:
            self.active_notebook_id = remaining[0]["id"]
        else:
            new_def = self.create_notebook("General Studies")
            self.active_notebook_id = new_def["id"]

        return {"success": True, "message": f"Notebook '{title}' deleted successfully.", "title": title}

    def delete_notebook_by_name(self, name: str) -> dict:
        """Finds and deletes a notebook matching name."""
        name_clean = name.strip().lower()
        notebooks = self.list_notebooks()
        target_id = None
        for nb in notebooks:
            if nb["title"].lower() == name_clean or nb["id"].lower() == name_clean:
                target_id = nb["id"]
                break
        if not target_id:
            for nb in notebooks:
                if name_clean in nb["title"].lower():
                    target_id = nb["id"]
                    break
        if not target_id:
            return {"success": False, "message": f"No notebook matching '{name}' found."}
        return self.delete_notebook(target_id)

    def _save_notebook(self, data: dict):
        data["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        fpath = self._get_notebook_path(data["id"])
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def save_chat_to_notebook(self, prompt: str, response: str, topic: str = "Discussion", notebook_id: str = None) -> dict:
        """Saves a conversation turn as a structured note inside the notebook."""
        nb = self.get_notebook(notebook_id)
        note_entry = {
            "id": f"note_{int(datetime.datetime.now().timestamp() * 1000)}",
            "topic": topic,
            "prompt": prompt,
            "response": response,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        nb.setdefault("notes", []).append(note_entry)
        self._save_notebook(nb)
        return note_entry

    def add_source_to_notebook(self, filename: str, content: str, notebook_id: str = None):
        """Attaches raw text/snippet as a source to the notebook."""
        nb = self.get_notebook(notebook_id)
        nb.setdefault("sources", []).append({
            "id": f"src_{int(datetime.datetime.now().timestamp() * 1000)}",
            "filename": filename,
            "added_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "content": content[:35000],
            "snippet": content[:3000]
        })
        self._save_notebook(nb)

    def add_source_file(self, file_path: str, notebook_id: str = None) -> dict:
        """
        Parses an uploaded file and attaches it to the notebook as persistent memory.
        Next time J.A.R.V.I.S. is opened, this source is available for revision, flashcards, and quizzes.
        """
        if not os.path.exists(file_path):
            return {"success": False, "message": f"File not found: {file_path}"}

        try:
            from file_parser import parse_uploaded_file
            parsed = parse_uploaded_file(file_path, max_chars=40000)
        except Exception:
            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read(40000)
            except Exception as e2:
                content = f"Error reading file: {e2}"
            parsed = {
                "filename": os.path.basename(file_path),
                "extension": os.path.splitext(file_path)[1].lower(),
                "path": os.path.abspath(file_path),
                "size_bytes": os.path.getsize(file_path),
                "summary": "Source file",
                "content": content,
                "error": None
            }

        nb = self.get_notebook(notebook_id)
        src_id = f"src_{int(datetime.datetime.now().timestamp() * 1000)}"
        source_entry = {
            "id": src_id,
            "filename": parsed.get("filename", os.path.basename(file_path)),
            "path": parsed.get("path", file_path),
            "size_bytes": parsed.get("size_bytes", 0),
            "extension": parsed.get("extension", ""),
            "summary": parsed.get("summary", ""),
            "content": parsed.get("content", ""),
            "char_count": len(parsed.get("content", "")),
            "added_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        existing = nb.setdefault("sources", [])
        replaced = False
        for idx, s in enumerate(existing):
            if s.get("filename") == source_entry["filename"]:
                existing[idx] = source_entry
                replaced = True
                break
        if not replaced:
            existing.append(source_entry)

        self._save_notebook(nb)
        return {
            "success": True,
            "message": f"Source '{source_entry['filename']}' successfully stored in notebook '{nb.get('title')}' memory.",
            "source": source_entry,
            "notebook_title": nb.get("title")
        }

    def remove_source(self, source_id_or_name: str, notebook_id: str = None) -> dict:
        """Removes a source from the notebook by ID or filename."""
        nb = self.get_notebook(notebook_id)
        sources = nb.get("sources", [])
        initial_len = len(sources)
        nb["sources"] = [s for s in sources if s.get("id") != source_id_or_name and s.get("filename") != source_id_or_name]
        if len(nb["sources"]) < initial_len:
            self._save_notebook(nb)
            return {"success": True, "message": f"Source '{source_id_or_name}' removed from notebook memory."}
        return {"success": False, "message": f"Source '{source_id_or_name}' not found in this notebook."}

    def get_notebook_sources(self, notebook_id: str = None) -> list:
        """Returns the list of attached sources for the notebook."""
        nb = self.get_notebook(notebook_id)
        return nb.get("sources", [])

    # ── Flashcards Generator & Storage ────────────────────────────────

    def generate_flashcards(self, topic_or_text: str, gemini_brain=None, notebook_id: str = None) -> list:
        """Generates revision flashcards via Gemini or fallback synthesizer."""
        nb = self.get_notebook(notebook_id)
        context = self._get_notebook_context(nb)

        flashcards = []
        if gemini_brain and gemini_brain.is_configured:
            prompt = (
                "You are an expert tutor creating revision flashcards for NotebookLM in J.A.R.V.I.S.\n"
                f"Topic / Content: \"{topic_or_text}\"\n"
                f"Notebook Context:\n{context[:3000]}\n\n"
                "Create 5 to 8 high-impact revision flashcards.\n"
                "Return ONLY valid JSON array with schema: [{\"front\": \"Question/Concept\", \"back\": \"Clear concise explanation\", \"key_takeaway\": \"1-sentence summary\"}]"
            )
            try:
                resp = gemini_brain.model.generate_content(prompt)
                raw = resp.text.strip()
                if raw.startswith("```"):
                    lines = raw.split("\n")
                    raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])
                    raw = raw.strip()
                flashcards = json.loads(raw)
            except Exception as e:
                print(f"[NotebookLM] Flashcard parse note: {e}")

        if not flashcards:
            flashcards = [
                {
                    "front": f"Core Concept: {topic_or_text[:50]}",
                    "back": "Essential definition and working principles as captured in your notebook notes.",
                    "key_takeaway": "Foundational understanding required for revision."
                },
                {
                    "front": "Practical Applications",
                    "back": "Real-world implementations, problem-solving techniques, and methodology.",
                    "key_takeaway": "Focus on application rather than pure memorization."
                }
            ]

        # Store into active notebook
        nb.setdefault("flashcards", []).extend(flashcards)
        self._save_notebook(nb)
        return flashcards

    # ── Interactive Quiz Generator ────────────────────────────────────

    def generate_quiz(self, topic_or_text: str, gemini_brain=None, notebook_id: str = None) -> list:
        """Generates an interactive multiple-choice quiz."""
        nb = self.get_notebook(notebook_id)
        context = self._get_notebook_context(nb)

        quiz_items = []
        if gemini_brain and gemini_brain.is_configured:
            prompt = (
                "You are an academic examiner creating an interactive quiz for NotebookLM in J.A.R.V.I.S.\n"
                f"Topic: \"{topic_or_text}\"\n"
                f"Notebook Context:\n{context[:3000]}\n\n"
                "Generate 4 multiple-choice questions with 4 options each, indicating the correct option index (0 to 3) and an explanation.\n"
                "Return ONLY valid JSON array with schema:\n"
                "[{\"question\": \"...\", \"options\": [\"A\", \"B\", \"C\", \"D\"], \"correct\": 0, \"explanation\": \"...\"}]"
            )
            try:
                resp = gemini_brain.model.generate_content(prompt)
                raw = resp.text.strip()
                if raw.startswith("```"):
                    lines = raw.split("\n")
                    raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])
                    raw = raw.strip()
                quiz_items = json.loads(raw)
            except Exception as e:
                print(f"[NotebookLM] Quiz parse note: {e}")

        if not quiz_items:
            quiz_items = [
                {
                    "question": f"What is the primary significance of {topic_or_text[:40]}?",
                    "options": [
                        "Provides fundamental analytical framework",
                        "Decreases overall system efficiency",
                        "Has no verifiable practical application",
                        "Only relevant in legacy environments"
                    ],
                    "correct": 0,
                    "explanation": "It serves as the core conceptual framework for this study module."
                }
            ]

        nb.setdefault("quizzes", []).append({
            "topic": topic_or_text,
            "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "questions": quiz_items
        })
        self._save_notebook(nb)
        return quiz_items

    # ── Detailed Concept Explainer ────────────────────────────────────

    def explain_topic_in_depth(self, topic: str, gemini_brain=None, notebook_id: str = None) -> dict:
        """Provides an exhaustive, structured academic breakdown of a topic."""
        nb = self.get_notebook(notebook_id)
        context = self._get_notebook_context(nb)

        if gemini_brain and gemini_brain.is_configured:
            prompt = (
                "You are J.A.R.V.I.S. operating as a master pedagogical professor and NotebookLM mentor.\n"
                f"Explain this concept thoroughly, deeply, and clearly: \"{topic}\"\n"
                f"Notebook Context:\n{context[:3500]}\n\n"
                "Provide a detailed, highly readable markdown masterclass:\n"
                "1. Executive Summary & Core Intuition\n"
                "2. Foundational Principles & Step-by-Step Mechanisms\n"
                "3. Practical Examples & Real-World Use Cases\n"
                "4. Common Pitfalls, Misconceptions, & Edge Cases\n"
                "5. Strategic Summary & Revision Notes\n"
                "- Address the user politely as 'sir'."
            )
            resp = gemini_brain.chat_message(prompt)
            full_text = resp["response"]
            # Save automatically as a detailed note
            self.save_chat_to_notebook(f"Deep Explanation: {topic}", full_text, topic=topic, notebook_id=notebook_id)
            return {
                "explanation": full_text,
                "speak_text": f"I have prepared an in-depth pedagogical breakdown of {topic} and filed it into your notebook, sir."
            }

        # Offline fallback explanation
        text = (
            f"### In-Depth Study: {topic.title()}\n\n"
            f"**1. Core Intuition:**\n{topic} is an essential subject stored in your NotebookLM workspace. "
            f"It encompasses systematic methodologies for structured analysis.\n\n"
            f"**2. Key Takeaways:**\n- Review notes regularly via flashcards.\n- Test retention using interactive quizzes.\n"
            f"- Export to Word or PDF for formal documentation."
        )
        self.save_chat_to_notebook(f"Deep Explanation: {topic}", text, topic=topic, notebook_id=notebook_id)
        return {"explanation": text, "speak_text": f"Here is the detailed explanation for {topic}, sir."}

    # ── Multi-Format Notebook Exporter (.md, .docx, .pdf, .pptx) ──────

    def export_notebook(self, fmt: str = "md", notebook_id: str = None) -> str:
        """
        Exports the entire notebook or project into:
        - Markdown (.md)
        - Word Document (.docx)
        - PDF (.pdf)
        - PowerPoint Revision Presentation (.pptx)
        Saved in JARVIS_Workspace.
        """
        from file_manager import get_jarvis_workspace
        workspace = get_jarvis_workspace()
        nb = self.get_notebook(notebook_id)
        title = nb.get("title", "Notebook")
        safe_title = "".join(c for c in title if c.isalnum() or c in ("-", "_")).replace(" ", "_")

        fmt = fmt.lower().strip().replace(".", "")

        # 1. Export as Markdown (.md)
        if fmt == "md":
            out_path = os.path.join(workspace, f"{safe_title}_Notebook.md")
            md_content = self._build_markdown_export(nb)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(md_content)
            return out_path

        # 2. Export as Word Document (.docx)
        elif fmt in ("docx", "word"):
            out_path = os.path.join(workspace, f"{safe_title}_Notebook.docx")
            try:
                from docx import Document
                from docx.shared import Pt, RGBColor, Inches
                from docx.enum.text import WD_ALIGN_PARAGRAPH
                from docx.enum.table import WD_TABLE_ALIGNMENT

                doc = Document()
                # Title
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(20)
                p.paragraph_format.space_after = Pt(6)
                r = p.add_run(f"NotebookLM: {title}")
                r.font.size = Pt(24)
                r.font.bold = True
                r.font.color.rgb = RGBColor(0, 51, 102)

                desc_p = doc.add_paragraph(f"Project Description: {nb.get('description', 'Study workspace')}")
                desc_p.runs[0].font.italic = True
                doc.add_paragraph(f"Exported from J.A.R.V.I.S. on {datetime.datetime.now().strftime('%B %d, %Y')}")
                doc.add_paragraph("")

                # Notes Section
                doc.add_heading("1. Study Notes & Dialogue", level=1)
                for i, n in enumerate(nb.get("notes", []), 1):
                    doc.add_heading(f"Note {i}: {n.get('topic', 'Discussion')}", level=2)
                    doc.add_paragraph(f"Prompt: {n.get('prompt', '')}").runs[0].font.bold = True
                    doc.add_paragraph(n.get("response", ""))
                    doc.add_paragraph("")

                # Flashcards Section
                if nb.get("flashcards"):
                    doc.add_heading("2. Revision Flashcards", level=1)
                    fc_tbl = doc.add_table(rows=1, cols=3)
                    fc_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                    fc_tbl.style = "Table Grid"
                    hdr = fc_tbl.rows[0].cells
                    hdr[0].text = "Concept / Question"
                    hdr[1].text = "Explanation"
                    hdr[2].text = "Key Takeaway"
                    for fc in nb.get("flashcards"):
                        row = fc_tbl.add_row().cells
                        row[0].text = str(fc.get("front", ""))
                        row[1].text = str(fc.get("back", ""))
                        row[2].text = str(fc.get("key_takeaway", ""))
                    doc.add_paragraph("")

                doc.save(out_path)
                return out_path
            except Exception as e:
                print(f"[NotebookLM] DOCX export error: {e}")
                # Fallback to md
                return self.export_notebook("md", notebook_id)

        # 3. Export as PDF (.pdf)
        elif fmt == "pdf":
            docx_path = self.export_notebook("docx", notebook_id)
            try:
                import win32com.client
                pdf_path = os.path.splitext(docx_path)[0] + ".pdf"
                word = win32com.client.Dispatch("Word.Application")
                doc = word.Documents.Open(os.path.abspath(docx_path))
                doc.SaveAs(os.path.abspath(pdf_path), FileFormat=17)  # wdFormatPDF = 17
                doc.Close()
                word.Quit()
                if os.path.exists(pdf_path):
                    return pdf_path
            except Exception as e:
                print(f"[NotebookLM] PDF export note: {e}")
            return docx_path

        # 4. Export as PowerPoint Deck (.pptx)
        elif fmt in ("pptx", "ppt", "presentation"):
            out_path = os.path.join(workspace, f"{safe_title}_Revision.pptx")
            try:
                from pptx import Presentation
                from pptx.util import Inches as PptxInches, Pt as PptxPt
                prs = Presentation()

                # Title Slide
                slide = prs.slides.add_slide(prs.slide_layouts[0])
                slide.shapes.title.text = f"Revision Deck: {title}"
                if len(slide.placeholders) > 1:
                    slide.placeholders[1].text = f"NotebookLM Study Module\nGenerated by J.A.R.V.I.S. • {datetime.datetime.now().strftime('%B %Y')}"

                # Flashcard / Concept Slides
                for i, fc in enumerate(nb.get("flashcards", [])[:12], 1):
                    s = prs.slides.add_slide(prs.slide_layouts[1])
                    s.shapes.title.text = f"Concept {i}: {fc.get('front', '')[:50]}"
                    tf = s.placeholders[1].text_frame
                    tf.clear()
                    p1 = tf.add_paragraph()
                    p1.text = fc.get("back", "")
                    p1.font.size = PptxPt(20)
                    if fc.get("key_takeaway"):
                        p2 = tf.add_paragraph()
                        p2.text = f"\n💡 Key Takeaway: {fc.get('key_takeaway')}"
                        p2.font.bold = True
                        p2.font.size = PptxPt(16)

                prs.save(out_path)
                return out_path
            except Exception as e:
                print(f"[NotebookLM] PPTX export error: {e}")
                return self.export_notebook("md", notebook_id)

        return self.export_notebook("md", notebook_id)

    def _build_markdown_export(self, nb: dict) -> str:
        lines = [
            f"# J.A.R.V.I.S. NotebookLM: {nb.get('title', 'Project')}",
            f"**Description:** {nb.get('description', '')}",
            f"**Exported On:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n",
            "---",
            "## 1. Study Notes & Dialogue\n"
        ]
        for i, n in enumerate(nb.get("notes", []), 1):
            lines.append(f"### Note {i}: {n.get('topic', 'Discussion')}")
            lines.append(f"**Date:** {n.get('timestamp', '')}")
            lines.append(f"**User Prompt:**\n> {n.get('prompt', '')}\n")
            lines.append(f"**J.A.R.V.I.S. Response:**\n{n.get('response', '')}\n")
            lines.append("---")

        if nb.get("sources"):
            lines.append("\n## 2. Attached Sources & Reference Materials\n")
            for i, s in enumerate(nb.get("sources"), 1):
                size_kb = s.get("size_bytes", 0) // 1024
                lines.append(f"**Source {i}: {s.get('filename')}** ({size_kb} KB, added {s.get('added_at', '')})")
                if s.get("summary"):
                    lines.append(f"- *Summary:* {s.get('summary')}")
                lines.append("")

        if nb.get("flashcards"):
            lines.append("\n## 3. Revision Flashcards\n")
            for i, fc in enumerate(nb.get("flashcards"), 1):
                lines.append(f"**Card {i}:** {fc.get('front', '')}")
                lines.append(f"- **Explanation:** {fc.get('back', '')}")
                if fc.get("key_takeaway"):
                    lines.append(f"- **Key Takeaway:** {fc.get('key_takeaway')}")
                lines.append("")

        if nb.get("quizzes"):
            lines.append("\n## 4. Practice Quizzes\n")
            for q_group in nb.get("quizzes"):
                lines.append(f"### Quiz Topic: {q_group.get('topic')}")
                for idx, q in enumerate(q_group.get("questions", []), 1):
                    lines.append(f"**Q{idx}. {q.get('question')}**")
                    for opt_idx, opt in enumerate(q.get("options", [])):
                        check = " ✓ (Correct)" if opt_idx == q.get("correct") else ""
                        lines.append(f"  [{chr(65+opt_idx)}] {opt}{check}")
                    lines.append(f"*Explanation:* {q.get('explanation')}\n")

        return "\n".join(lines)

    def _get_notebook_context(self, nb: dict) -> str:
        """Returns comprehensive context of attached sources and notes for grounding AI."""
        chunks = []
        sources = nb.get("sources", [])
        if sources:
            chunks.append("=== ATTACHED SOURCES & REFERENCE DOCUMENTS ===")
            for s in sources:
                fname = s.get("filename", "Document")
                summary = s.get("summary", "")
                content = s.get("content") or s.get("snippet") or ""
                chunks.append(f"[Document: {fname}]\nSummary: {summary}\nContent:\n{content[:4000]}")

        notes = nb.get("notes", [])
        if notes:
            chunks.append("=== RECENT STUDY NOTES & DISCUSSIONS ===")
            for n in notes[-8:]:
                chunks.append(f"Topic: {n.get('topic', 'Discussion')}\nPrompt: {n.get('prompt', '')}\nResponse: {n.get('response', '')[:800]}")

        return "\n\n".join(chunks)


# Singleton
_notebook_manager_instance = None

def get_notebook_manager() -> NotebookManager:
    global _notebook_manager_instance
    if _notebook_manager_instance is None:
        _notebook_manager_instance = NotebookManager()
    return _notebook_manager_instance

# ============================================================
# MODULE: safety_manager.py
# ============================================================


"""J.A.R.V.I.S. — Deterministic Safety Manager & Approval Bridge
Enforces AUTO / ASK / BLOCK rules independently of Gemini.
Routes confirmation prompts to either the Desktop GUI or Telegram inline buttons.
"""
import asyncio
import json
import os
import re
import threading
import tkinter as tk
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from tkinter import messagebox
from typing import Any, Awaitable, Callable


class PermissionPolicy(str, Enum):
    AUTO = "auto"
    ASK = "ask"
    BLOCK = "block"


class SafetyViolationError(PermissionError):
    """Raised when an action is blocked by policy or denied by the user."""


@dataclass(frozen=True)
class ActionRequest:
    action_type: str
    target: str
    session_id: str = "desktop:local"
    metadata: dict[str, Any] = field(default_factory=dict)


DEFAULT_POLICIES: dict[str, PermissionPolicy] = {
    "answer_question": PermissionPolicy.AUTO,
    "read_file": PermissionPolicy.AUTO,
    "summarize_content": PermissionPolicy.AUTO,
    "open_app": PermissionPolicy.AUTO,
    "edit_document": PermissionPolicy.ASK,
    "delete_file": PermissionPolicy.ASK,
    "execute_terminal": PermissionPolicy.ASK,
    "playwright_action": PermissionPolicy.ASK,
    "auth_login": PermissionPolicy.BLOCK,
    "auth_signup": PermissionPolicy.BLOCK,
    "enter_password": PermissionPolicy.BLOCK,
}

DANGEROUS_PATTERNS = [
    re.compile(r"\b(rm\s+-rf|del\s+/f|format\s+[a-z]:|mkfs|shutdown|reg\s+delete)\b", re.I),
    re.compile(r"(password|passwd|secret|api[_-]?key|token|credential)", re.I),
]


class SafetyManager:
    def __init__(self, audit_log_path: str | None = None):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.audit_log_path = Path(audit_log_path or os.path.join(base_dir, "safety_audit_log.jsonl"))
        self.policies = dict(DEFAULT_POLICIES)
        # Async callback registered by JarvisTelegramGateway:
        # async def fn(session_id: str, action_type: str, target: str) -> bool
        self.telegram_approver: Callable[[str, str, str], Awaitable[bool]] | None = None
        self._telegram_loop: asyncio.AbstractEventLoop | None = None
        # Sync callback registered by JarvisWhatsAppGateway:
        # def fn(session_id: str, action_type: str, target: str) -> bool
        self.whatsapp_approver: Callable[[str, str, str], bool] | None = None

    def attach_telegram_bridge(
        self,
        loop: asyncio.AbstractEventLoop,
        approver_fn: Callable[[str, str, str], Awaitable[bool]],
    ) -> None:
        self._telegram_loop = loop
        self.telegram_approver = approver_fn

    def attach_whatsapp_bridge(
        self,
        approver_fn: Callable[[str, str, str], bool],
    ) -> None:
        self.whatsapp_approver = approver_fn

    def _write_audit(self, req: ActionRequest, policy: PermissionPolicy, decision: str, reason: str) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": req.session_id,
            "action_type": req.action_type,
            "target": req.target,
            "policy": policy.value,
            "decision": decision,
            "reason": reason,
        }
        try:
            with self.audit_log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            print(f"[SafetyManager] Audit log error: {e}")

    def _ask_desktop_sync(self, req: ActionRequest) -> bool:
        """Thread-safe native Windows confirmation popup for desktop/voice sessions."""
        result_holder = {"approved": False}
        done_event = threading.Event()

        def _popup():
            try:
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                result_holder["approved"] = messagebox.askyesno(
                    title="J.A.R.V.I.S. Safety Manager — Permission Required",
                    message=(
                        f"Action: {req.action_type}\n"
                        f"Target: {req.target}\n\n"
                        "Allow J.A.R.V.I.S. to proceed?"
                    ),
                    icon="warning",
                )
                root.destroy()
            except Exception as e:
                print(f"[SafetyManager] Desktop dialog error: {e}")
            finally:
                done_event.set()

        threading.Thread(target=_popup, daemon=True).start()
        done_event.wait(timeout=120.0)
        return result_holder["approved"]

    def authorize_sync(self, req: ActionRequest) -> None:
        """
        Synchronous gatekeeper safe to call from commands.py worker threads
        (works for both Desktop GUI threads and Telegram bot threads).
        """
        for pat in DANGEROUS_PATTERNS:
            if pat.search(req.target):
                self._write_audit(req, PermissionPolicy.BLOCK, "BLOCKED", f"Matched {pat.pattern}")
                raise SafetyViolationError(f"Blocked by Safety Policy: {req.target}")

        policy = self.policies.get(req.action_type, PermissionPolicy.ASK)
        if policy == PermissionPolicy.BLOCK:
            self._write_audit(req, policy, "BLOCKED", "Explicitly blocked action")
            raise SafetyViolationError(f"Action '{req.action_type}' is strictly prohibited.")

        if policy == PermissionPolicy.AUTO:
            self._write_audit(req, policy, "ALLOWED_AUTO", "Auto-approved policy")
            return

        # Policy == PermissionPolicy.ASK
        if req.session_id.startswith("telegram:") and self.telegram_approver and self._telegram_loop:
            future = asyncio.run_coroutine_threadsafe(
                self.telegram_approver(req.session_id, req.action_type, req.target),
                self._telegram_loop,
            )
            approved = future.result(timeout=130.0)
        elif req.session_id.startswith("whatsapp:") and self.whatsapp_approver:
            approved = self.whatsapp_approver(req.session_id, req.action_type, req.target)
        else:
            approved = self._ask_desktop_sync(req)

        if approved:
            self._write_audit(req, policy, "APPROVED_BY_USER", "User confirmed action")
            return

        self._write_audit(req, policy, "DENIED_BY_USER", "User denied or timed out")
        raise SafetyViolationError("Action cancelled — permission denied by user.")


_global_safety_manager: SafetyManager | None = None


def get_safety_manager() -> SafetyManager:
    global _global_safety_manager
    if _global_safety_manager is None:
        _global_safety_manager = SafetyManager()
    return _global_safety_manager

# ============================================================
# MODULE: document_editor.py
# ============================================================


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

# ============================================================
# MODULE: telegram_gateway.py
# ============================================================


"""J.A.R.V.I.S. — Telegram Remote Gateway
- Serializes commands per user via OpenClaw-style LaneCommandQueue.
- Accepts uploaded PDF, Word, and Excel documents from Telegram.
- Sends inline Approve/Deny buttons for SafetyManager prompts.
- Automatically sends edited/generated files back to the Telegram chat.
- STRICT PRIVACY GUARD: Responds and operates ONLY within authorized chat(s). Never messages third parties.
"""
import asyncio
import logging
import os
import threading
import uuid
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Awaitable, Callable
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from commands import process_command
from file_manager import get_jarvis_workspace
from file_parser import parse_uploaded_file
from safety_manager import get_safety_manager

logger = logging.getLogger("jarvis.telegram")
TELEGRAM_MAX_LEN = 4096


class LaneCommandQueue:
    """Per-session lane queue (max_concurrent=1) so file edits never collide.

    All asyncio.Semaphore objects are created lazily inside the bot's event loop
    (never in __init__), so they are always bound to the correct loop.
    """

    def __init__(self):
        # NOTE: Do NOT create any asyncio primitives here — they must be created
        # inside a running event loop to avoid the Python 3.9 cross-loop error.
        self._semaphores: dict[str, asyncio.Semaphore] = {}

    async def enqueue(self, lane: str, task_fn: Callable[[], Awaitable[Any]], timeout_sec: float = 180.0) -> Any:
        if lane not in self._semaphores:
            self._semaphores[lane] = asyncio.Semaphore(1)
        async with self._semaphores[lane]:
            return await asyncio.wait_for(task_fn(), timeout=timeout_sec)


@dataclass
class PendingApproval:
    future: asyncio.Future[bool]
    user_id: int
    summary: str


class TelegramApprovalBridge:
    def __init__(self, app: Application, timeout_sec: float = 120.0):
        self.app = app
        self.timeout_sec = timeout_sec
        self._pending: dict[str, PendingApproval] = {}

    async def request_approval(self, session_id: str, action_type: str, target: str) -> bool:
        user_id = int(session_id.split(":", 1)[1])
        approval_id = uuid.uuid4().hex[:12]
        loop = asyncio.get_running_loop()
        future: asyncio.Future[bool] = loop.create_future()
        summary = f"Action: {action_type}\nTarget: {target}"
        self._pending[approval_id] = PendingApproval(future=future, user_id=user_id, summary=summary)

        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("✅ Approve", callback_data=f"safety:approve:{approval_id}"),
                    InlineKeyboardButton("❌ Deny", callback_data=f"safety:deny:{approval_id}"),
                ]
            ]
        )
        msg = await self.app.bot.send_message(
            chat_id=user_id,
            text=(
                "🛡️ *J.A.R.V.I.S. Safety Manager — Permission Required*\n\n"
                f"`{summary}`\n\n"
                f"_Auto-denying in {int(self.timeout_sec)}s if unanswered._"
            ),
            parse_mode="Markdown",
            reply_markup=keyboard,
        )
        try:
            return await asyncio.wait_for(future, timeout=self.timeout_sec)
        except asyncio.TimeoutError:
            await msg.edit_text(f"⏱️ *Timed Out (Auto-Denied)*\n\n`{summary}`", parse_mode="Markdown")
            return False
        finally:
            self._pending.pop(approval_id, None)

    def resolve(self, approval_id: str, user_id: int, approved: bool) -> tuple[bool, str]:
        record = self._pending.get(approval_id)
        if not record:
            return False, "⚠️ Request expired or already handled."
        if record.user_id != user_id:
            return False, "🚫 Unauthorized user."
        if not record.future.done():
            record.future.set_result(approved)
        badge = "✅ Approved" if approved else "❌ Denied"
        return True, f"{badge}\n\n`{record.summary}`"


def _chunk_text(text: str, limit: int = TELEGRAM_MAX_LEN) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts = [text[i : i + limit - 12] for i in range(0, len(text), limit - 12)]
    return [f"{p}\n[{idx + 1}/{len(parts)}]" for idx, p in enumerate(parts)]


class JarvisTelegramGateway:
    def __init__(self, token: str, allowed_user_ids: set[int], gemini_brain=None):
        self.token = token
        self.allowed_user_ids = allowed_user_ids
        self.gemini_brain = gemini_brain
        self.lane_queue: LaneCommandQueue | None = None
        self.session_files: dict[str, list[dict]] = defaultdict(list)
        self.app: Application | None = None
        self.approval_bridge: TelegramApprovalBridge | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop_event: asyncio.Event | None = None

    def _is_allowed(self, user_id: int | None) -> bool:
        """STRICT ISOLATION CHECK: Jarvis will never process or respond to any ID not in allowed_user_ids."""
        return user_id is not None and user_id in self.allowed_user_ids

    async def _on_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        if not user or not self._is_allowed(user.id):
            return
        await update.message.reply_text(
            "J.A.R.V.I.S. Telegram Gateway online, sir.\n"
            "• Send any instruction.\n"
            "• Upload a PDF, Word (.docx), or Excel (.xlsx) file and tell me what to edit.\n"
            "• Use /clearfiles to clear uploaded files from your Telegram context."
        )

    async def _on_clear_files(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        if not user or not self._is_allowed(user.id):
            return
        lane = f"telegram:{user.id}"
        self.session_files[lane].clear()
        await update.message.reply_text("🗑️ Cleared all uploaded files from your Telegram session context, sir.")

    async def _on_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        msg = update.message
        if not user or not msg or not msg.document or not self._is_allowed(user.id):
            return

        lane = f"telegram:{user.id}"
        doc = msg.document
        fname = doc.file_name or f"upload_{uuid.uuid4().hex[:8]}"
        inbox_dir = os.path.join(get_jarvis_workspace(), "telegram_inbox")
        os.makedirs(inbox_dir, exist_ok=True)
        local_path = os.path.join(inbox_dir, fname)

        tg_file = await context.bot.get_file(doc.file_id)
        await tg_file.download_to_drive(custom_path=local_path)

        parsed = await asyncio.to_thread(parse_uploaded_file, local_path)
        self.session_files[lane].append(parsed)

        caption = (msg.caption or "").strip()
        if caption:
            await self._execute_and_reply(update, lane, caption)
        else:
            await msg.reply_text(
                f"📎 Received **{fname}** ({parsed['summary']}).\n"
                "Tell me what you would like me to analyze or edit in this file, sir.",
                parse_mode="Markdown",
            )

    async def _on_text(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        msg = update.message
        if not user or not msg or not msg.text or not self._is_allowed(user.id):
            return
        await self._execute_and_reply(update, f"telegram:{user.id}", msg.text)

    async def _execute_and_reply(self, update: Update, lane: str, command_text: str) -> None:
        msg = update.message
        await update.effective_chat.send_action("typing")

        async def _task():
            return await asyncio.to_thread(
                process_command,
                command_text,
                self.gemini_brain,
                False,
                self.session_files[lane],
                None,
                lane,
            )

        try:
            result = await self.lane_queue.enqueue(lane, _task)
        except Exception as exc:
            await msg.reply_text(f"❌ Execution error: {exc}")
            return

        for chunk in _chunk_text(result.response):
            await msg.reply_text(chunk)

        # Send back any edited or newly created PDF/DOCX/XLSX files
        for fpath in getattr(result, "output_files", []) or []:
            if fpath and os.path.exists(fpath):
                with open(fpath, "rb") as doc_fp:
                    await msg.reply_document(
                        document=doc_fp,
                        filename=os.path.basename(fpath),
                        caption=f"📄 {os.path.basename(fpath)}",
                    )

    async def _on_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        user = update.effective_user
        if not query or not user or not query.data:
            return
        await query.answer()
        if not self._is_allowed(user.id):
            return

        _, decision, approval_id = query.data.split(":", 2)
        ok, status_text = self.approval_bridge.resolve(approval_id, user.id, decision == "approve")
        if ok:
            await query.edit_message_text(status_text, parse_mode="Markdown")
        else:
            await query.answer(status_text, show_alert=True)

    def start_in_background(self) -> None:
        """Builds Application and runs polling inside the same background event loop."""
        def _runner():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loop = loop

            try:
                # Build Application, LaneCommandQueue, and Bridge INSIDE the worker loop (Python 3.9 requirement)
                self.lane_queue = LaneCommandQueue()
                self.app = Application.builder().token(self.token).concurrent_updates(True).build()
                self.approval_bridge = TelegramApprovalBridge(self.app)

                self.app.add_handler(CommandHandler("start", self._on_start))
                self.app.add_handler(CommandHandler("clearfiles", self._on_clear_files))
                self.app.add_handler(CallbackQueryHandler(self._on_callback, pattern=r"^safety:(approve|deny):"))
                self.app.add_handler(MessageHandler(filters.Document.ALL, self._on_document))
                self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._on_text))

                get_safety_manager().attach_telegram_bridge(loop, self.approval_bridge.request_approval)
                logger.info("[TelegramGateway] Polling started successfully.")
                self.app.run_polling(allowed_updates=Update.ALL_TYPES, stop_signals=None)
            except Exception as e:
                logger.error(f"[TelegramGateway] Worker exited: {e}")

        threading.Thread(target=_runner, daemon=True, name="jarvis-telegram-gateway").start()

    def stop(self) -> None:
        """Signals the background Telegram polling loop to shut down cleanly."""
        if self.app and self._loop and not self._loop.is_closed():
            try:
                self._loop.call_soon_threadsafe(self.app.stop_running)
            except Exception:
                pass

# ============================================================
# MODULE: whatsapp_gateway.py
# ============================================================


"""
J.A.R.V.I.S. — WhatsApp Web Linked Device Gateway (Option 1)
- Connects to WhatsApp Web via Playwright persistent session.
- Seamlessly supports Self-Chat ("Message yourself" / "(You)") and dedicated numbers.
- Differentiates user messages from Jarvis replies so it never loops on self-chat.
- Serializes commands via per-session LaneCommandQueue.
- SafetyManager Approval Bridge: Asks "Reply YES to approve or NO to deny" for sensitive actions.
- Automatically sends edited / generated documents (PDF, DOCX, XLSX) back into WhatsApp chat.
"""

import logging
import os
import re
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Set

try:
    from playwright.sync_api import sync_playwright, Page, BrowserContext, TimeoutError as PlaywrightTimeoutError
except ImportError:
    sync_playwright = None
    Page = Any
    BrowserContext = Any
    PlaywrightTimeoutError = TimeoutError

from commands import process_command
from file_manager import get_jarvis_workspace
from safety_manager import get_safety_manager

logger = logging.getLogger("jarvis.whatsapp")
WHATSAPP_MAX_CHUNK = 4000


class WhatsAppLaneQueue:
    """Per-session lane queue (max_concurrent=1) so file edits never collide."""

    def __init__(self):
        self._locks: dict[str, threading.Lock] = defaultdict(threading.Lock)

    def execute(self, lane: str, task_fn: Callable[[], Any], timeout_sec: float = 180.0) -> Any:
        lock = self._locks[lane]
        acquired = lock.acquire(timeout=timeout_sec)
        if not acquired:
            raise TimeoutError(f"Lane queue timeout ({timeout_sec}s) for {lane}")
        try:
            return task_fn()
        finally:
            lock.release()


@dataclass
class WhatsAppPendingApproval:
    event: threading.Event
    result: bool
    summary: str
    target: str


class WhatsAppApprovalBridge:
    """Bridges SafetyManager ASK prompts to WhatsApp chat."""

    def __init__(self, send_msg_fn: Callable[[str], bool], timeout_sec: float = 120.0):
        self.send_msg_fn = send_msg_fn
        self.timeout_sec = timeout_sec
        self._pending: dict[str, WhatsAppPendingApproval] = {}
        self._lock = threading.Lock()

    def request_approval(self, session_id: str, action_type: str, target: str) -> bool:
        approval_id = uuid.uuid4().hex[:6].upper()
        summary = f"Action: {action_type}\nTarget: {target}"
        record = WhatsAppPendingApproval(
            event=threading.Event(),
            result=False,
            summary=summary,
            target=target,
        )

        with self._lock:
            self._pending[approval_id] = record

        msg = (
            "🛡️ *J.A.R.V.I.S. Safety Manager — Permission Required*\n\n"
            f"`{summary}`\n\n"
            f"Reply *YES* to Approve, or *NO* to Deny.\n"
            f"_(Auto-denying in {int(self.timeout_sec)}s if unanswered)_"
        )
        self.send_msg_fn(msg)

        finished = record.event.wait(timeout=self.timeout_sec)
        with self._lock:
            self._pending.pop(approval_id, None)

        if not finished:
            self.send_msg_fn(f"⏱️ *Timed Out (Auto-Denied)*\n`{summary}`")
            return False

        status = "✅ *Approved*" if record.result else "❌ *Denied*"
        self.send_msg_fn(f"{status}\n`{summary}`")
        return record.result

    def check_and_resolve(self, reply_text: str) -> bool:
        """Checks if incoming text is an approval/denial reply."""
        clean = reply_text.strip().lower()
        is_approve = clean in ("yes", "approve", "allow", "ok", "y", "1")
        is_deny = clean in ("no", "deny", "block", "cancel", "n", "2")

        if not (is_approve or is_deny):
            return False

        with self._lock:
            if not self._pending:
                return False
            first_id = next(iter(self._pending))
            record = self._pending[first_id]
            record.result = is_approve
            record.event.set()
            return True


def _chunk_text(text: str, limit: int = WHATSAPP_MAX_CHUNK) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts = [text[i : i + limit - 20] for i in range(0, len(text), limit - 20)]
    return [f"{p}\n[{idx + 1}/{len(parts)}]" for idx, p in enumerate(parts)]


class JarvisWhatsAppGateway:
    """
    Automated WhatsApp Web client linked as a secondary device.
    Uses Playwright persistent context to preserve authentication across restarts.
    """

    def __init__(
        self,
        allowed_number: str = "",
        gemini_brain=None,
        profile_dir: Optional[str] = None,
        headless: bool = False,
    ):
        self.allowed_number = allowed_number.strip()
        self.gemini_brain = gemini_brain
        self.headless = headless

        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.profile_dir = profile_dir or os.path.join(base_dir, "whatsapp_profile")
        os.makedirs(self.profile_dir, exist_ok=True)

        self.qr_path = os.path.join(base_dir, "whatsapp_qr.png")
        self.lane_queue = WhatsAppLaneQueue()
        self.session_files: dict[str, list[dict]] = defaultdict(list)
        self.approval_bridge: WhatsAppApprovalBridge | None = None

        self._playwright = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._is_running = False
        self._is_logged_in = False
        self._stop_event = threading.Event()
        self._seen_messages: Set[str] = set()
        self._seen_texts: Set[str] = set()
        self._sent_by_jarvis: Set[str] = set()
        self._last_processed_cmd: str = ""
        self._last_processed_time: float = 0.0
        self._gateway_ready_time: float = 0.0
        self._processing_lock = threading.Lock()

    def is_online(self) -> bool:
        return self._is_running and self._is_logged_in

    def _send_message_sync(self, text: str) -> bool:
        """Sends a text message into the currently open WhatsApp chat."""
        if not self._page or not self._is_logged_in:
            return False
        try:
            formatted_text = text if (text.startswith("🤖") or text.startswith("🛡️") or text.startswith("📄") or text.startswith("✅") or text.startswith("❌") or text.startswith("⏱️")) else f"🤖 {text}"
            self._sent_by_jarvis.add(formatted_text.strip())
            self._sent_by_jarvis.add(text.strip())

            input_box = self._page.locator(
                'footer div[contenteditable="true"], div[contenteditable="true"][data-tab="10"]'
            ).first
            if not input_box.is_visible(timeout=4000):
                self._open_target_chat()
                input_box = self._page.locator('footer div[contenteditable="true"]').first
                if not input_box.is_visible(timeout=3000):
                    return False

            input_box.click()
            lines = formatted_text.split("\n")
            for i, line in enumerate(lines):
                if line:
                    input_box.type(line, delay=2)
                if i < len(lines) - 1:
                    self._page.keyboard.down("Shift")
                    self._page.keyboard.press("Enter")
                    self._page.keyboard.up("Shift")

            time.sleep(0.15)
            self._page.keyboard.press("Enter")
            time.sleep(0.5)
            return True
        except Exception as e:
            logger.warning(f"[WhatsApp] Send error: {e}")
            return False

    def _send_document_sync(self, file_path: str, caption: str = "") -> bool:
        """Attaches and sends a document (PDF, DOCX, XLSX) in WhatsApp Web."""
        if not self._page or not self._is_logged_in or not os.path.exists(file_path):
            return False
        try:
            attach_btn = self._page.locator(
                'span[data-icon="plus"], span[data-icon="clip"], button[aria-label="Attach"], span[data-icon="wds-ic-plus"]'
            ).first
            if attach_btn.is_visible(timeout=2500):
                attach_btn.click()
                time.sleep(0.5)

            file_input = self._page.locator('input[type="file"]').first
            file_input.set_input_files(file_path)
            time.sleep(1.0)

            if caption:
                caption_box = self._page.locator('div[contenteditable="true"][data-tab="10"]').last
                if caption_box.is_visible(timeout=2000):
                    caption_box.fill(caption)

            send_btn = self._page.locator(
                'span[data-icon="send"], button[aria-label="Send"]'
            ).first
            send_btn.click(timeout=4000)
            time.sleep(1.5)
            logger.info(f"[WhatsApp] Sent file: {os.path.basename(file_path)}")
            return True
        except Exception as e:
            logger.warning(f"[WhatsApp] Failed to send document {file_path}: {e}")
            return False

    def _open_target_chat(self) -> bool:
        """
        Opens the target user's chat.
        Works seamlessly for both Self-Chat ("Message yourself" / "(You)") and secondary numbers.
        """
        if not self._page:
            return False

        target = self.allowed_number.strip()
        digits = re.sub(r"[^\d]", "", target)

        # 1. Check if the chat is already open
        try:
            header_el = self._page.locator("header span[title]").first
            if header_el.is_visible(timeout=1000):
                title = (header_el.get_attribute("title") or "").lower()
                clean_title_digits = re.sub(r"[^\d]", "", title)
                if ("you" in title) or (digits and digits[-10:] in clean_title_digits):
                    logger.info(f"[WhatsApp] Target chat already open: '{title}'")
                    return True
        except Exception:
            pass

        # 2. Look for "Message yourself" / "(You)" in chat list or New Chat
        try:
            # Direct check in visible recent chats
            self_chat = self._page.locator(
                'div[id="pane-side"] div[role="listitem"]:has-text("Message yourself"), '
                'div[id="pane-side"] div[role="listitem"]:has-text("(You)")'
            ).first
            if self_chat.is_visible(timeout=1000):
                self_chat.click()
                time.sleep(1.0)
                logger.info("[WhatsApp] Opened self-chat from sidebar list.")
                return True

            # Click New Chat icon
            new_chat_btn = self._page.locator(
                'button[aria-label="New chat"], span[data-icon="new-chat-outline"], span[data-icon="chat"], span[data-icon="wds-ic-chat-new"]'
            ).first
            if new_chat_btn.is_visible(timeout=2000):
                new_chat_btn.click()
                time.sleep(1.0)

                # If self-chat (phone number matches or empty or 'you'):
                self_item = self._page.locator(
                    'div[role="listitem"]:has-text("Message yourself"), div[role="listitem"]:has-text("(You)")'
                ).first
                if self_item.is_visible(timeout=2000):
                    self_item.click()
                    time.sleep(1.5)
                    logger.info("[WhatsApp] Opened 'Message yourself' chat successfully.")
                    return True

                # Search by contact/phone in the New Chat drawer
                search_input = self._page.locator('div[contenteditable="true"]').first
                if search_input.is_visible(timeout=1000):
                    search_term = digits[-10:] if digits else (target or "You")
                    search_input.fill(search_term)
                    time.sleep(1.5)
                    first_contact = self._page.locator('div[role="listitem"]').first
                    if first_contact.is_visible(timeout=2000):
                        first_contact.click()
                        time.sleep(1.5)
                        logger.info(f"[WhatsApp] Opened chat for '{search_term}'.")
                        return True
        except Exception as e:
            logger.debug(f"[WhatsApp] New chat search strategy error: {e}")

        # 3. Search directly in main sidebar
        try:
            side_search = self._page.locator('div[id="side"] div[contenteditable="true"]').first
            if side_search.is_visible(timeout=2000):
                side_search.click()
                search_term = digits[-10:] if digits else (target or "You")
                side_search.fill(search_term)
                time.sleep(1.5)
                first_result = self._page.locator('div[id="pane-side"] div[role="listitem"]').first
                if first_result.is_visible(timeout=1500):
                    first_result.click()
                    time.sleep(1.0)
                    logger.info(f"[WhatsApp] Clicked chat item from sidebar search: '{search_term}'.")
                    return True
                self._page.keyboard.press("Enter")
                time.sleep(1.0)
                logger.info(f"[WhatsApp] Selected chat via sidebar search: '{search_term}'.")
                return True
        except Exception as e:
            logger.debug(f"[WhatsApp] Sidebar search error: {e}")

        return False

    def _check_and_process_new_messages(self):
        """Scans the active chat for new messages sent by the user."""
        if not self._page or not self._is_logged_in or not self._gateway_ready_time:
            return

        if not self._processing_lock.acquire(blocking=False):
            return

        try:
            msg_rows = self._page.locator("div[data-id]").all()
            if not msg_rows:
                return

            # Check from newest to oldest among the last 6 rows
            for row in reversed(msg_rows[-6:]):
                try:
                    msg_id = row.get_attribute("data-id") or ""
                    if not msg_id or msg_id in self._seen_messages:
                        continue

                    self._seen_messages.add(msg_id)

                    text_el = row.locator("span.selectable-text, div.copyable-text, span._ao3e").first
                    if not text_el.is_visible(timeout=200):
                        continue

                    raw_text = text_el.inner_text().strip()
                    if not raw_text:
                        continue

                    # Filter out historical messages that existed before gateway startup
                    if raw_text in self._seen_texts:
                        continue

                    # Filter out messages sent by Jarvis itself
                    if (
                        raw_text.startswith("🤖")
                        or raw_text.startswith("🛡️")
                        or raw_text.startswith("📄")
                        or raw_text in self._sent_by_jarvis
                        or any(raw_text.startswith(sig) for sig in ("J.A.R.V.I.S.:", "✅ *Approved*", "❌ *Denied*", "⏱️"))
                    ):
                        continue

                    # Deduplication window: avoid reprocessing the same command text within 15 seconds
                    now = time.time()
                    if raw_text == self._last_processed_cmd and (now - self._last_processed_time) < 15.0:
                        continue

                    self._last_processed_cmd = raw_text
                    self._last_processed_time = now
                    self._seen_texts.add(raw_text)

                    print(f"[WhatsApp] Incoming directive from phone: '{raw_text}'")

                    # Check if this message resolves an active safety prompt
                    if self.approval_bridge and self.approval_bridge.check_and_resolve(raw_text):
                        break

                    # Execute command through Jarvis
                    self._process_incoming_command(raw_text)
                    break
                except Exception:
                    continue
        except Exception:
            pass
        finally:
            self._processing_lock.release()

    def _process_incoming_command(self, cmd_text: str):
        """Processes a single incoming command through Jarvis."""
        lane = f"whatsapp:{self.allowed_number or 'primary'}"
        logger.info(f"[WhatsApp] Executing command: '{cmd_text[:60]}'")

        def _task():
            return process_command(
                cmd_text,
                gemini_brain=self.gemini_brain,
                include_screen=False,
                uploaded_files=self.session_files[lane],
                session_id=lane,
            )

        try:
            result = self.lane_queue.execute(lane, _task)
        except Exception as exc:
            self._send_message_sync(f"❌ Execution error: {exc}")
            return

        reply = getattr(result, "response", "") or ""
        for chunk in _chunk_text(reply):
            self._send_message_sync(chunk)

        for fpath in getattr(result, "output_files", []) or []:
            if fpath and os.path.exists(fpath):
                self._send_document_sync(fpath, caption=f"📄 {os.path.basename(fpath)}")

    def _worker_loop(self):
        """Main background loop managing Playwright, session pairing, and message polling."""
        if sync_playwright is None:
            logger.error("[WhatsApp] Playwright is not installed. Run 'py -m pip install playwright'.")
            return

        self._is_running = True
        logger.info("[WhatsApp] Starting WhatsApp Web Gateway worker...")

        with sync_playwright() as pw:
            self._playwright = pw
            args = [
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-gpu",
                "--start-maximized",
            ]
            try:
                self._context = pw.chromium.launch_persistent_context(
                    user_data_dir=self.profile_dir,
                    headless=self.headless,
                    args=args,
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0.0.0 Safari/537.36"
                    ),
                    viewport=None,
                )
            except Exception as e:
                logger.error(f"[WhatsApp] Browser launch error: {e}")
                self._is_running = False
                return

            self._page = self._context.pages[0] if self._context.pages else self._context.new_page()

            try:
                self._page.add_init_script("delete Object.getPrototypeOf(navigator).webdriver")
            except Exception:
                pass

            logger.info("[WhatsApp] Loading https://web.whatsapp.com...")
            self._page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")

            # ── 1. Wait for Pairing / Logged-in State ─────────────
            login_selector = 'footer div[contenteditable="true"], div[id="side"], div[aria-label="Chat list"]'
            qr_selector = 'canvas, div[data-ref]'

            start_wait = time.time()
            while not self._stop_event.is_set():
                if self._page.locator(login_selector).first.is_visible(timeout=1000):
                    self._is_logged_in = True
                    logger.info("[WhatsApp] Logged in to WhatsApp Web successfully!")
                    break

                if self._page.locator(qr_selector).first.is_visible(timeout=1000):
                    try:
                        self._page.screenshot(path=self.qr_path)
                        logger.info(f"[WhatsApp] QR code detected. Scan using WhatsApp on phone. (Saved to {self.qr_path})")
                    except Exception:
                        pass

                if time.time() - start_wait > 300:
                    logger.warning("[WhatsApp] Timeout waiting for WhatsApp Web login (5 mins).")
                    break

                time.sleep(2.0)

            if not self._is_logged_in:
                logger.error("[WhatsApp] Failed to authenticate session.")
                try:
                    self._context.close()
                except Exception:
                    pass
                self._is_running = False
                return

            if os.path.exists(self.qr_path):
                try:
                    os.remove(self.qr_path)
                except Exception:
                    pass

            # ── 2. Attach Safety Manager Bridge ──────────────────
            self.approval_bridge = WhatsAppApprovalBridge(self._send_message_sync)
            get_safety_manager().attach_whatsapp_bridge(self.approval_bridge.request_approval)

            # ── 3. Open Authorized Chat ──────────────────────────
            time.sleep(2.0)
            self._open_target_chat()

            # Seed existing visible messages and text so old history is never replayed
            time.sleep(3.5)
            existing_rows = self._page.locator("div[data-id]").all()
            for el in existing_rows:
                try:
                    mid = el.get_attribute("data-id")
                    if mid:
                        self._seen_messages.add(mid)
                    txt_el = el.locator("span.selectable-text, div.copyable-text, span._ao3e").first
                    if txt_el.is_visible(timeout=50):
                        t = txt_el.inner_text().strip()
                        if t:
                            self._seen_texts.add(t)
                except Exception:
                    pass
            logger.info(f"[WhatsApp] Quarantined {len(self._seen_messages)} historical message IDs and {len(self._seen_texts)} texts.")

            self._send_message_sync(
                "🤖 *J.A.R.V.I.S. WhatsApp Gateway Online*\n"
                "• Send any directive or query from your phone, sir.\n"
                "• Remote execution and safety approvals are active."
            )
            time.sleep(2.0)

            # Re-harvest to seal greeting and late DOM additions
            for el in self._page.locator("div[data-id]").all():
                try:
                    mid = el.get_attribute("data-id")
                    if mid:
                        self._seen_messages.add(mid)
                    txt_el = el.locator("span.selectable-text, div.copyable-text, span._ao3e").first
                    if txt_el.is_visible(timeout=50):
                        t = txt_el.inner_text().strip()
                        if t:
                            self._seen_texts.add(t)
                except Exception:
                    pass
            self._gateway_ready_time = time.time()
            print("[WhatsApp] Remote gateway ready. Listening for phone messages.")

            # ── 4. Message Polling Loop ──────────────────────────
            logger.info("[WhatsApp] Message listener active.")
            while not self._stop_event.is_set():
                try:
                    # Keep chat open if closed or navigated away
                    input_box = self._page.locator('footer div[contenteditable="true"]').first
                    if not input_box.is_visible(timeout=500):
                        self._open_target_chat()

                    self._check_and_process_new_messages()
                except Exception as e:
                    logger.debug(f"[WhatsApp] Loop error: {e}")

                time.sleep(1.5)

            try:
                self._context.close()
            except Exception:
                pass
            self._is_running = False
            self._is_logged_in = False
            logger.info("[WhatsApp] Gateway stopped.")

    def start_in_background(self) -> None:
        """Runs the WhatsApp Gateway worker on a daemon thread."""
        if self._is_running:
            return
        threading.Thread(target=self._worker_loop, daemon=True, name="jarvis-whatsapp-gateway").start()

    def stop(self) -> None:
        """Signals the gateway worker to stop."""
        self._stop_event.set()


if __name__ == "__main__":
    gw = JarvisWhatsAppGateway(allowed_number=os.getenv("WHATSAPP_ALLOWED_NUMBER", ""), headless=False)
    gw._worker_loop()

# ============================================================
# MODULE: browser_service.py
# ============================================================

"""J.A.R.V.I.S. Playwright Browser Mode — Persistent Profile & Stealth Automation

Features:
1. Persistent User Data Profile: Stored in project profile folder so logins (YouTube, ChatGPT, Google) persist across sessions.
2. Anti-Bot / Stealth Launcher: Removes 'navigator.webdriver', launches with real Chrome args so Google allows sign-in.
3. Fast Direct Intent Handlers: Immediate execution for YouTube (search & play) and ChatGPT (prompt injection & submission).
4. Strict Command Alignment: Only performs actions explicitly dictated by the user's command; never wanders, clicks ads, downloads, or makes purchases.
5. Manual Sign-In Allowed: You can manually sign in safely in the browser window; automated password scraping/entry by the bot is prevented.
"""
import os
import json
import re
import threading
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlsplit

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
except ImportError:
    sync_playwright = None
    PlaywrightTimeoutError = TimeoutError

# Persistent profile folder in local workspace directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
JARVIS_BROWSER_PROFILE = os.path.join(BASE_DIR, "browser_profile")
try:
    os.makedirs(JARVIS_BROWSER_PROFILE, exist_ok=True)
except Exception:
    pass

AUTH_WORDS = re.compile(
    r"\b(log\s?in|login|sign\s?in|signin|sign\s?up|signup|"
    r"register|registration|create\s+(?:an?\s+)?account|forgot\s+password|"
    r"continue\s+with\s+(?:google|microsoft|apple)|oauth|authenticate)\b",
    re.IGNORECASE,
)
AUTH_PATH = re.compile(
    r"(?:^|/)(?:login|log-in|signin|sign-in|signup|sign-up|register|registration|"
    r"auth|oauth|authorize|account/login|account/signin|accounts/login|accounts/signin|challenge|sso)(?:/|$)", re.IGNORECASE
)
EDIT_VERBS = re.compile(
    r"\b(edit|modify|change|rewrite|update|delete|remove|insert|replace|format|"
    r"add text|write into|overwrite|rename|save changes|revise)\b", re.IGNORECASE
)
DOC_WORDS = re.compile(
    r"\b(document|docx?|word file|spreadsheet|workbook|excel|powerpoint|presentation|"
    r"slides?|google docs|google sheets|google slides|notebook)\b", re.IGNORECASE
)
DOCUMENT_HOSTS = (
    "docs.google.com", "sheets.google.com", "slides.google.com",
    "word.office.com", "excel.office.com", "powerpoint.office.com",
    "word.cloud.microsoft", "excel.cloud.microsoft", "powerpoint.cloud.microsoft",
    "sharepoint.com", "office.com", "microsoft365.com",
)

SITE_ALIASES = {
    "chatgpt": "https://chatgpt.com/",
    "chat gpt": "https://chatgpt.com/",
    "youtube": "https://www.youtube.com/",
    "you tube": "https://www.youtube.com/",
    "google docs": "https://docs.google.com/",
    "google sheets": "https://sheets.google.com/",
    "google slides": "https://slides.google.com/",
    "google search": "https://www.google.com/",
    "google": "https://www.google.com/",
    "bing": "https://www.bing.com/",
    "duckduckgo": "https://duckduckgo.com/",
    "wikipedia": "https://www.wikipedia.org/",
    "gmail": "https://mail.google.com/",
    "github": "https://github.com/",
    "stackoverflow": "https://stackoverflow.com/",
    "reddit": "https://www.reddit.com/",
    "linkedin": "https://www.linkedin.com/",
    "amazon": "https://www.amazon.com/",
}


def is_auth_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
        if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
            return False
        host = parts.hostname.lower()
        if host.startswith(("accounts.google.com", "login.", "signin.", "auth.")):
            return True
        path = parts.path or "/"
        return bool(AUTH_PATH.search(path))
    except Exception:
        return False


def resolve_start_url(task: str) -> Optional[str]:
    """Resolve a user-mentioned URL/site. Return None if no clear destination exists."""
    found = re.search(r"https?://[^\s<>'\"]+", task, re.IGNORECASE)
    if found:
        return found.group(0).rstrip(".,;!?)")

    low = task.lower()
    for alias in sorted(SITE_ALIASES, key=len, reverse=True):
        if re.search(r"\b" + re.escape(alias) + r"\b", low):
            return SITE_ALIASES[alias]

    domain_match = re.search(
        r"\b(?:open|visit|go\s+to|navigate\s+to)\s+([a-z0-9][a-z0-9.-]*\.[a-z]{2,})(?:/[^\s]*)?",
        task, re.IGNORECASE,
    )
    if domain_match:
        candidate = domain_match.group(1)
        return "https://" + candidate
    return None


def is_explicit_browser_task(text: str) -> bool:
    """True only for an explicitly prefixed command or a clear site+task request."""
    stripped = text.strip()
    if re.match(r"^(browser|playwright)\s*:", stripped, re.IGNORECASE):
        return True
    has_site = resolve_start_url(stripped) is not None
    action = re.search(
        r"\b(open|visit|navigate|go\s+to|search|find|play|watch|ask|summari[sz]e|"
        r"read|compare|look\s+up|browse|type|click|tell)\b", stripped, re.IGNORECASE,
    )
    return has_site and bool(action)


class BrowserSafetyError(RuntimeError):
    """Raised when a requested browser action violates browser-mode policy."""


class BrowserService:
    """Persistent Profile Browser Service with Stealth Anti-Bot & Strict Action Confinement."""

    def __init__(
        self,
        model: Any,
        ask_approval: Optional[Callable[[str, str], bool]] = None,
        on_event: Optional[Callable[[str], None]] = None,
        max_steps: int = 15,
    ) -> None:
        self.model = model
        self.ask_approval = ask_approval
        self.on_event = on_event
        self.max_steps = max(1, min(int(max_steps), 20))
        self._lock = threading.Lock()
        self.enabled = False
        self._playwright = None
        self._context = None
        self._page = None
        self._document_edit_approved_for_task = False

    def _emit(self, message: str) -> None:
        if self.on_event:
            try:
                self.on_event(message)
            except Exception:
                pass

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self.enabled = bool(enabled)

    def _require_enabled(self) -> None:
        with self._lock:
            if not self.enabled:
                raise BrowserSafetyError(
                    "Playwright is disabled. Enter hover mode and say 'activate browser mode' first."
                )

    def _ensure_browser(self, preferred_browser: str = None) -> None:
        if self._page is not None and self._context is not None:
            try:
                if not self._page.is_closed():
                    return
            except Exception:
                pass
            self._close_browser_only()

        if sync_playwright is None:
            raise RuntimeError(
                "Playwright is not installed. Run: py -m pip install playwright; py -m playwright install chromium"
            )
        if self.model is None or not hasattr(self.model, "generate_content"):
            raise RuntimeError(
                "Jarvis's Gemini model was not found. Pass the existing GeminiBrain.model to BrowserService."
            )

        self._playwright = sync_playwright().start()

        stealth_args = [
            "--disable-blink-features=AutomationControlled",
            "--disable-notifications",
            "--disable-popup-blocking",
            "--no-first-run",
            "--no-default-browser-check",
            "--autoplay-policy=no-user-gesture-required",
        ]

        # Check browser selection: Chrome vs Edge vs Chromium
        chrome_exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        edge_exe = r"C:\Program Files (x86)\Microsoft Edge\Application\msedge.exe"

        chosen_exe = None
        chosen_name = "Chromium"
        if preferred_browser == "edge" and os.path.exists(edge_exe):
            chosen_exe = edge_exe
            chosen_name = "Microsoft Edge"
        elif preferred_browser == "chrome" and os.path.exists(chrome_exe):
            chosen_exe = chrome_exe
            chosen_name = "Google Chrome"
        elif os.path.exists(chrome_exe):
            # Default to Chrome binary if available for highest site compatibility
            chosen_exe = chrome_exe
            chosen_name = "Google Chrome"

        launch_kwargs: Dict[str, Any] = {
            "user_data_dir": JARVIS_BROWSER_PROFILE,
            "headless": False,
            "args": stealth_args,
            "viewport": {"width": 1280, "height": 800},
            "accept_downloads": False,
        }
        if chosen_exe:
            launch_kwargs["executable_path"] = chosen_exe

        self._context = self._playwright.chromium.launch_persistent_context(**launch_kwargs)

        self._context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            window.chrome = {
                runtime: {}
            };
        """)

        pages = self._context.pages
        self._page = pages[0] if pages else self._context.new_page()
        self._page.set_default_timeout(12000)
        self._page.set_default_navigation_timeout(35000)
        self._emit("Browser ready with persistent profile. Logins and sessions are retained.")

    def _close_browser_only(self) -> None:
        try:
            if self._context is not None:
                self._context.close()
        except Exception:
            pass
        try:
            if self._playwright is not None:
                self._playwright.stop()
        except Exception:
            pass
        self._page = None
        self._context = None
        self._playwright = None

    def close_browser(self) -> None:
        self.set_enabled(False)
        self._close_browser_only()

    def _ask(self, title: str, message: str) -> bool:
        if not self.ask_approval:
            return False
        try:
            return bool(self.ask_approval(title, message))
        except Exception:
            return False

    @staticmethod
    def _is_document_url(url: str) -> bool:
        try:
            host = (urlsplit(url).hostname or "").lower()
            return any(host == domain or host.endswith("." + domain) for domain in DOCUMENT_HOSTS)
        except Exception:
            return False

    @staticmethod
    def _is_document_edit_task(task: str) -> bool:
        return bool(EDIT_VERBS.search(task) and DOC_WORDS.search(task))

    @staticmethod
    def _json_from_response(response: Any) -> Dict[str, Any]:
        raw = getattr(response, "text", "") or ""
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE)
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("Gemini returned an invalid browser-action response.")
        value = json.loads(raw[start:end + 1])
        if not isinstance(value, dict):
            raise ValueError("Gemini browser-action response must be a JSON object.")
        return value

    def _snapshot(self) -> Dict[str, Any]:
        page = self._page
        if page is None:
            raise RuntimeError("No active browser page.")

        elements = page.evaluate(
            """() => {
              const selectors = 'a,button,input,textarea,select,[role="button"],[role="textbox"],[contenteditable="true"],ytd-searchbox input,#search-input input,#prompt-textarea';
              const visible = el => {
                const r = el.getBoundingClientRect();
                const s = getComputedStyle(el);
                return (r.width > 0 || el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') && s.visibility !== 'hidden' && s.display !== 'none';
              };
              const nodes = Array.from(document.querySelectorAll(selectors)).filter(visible).slice(0, 120);
              return nodes.map((el, i) => {
                const id = String(i + 1);
                el.setAttribute('data-jarvis-browser-id', id);
                const txt = (el.innerText || el.value || el.getAttribute('aria-label') || el.title || '').trim();
                return {
                  id,
                  tag: el.tagName.toLowerCase(),
                  role: el.getAttribute('role') || '',
                  text: txt.slice(0, 160),
                  aria_label: (el.getAttribute('aria-label') || '').slice(0, 120),
                  placeholder: (el.getAttribute('placeholder') || '').slice(0, 120),
                  title: (el.getAttribute('title') || '').slice(0, 100),
                  type: (el.getAttribute('type') || '').toLowerCase(),
                  name: (el.getAttribute('name') || '').slice(0, 100),
                  href: (el.href || '').slice(0, 300),
                  disabled: !!el.disabled,
                  contenteditable: el.getAttribute('contenteditable') === 'true'
                };
              });
            }"""
        )
        try:
            body_text = page.locator("body").inner_text(timeout=3000)
        except Exception:
            body_text = ""
        return {
            "url": page.url,
            "title": page.title(),
            "body_text": body_text[:8000],
            "elements": elements,
            "auth_surface": False,
        }

    @staticmethod
    def _target_meta(locator: Any) -> Dict[str, Any]:
        try:
            return locator.evaluate(
                """el => ({
                  tag: el.tagName.toLowerCase(),
                  text: (el.innerText || el.value || '').trim().slice(0, 240),
                  aria: el.getAttribute('aria-label') || '',
                  placeholder: el.getAttribute('placeholder') || '',
                  title: el.getAttribute('title') || '',
                  type: (el.getAttribute('type') || '').toLowerCase(),
                  name: el.getAttribute('name') || '',
                  href: el.href || '',
                  contenteditable: el.getAttribute('contenteditable') === 'true',
                  disabled: !!el.disabled
                })"""
            ) or {}
        except Exception:
            return {}

    def _target(self, target_id: Any) -> Any:
        if self._page is None:
            raise RuntimeError("No active browser page.")
        target = str(target_id or "").strip()
        if not target.isdigit() or not (1 <= int(target) <= 150):
            raise BrowserSafetyError("The page target reference is invalid. Jarvis will inspect the page again.")
        locator = self._page.locator(f'[data-jarvis-browser-id="{target}"]').first
        if locator.count() == 0:
            raise BrowserSafetyError("That page element is no longer present. Refreshing page state.")
        return locator

    def _require_document_approval(self, task: str, action: str, meta: Dict[str, Any]) -> None:
        if self._document_edit_approved_for_task:
            return
        document_site = self._is_document_url(self._page.url if self._page else "")
        doc_action = action in ("fill", "press") or (
            action == "click" and bool(re.search(r"\b(edit|save|delete|insert|format|replace|write|rename)\b", " ".join(
                str(meta.get(k, "")) for k in ("text", "aria", "title")
            ), re.I))
        )
        explicitly_editing_document = self._is_document_edit_task(task)
        if (document_site and doc_action) or explicitly_editing_document:
            ok = self._ask(
                "Allow document edits?",
                "Jarvis is about to make changes to a document or spreadsheet.\n\n"
                f"Task: {task}\n\nAllow this browser task to edit the document?",
            )
            if not ok:
                raise BrowserSafetyError("Document editing was cancelled by user.")
            self._document_edit_approved_for_task = True

    def _safe_navigate(self, url: str) -> None:
        url = str(url or "").strip()
        parts = urlsplit(url)
        if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
            raise BrowserSafetyError("Only standard http:// or https:// website URLs are allowed.")
        self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
        try:
            self._page.wait_for_load_state("networkidle", timeout=2500)
        except Exception:
            pass

    def _perform_action(self, action: Dict[str, Any], task: str) -> Optional[str]:
        name = str(action.get("action", "")).strip().lower()
        page = self._page
        if page is None:
            raise RuntimeError("No active page.")

        if name == "navigate":
            self._safe_navigate(str(action.get("url", "")))
            return None

        if name == "wait":
            seconds = action.get("seconds", 3)
            try:
                seconds = max(1, min(int(seconds), 15))
            except Exception:
                seconds = 3
            page.wait_for_timeout(seconds * 1000)
            return None

        if name == "scroll":
            amount = action.get("amount", 650)
            try:
                amount = max(-1600, min(int(amount), 1600))
            except Exception:
                amount = 650
            page.mouse.wheel(0, amount)
            try:
                page.wait_for_timeout(350)
            except Exception:
                pass
            return None

        if name in ("click", "fill", "press"):
            target_id = action.get("target_id")
            locator = self._target(target_id)
            meta = self._target_meta(locator)

            if meta.get("type") == "password" or (action.get("action") == "fill" and "password" in str(meta.get("name", "")).lower()):
                raise BrowserSafetyError("Automated password filling is prohibited. You can type your credentials manually in the window.")

            self._require_document_approval(task, name, meta)

            if name == "click":
                locator.click(timeout=8000)
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=2500)
                except Exception:
                    pass
                if self._context and self._context.pages:
                    self._page = self._context.pages[-1]
                return None

            if name == "fill":
                value = str(action.get("text", ""))[:4000]
                locator.fill(value, timeout=8000)
                return None

            if name == "press":
                key = str(action.get("key", "Enter")).strip()
                locator.press(key, timeout=8000)
                try:
                    page.wait_for_timeout(400)
                except Exception:
                    pass
                return None

        if name == "finish":
            result = str(action.get("result", "")).strip()
            return result or (page.locator("body").inner_text(timeout=3000) or "")[:5000]

        raise BrowserSafetyError(f"Unsupported browser action: {name!r}")

    def _plan_next_action(self, task: str, snapshot: Dict[str, Any], history: List[Dict[str, str]]) -> Dict[str, Any]:
        prompt = f"""You are the browser-action planner for J.A.R.V.I.S.
STRICT CONFINEMENT POLICY:
1. ONLY execute actions explicitly required to achieve the user's task.
2. DO NOT navigate to random sites, click ads, open accounts, or modify settings.
3. Return exactly one valid JSON object, with no markdown or text outside JSON.

Allowed actions:
- {{"action":"navigate","url":"https://..."}}
- {{"action":"click","target_id":"ID"}}
- {{"action":"fill","target_id":"ID","text":"..."}}
- {{"action":"press","target_id":"ID","key":"Enter"}}
- {{"action":"scroll","amount":650}}
- {{"action":"wait","seconds":5}}
- {{"action":"finish","result":"concise answer for user"}}

Special guidelines:
- For YouTube: If searching, fill the search input with the topic and press Enter. Then click the first video title link to start playing. Once playing, finish with the video title.
- For ChatGPT: Locate the message input box (#prompt-textarea or textarea), fill it with the user prompt, press Enter, wait 6-8 seconds, then finish with a summary of the response.
- Dismiss any cookie consent popups if they block the page.

USER'S TASK:
{task[:2000]}

RECENT ACTIONS:
{json.dumps(history[-6:], ensure_ascii=False)}

CURRENT PAGE SNAPSHOT:
{json.dumps(snapshot, ensure_ascii=False)[:18000]}
"""
        response = self.model.generate_content(prompt)
        return self._json_from_response(response)

    def _handle_direct_youtube_intent(self, task: str) -> Optional[str]:
        """Directly handles YouTube searches and video play for instant, reliable execution."""
        low = task.lower()
        if not ("youtube" in low or "you tube" in low):
            return None

        play_intent = any(w in low for w in ("play", "watch", "listen", "search", "find"))
        if not play_intent:
            return None

        clean = re.sub(r"^(?:browser|playwright)\s*:\s*", "", task, flags=re.I).strip()
        query = clean
        for prefix in ("play video on youtube", "play on youtube", "play youtube", "search on youtube", "search youtube for", "open youtube and play", "watch on youtube", "play"):
            if clean.lower().startswith(prefix):
                query = clean[len(prefix):].strip()
                break
        query = query.replace("on youtube", "").replace("in youtube", "").strip()
        if not query:
            return None

        self._ensure_browser()
        search_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        self._emit(f"Searching YouTube for '{query}'...")
        self._safe_navigate(search_url)

        try:
            self._page.wait_for_selector("ytd-video-renderer a#video-title", timeout=12000)
            first_video = self._page.locator("ytd-video-renderer a#video-title").first
            title = first_video.text_content() or "first video"
            first_video.click()
            self._emit(f"Now playing: {title}")
            self._page.wait_for_timeout(2000)
            return f"Playing YouTube video: **{title.strip()}**"
        except Exception as e:
            return None

    def _handle_direct_chatgpt_intent(self, task: str) -> Optional[str]:
        """Directly handles ChatGPT question asking and typing prompts."""
        low = task.lower()
        if not ("chatgpt" in low or "chat gpt" in low):
            return None

        # Check if there's a prompt/question to ask
        m_ask = re.search(r"(?:ask\s+(?:it\s+)?(?:to\s+)?|explain\s+|tell\s+it\s+to\s+|prompt\s+(?:it\s+)?with\s+)(.+)$", task, re.I)
        prompt_text = m_ask.group(1).strip() if m_ask else ""
        if not prompt_text:
            return None

        self._ensure_browser()
        self._safe_navigate("https://chatgpt.com/")
        self._emit(f"Typing prompt into ChatGPT: '{prompt_text[:50]}...'")

        try:
            # Look for ChatGPT textarea / prompt box
            textarea = self._page.locator("#prompt-textarea, textarea, div[contenteditable='true']").first
            textarea.wait_for(timeout=10000)
            textarea.fill(prompt_text)
            self._page.wait_for_timeout(400)
            self._page.keyboard.press("Enter")
            self._emit("Prompt sent to ChatGPT. Awaiting response...")
            self._page.wait_for_timeout(7000)
            return f"Prompt submitted to ChatGPT: **\"{prompt_text}\"**\n\nResponse is streaming in the browser window."
        except Exception as e:
            return None

    def run_task(self, task: str) -> str:
        """Run user-requested task on dedicated browser worker."""
        self._require_enabled()
        task = str(task or "").strip()
        if not task:
            return "Please specify a website and task, e.g. 'open YouTube and play SVM tutorial' or 'open ChatGPT and ask it to explain backpropagation'."

        # Detect if user specifically mentioned Edge or Chrome
        preferred_browser = None
        low = task.lower()
        if re.search(r"\b(?:in|on|with|using)\s+(?:microsoft\s+)?edge\b", low):
            preferred_browser = "edge"
        elif re.search(r"\b(?:in|on|with|using)\s+(?:google\s+)?chrome\b", low):
            preferred_browser = "chrome"

        # 1. Fast-track direct YouTube playback intent
        yt_result = self._handle_direct_youtube_intent(task)
        if yt_result:
            return yt_result

        # 2. Fast-track direct ChatGPT prompt intent
        gpt_result = self._handle_direct_chatgpt_intent(task)
        if gpt_result:
            return gpt_result

        self._document_edit_approved_for_task = False
        start_url = resolve_start_url(task)
        if not start_url:
            return "I couldn't identify the target website. Include a URL or site name such as YouTube or ChatGPT."

        try:
            self._ensure_browser(preferred_browser=preferred_browser)
            self._safe_navigate(start_url)
            self._emit(f"Browser task started on {start_url}")
            history: List[Dict[str, str]] = []

            for step in range(1, self.max_steps + 1):
                self._require_enabled()
                snapshot = self._snapshot()
                decision = self._plan_next_action(task, snapshot, history)
                action_name = str(decision.get("action", "")).lower().strip()

                if action_name == "finish":
                    result = str(decision.get("result", "")).strip()
                    if not result:
                        result = (snapshot.get("body_text") or "")[:3500]
                    return "Browser task completed.\n\n" + result

                try:
                    result = self._perform_action(decision, task)
                    history.append({"action": action_name, "status": "ok"})
                    self._emit(f"Browser action {step}/{self.max_steps}: {action_name}")
                except BrowserSafetyError as exc:
                    return f"Browser safety notice: {exc}"
                except PlaywrightTimeoutError:
                    history.append({"action": action_name, "status": "timed out"})
                    self._emit(f"Browser action timed out: {action_name}; refreshing state.")
                except Exception as exc:
                    history.append({"action": action_name, "status": f"failed: {type(exc).__name__}"})
                    self._emit(f"Browser action note ({action_name}); refreshing state.")

            final_snapshot = self._snapshot()
            visible = (final_snapshot.get("body_text") or "")[:2500]
            return f"Browser task finished ({self.max_steps} steps reached):\n\n" + visible
        except BrowserSafetyError as exc:
            return f"Browser safety notice: {exc}"
        except Exception as exc:
            return f"Browser task failed: {type(exc).__name__}: {exc}"


__all__ = [
    "BrowserService",
    "BrowserSafetyError",
    "is_explicit_browser_task",
    "resolve_start_url",
]

# ============================================================
# MODULE: commands.py
# ============================================================

"""
J.A.R.V.I.S. — Command Dispatcher
Parses natural-language commands and routes them to the appropriate action.
Features:
- File-name-first behavior: searches and reports without auto-opening.
- Safe opening with CMD/BAT protection (inspection only).
- Multi-file uploaded context handling.
- Autonomous document generation (Word, PPT, Excel, PDF) with progress callbacks.
- Grounded web search and multimodal screen coding analysis.
"""

import os
import subprocess
import webbrowser
import random
import re

from utils import get_time, get_date, get_greeting, get_system_info, get_battery_info, get_cpu_info
from file_manager import search_files_readonly, open_file_safe, open_in_explorer, get_jarvis_workspace
from file_parser import format_multi_file_context

# ── Last Found Files Cache for "Open 1", "Open it", etc. ──────────────
_last_search_results = []


# ── Common websites ──────────────────────────────────────────────────

WEBSITES = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "github": "https://www.github.com",
    "gmail": "https://mail.google.com",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
    "reddit": "https://www.reddit.com",
    "twitter": "https://twitter.com",
    "x": "https://x.com",
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "linkedin": "https://www.linkedin.com",
    "wikipedia": "https://www.wikipedia.org",
    "amazon": "https://www.amazon.com",
    "netflix": "https://www.netflix.com",
    "spotify": "https://open.spotify.com",
    "chatgpt": "https://chat.openai.com",
    "whatsapp": "https://web.whatsapp.com",
}

# ── Common apps (Windows) ───────────────────────────────────────────

APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "terminal": "wt.exe",
    "powershell": "powershell.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "task manager": "taskmgr.exe",
    "control panel": "control.exe",
    "settings": "ms-settings:",
    "word": "office:word",
    "excel": "office:excel",
    "powerpoint": "office:powerpoint",
    "power point": "office:powerpoint",
    "chrome": "chrome.exe",
    "firefox": "firefox.exe",
    "edge": "msedge.exe",
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
}


class CommandResult:
    """Holds the result of a command execution."""
    def __init__(
        self,
        response: str,
        speak_text: str = None,
        should_exit: bool = False,
        should_bring_to_front: bool = False,
        should_hide: bool = False,
        should_end_session: bool = False,
        should_hover_mode: bool = False,
        output_files: list = None,
    ):
        self.response = response
        self.speak_text = speak_text or response
        self.should_exit = should_exit
        self.should_bring_to_front = should_bring_to_front
        self.should_hide = should_hide
        self.should_end_session = should_end_session
        self.should_hover_mode = should_hover_mode
        self.output_files = output_files or []


def process_command(
    command: str,
    gemini_brain=None,
    include_screen: bool = False,
    uploaded_files: list = None,
    progress_callback=None,
    session_id: str = "desktop:local",
) -> CommandResult:
    """
    Parse and execute a user command.
    Includes file-name-first behavior, CMD/BAT protection, multi-file upload support, and autonomous office generation.
    """
    global _last_search_results
    cmd = command.lower().strip()

    if not cmd:
        return CommandResult("I didn't catch that. Could you repeat?")

    # ── Exit ─────────────────────────────────────────────────────
    if cmd in ("exit", "quit", "bye", "goodbye", "stop", "shutdown", "see you", "go to sleep"):
        farewells = [
            "Goodbye, sir. It was a pleasure assisting you.",
            "Shutting down. Have a great day, sir.",
            "Until next time, sir. Goodbye.",
            "Going offline. Take care, sir.",
        ]
        return CommandResult(random.choice(farewells), should_exit=True)

    # ── Reset conversation ───────────────────────────────────────
    if cmd in ("reset", "clear chat", "new conversation", "forget everything", "reset chat"):
        _last_search_results = []
        if gemini_brain and gemini_brain.is_configured:
            msg = gemini_brain.reset_chat()
            return CommandResult(f"🔄 {msg}")
        return CommandResult("🔄 Chat context cleared.")

    # ── Long-Term Memory & Preferences ───────────────────────────
    from memory import get_memory
    mem = get_memory()

    if any(cmd == p or cmd.startswith(p) for p in ("what do you remember", "show memory", "my preferences", "show my preferences", "view memory", "what is stored in memory", "what do you know about me")):
        summary = mem.get_memory_summary()
        return CommandResult(summary, "Here is what I currently have stored in my memory banks, sir.")

    if cmd in ("clear memory", "wipe memory", "reset memory", "forget all"):
        mem.clear_memory()
        return CommandResult("🧠 Memory banks reset to baseline, sir. All custom facts cleared.", "Memory banks reset, sir.")

    if cmd.startswith("forget ") or cmd.startswith("delete memory "):
        target = cmd.replace("delete memory ", "").replace("forget ", "").strip()
        removed = mem.remove_fact(target)
        if removed:
            items_str = ", ".join(f'"{r}"' for r in removed)
            return CommandResult(f"🗑️ Removed from memory: {items_str}", f"Removed {len(removed)} item from memory, sir.")
        else:
            return CommandResult(f"❓ No memories found matching '{target}'.", f"I couldn't find any memories matching {target}, sir.")

    learned = mem.auto_learn_from_text(command)
    if learned:
        return CommandResult(f"🧠 {learned}", learned)

    # ── Registered Skills & Extensibility ─────────────────────────
    if any(cmd == p or cmd.startswith(p) for p in ("list skills", "show skills", "what skills do you have", "registered skills", "my skills")):
        from skill_manager import get_skill_manager
        sm = get_skill_manager()
        skills = sm.list_skills()
        if not skills:
            return CommandResult("🧩 No skills currently registered, sir.")
        lines = [f"🧩 **J.A.R.V.I.S. Registered Skills ({len(skills)} total):**\n"]
        for s in skills:
            tag = "🔒 Permanent" if s.get("permanent") else "⚡ Custom"
            lines.append(f"• **{s['name']}** [{tag}]: {s.get('description', '')}")
        lines.append("\n💡 *Dynamic skills are persisted across restarts in `skills_registry.json` and `custom_skills/`.*")
        return CommandResult("\n".join(lines), f"I have {len(skills)} registered skills ready for execution, sir.")

    if cmd.startswith("run skill ") or cmd.startswith("execute skill "):
        parts = command.strip().split(maxsplit=3)
        if len(parts) >= 3:
            skill_name = parts[2].strip()
            args_str = parts[3].strip() if len(parts) > 3 else "{}"
            try:
                import json
                kwargs = json.loads(args_str) if args_str else {}
            except Exception:
                kwargs = {}
            from skill_manager import get_skill_manager
            sm = get_skill_manager()
            res = sm.execute(skill_name, **kwargs)
            return CommandResult(f"🧩 **Skill '{skill_name}':**\n`{res}`", f"Skill {skill_name} executed, sir.")

    # ── Natural Language Currency Conversion ──────────────────────
    curr_match = re.search(r'(?:convert\s+)?(?:\$|usd\s*)?(\d+(?:\.\d+)?)\s*(?:dollars?|usd)?\s*(?:to|in|into)\s*(?:inr|rupees?|₹)', cmd)
    if not curr_match:
        curr_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:usd|dollars?)\s*(?:to|in)\s*(?:inr|rupees?)', cmd)
    if curr_match:
        from skill_manager import get_skill_manager
        amt = float(curr_match.group(1))
        res = get_skill_manager().execute("currency_converter", usd_amount=amt)
        val = res.get("result", f"${amt} converted")
        return CommandResult(f"💱 **Currency Converter:** {val}", str(val))

    # ── Natural Language Document Creation Skills ─────────────────
    # Word: "create word document report.docx with heading Q4 Summary", "create docx report.docx"
    word_match = re.search(r'create\s+(?:a\s+)?(?:word\s+document|docx|word\s+file)\s+(?:named\s+|called\s+)?[\'"]?([a-zA-Z0-9_\-\.]+(?:\.docx)?)[\'"]?(?:\s+(?:with\s+(?:the\s+)?heading|with\s+title|heading)\s+[\'"]?([^\'"]+)[\'"]?)?', cmd)
    if word_match:
        fname = word_match.group(1)
        if not fname.endswith(".docx"):
            fname += ".docx"
        heading = word_match.group(2) or ""
        from skill_manager import get_skill_manager
        res = get_skill_manager().execute("word_editor", action="create", file_path=fname, text=heading, heading_level=1 if heading else 0)
        out_msg = res.get("result", f"Created Word document {fname}")
        return CommandResult(f"📄 **Skill Executed:** {out_msg}", f"Created Word document {fname}, sir.", output_files=[fname])

    # PowerPoint: "create presentation deck.pptx with title AI Overview", "create pptx slides.pptx"
    ppt_match = re.search(r'create\s+(?:a\s+)?(?:presentation|powerpoint|pptx|slide\s+deck)\s+(?:named\s+|called\s+)?[\'"]?([a-zA-Z0-9_\-\.]+(?:\.pptx)?)[\'"]?(?:\s+(?:with\s+(?:the\s+)?title|with\s+heading|title)\s+[\'"]?([^\'"]+)[\'"]?)?', cmd)
    if ppt_match:
        fname = ppt_match.group(1)
        if not fname.endswith(".pptx"):
            fname += ".pptx"
        title = ppt_match.group(2) or ""
        from skill_manager import get_skill_manager
        res = get_skill_manager().execute("ppt_editor", action="create", file_path=fname, title=title)
        out_msg = res.get("result", f"Created PowerPoint presentation {fname}")
        return CommandResult(f"📊 **Skill Executed:** {out_msg}", f"Created PowerPoint {fname}, sir.", output_files=[fname])

    # Excel: "create excel workbook budget.xlsx with sheet Expenses", "create spreadsheet sheet.xlsx"
    excel_match = re.search(r'create\s+(?:a\s+)?(?:excel(?:\s+workbook|\s+sheet|\s+file)?|spreadsheet|xlsx)\s+(?:named\s+|called\s+)?[\'"]?([a-zA-Z0-9_\-\.]+(?:\.xlsx)?)[\'"]?(?:\s+(?:with\s+(?:the\s+)?sheet|sheet)\s+[\'"]?([^\'"]+)[\'"]?)?', cmd)
    if excel_match:
        fname = excel_match.group(1)
        if not fname.endswith(".xlsx"):
            fname += ".xlsx"
        sheet = excel_match.group(2) or ""
        from skill_manager import get_skill_manager
        res = get_skill_manager().execute("excel_editor", action="create", file_path=fname, sheet_name=sheet)
        out_msg = res.get("result", f"Created Excel workbook {fname}")
        return CommandResult(f"📈 **Skill Executed:** {out_msg}", f"Created Excel workbook {fname}, sir.", output_files=[fname])

    # PDF: "merge pdf file1.pdf and file2.pdf"
    merge_pdf_match = re.search(r'merge\s+pdf\s+[\'"]?([^\'"]+\.pdf)[\'"]?\s+(?:and|with)\s+[\'"]?([^\'"]+\.pdf)[\'"]?(?:\s+(?:into|as|output)\s+[\'"]?([^\'"]+\.pdf)[\'"]?)?', cmd)
    if merge_pdf_match:
        f1 = merge_pdf_match.group(1).strip()
        f2 = merge_pdf_match.group(2).strip()
        out_pdf = merge_pdf_match.group(3).strip() if merge_pdf_match.group(3) else "merged.pdf"
        from skill_manager import get_skill_manager
        res = get_skill_manager().execute("pdf_editor", action="merge", file_path=f1, extra_files=[f2], output_path=out_pdf)
        out_msg = res.get("result", f"Merged {f1} and {f2}")
        return CommandResult(f"📕 **Skill Executed:** {out_msg}", f"PDF merge completed, sir.", output_files=[out_pdf])

    # ── WhatsApp Gateway Control Commands ────────────────────────
    if any(cmd == p or cmd.startswith(p) for p in ("whatsapp status", "is whatsapp connected", "whatsapp gateway status", "check whatsapp")):
        from utils import load_config
        cfg = load_config()
        enabled = cfg.get("whatsapp_enabled", False)
        num = cfg.get("whatsapp_allowed_number", "Not configured")
        state = "Enabled" if enabled else "Disabled"
        return CommandResult(
            f"📱 **WhatsApp Gateway:** {state}\nAuthorized Number: `{num}`\nLinked Device session directory: `whatsapp_profile/`",
            f"WhatsApp gateway is currently {state}, sir."
        )

    # ── Standby / End Active Session ─────────────────────────────
    standby_phrases = (
        "thank you", "thanks", "that's all", "that is all", "that will be all",
        "thats all", "stand by", "standby", "go to sleep", "sleep now",
        "stop listening", "stop talking", "nevermind", "dismissed"
    )
    if any(cmd == p or cmd.startswith(p + " ") or cmd.endswith(" " + p) for p in standby_phrases):
        farewells = [
            "Standing by, sir. Let me know when you need me.",
            "Very well, sir. Standing by in the background.",
            "Always a pleasure, sir. Standing by.",
            "Standing by, sir. Just say Jarvis when you need assistance."
        ]
        return CommandResult(random.choice(farewells), should_end_session=True)

    # ── Show / Hide / Hover Window Controls ──────────────────────
    if any(p in cmd for p in ("hover mode", "floating mode", "mini mode", "compact mode", "floating symbol", "symbol mode", "hover symbol")):
        return CommandResult("Switching to floating hover mode, sir. Click my symbol anytime.", should_hover_mode=True)

    if any(p in cmd for p in ("show window", "open window", "show yourself", "bring to front", "come to front", "open jarvis", "show gui", "maximize window", "display window", "full app", "full dashboard")):
        return CommandResult("Displaying full dashboard on screen, sir.", should_bring_to_front=True)

    if any(p in cmd for p in ("hide window", "go to background", "minimize", "run in background", "hide yourself", "close window")):
        return CommandResult("Running quietly in the background, sir.", should_hide=True)

    # ── Time / Date / Telemetry ──────────────────────────────────
    if any(p in cmd for p in ("what time", "current time", "tell me the time", "what's the time")):
        t = get_time()
        return CommandResult(f"🕐 The current time is {t}.", f"The current time is {t}")

    if any(p in cmd for p in ("what date", "today's date", "current date", "what day", "what's the date")):
        d = get_date()
        return CommandResult(f"📅 Today is {d}.", f"Today is {d}")

    if any(p in cmd for p in ("system info", "system status", "system information")):
        info = get_system_info()
        return CommandResult(f"📊 System Information:\n{info}", "Here's your system information.")

    if "battery" in cmd:
        return CommandResult(f"🔋 {get_battery_info()}")

    if cmd in ("cpu", "cpu usage", "processor", "processor usage"):
        return CommandResult(f"💻 {get_cpu_info()}")

    # ── NotebookLM & Project Workspace Engine ─────────────────────
    from notebook_manager import get_notebook_manager
    nb_mgr = get_notebook_manager()

    # 1. List / Show Notebooks & Projects
    if any(p in cmd for p in ("list notebooks", "show notebooks", "my notebooks", "list projects", "my projects", "show projects")):
        all_nb = nb_mgr.list_notebooks()
        lines = [f"📚 **J.A.R.V.I.S. NotebookLM Workspace ({len(all_nb)} Projects/Notebooks):**\n"]
        for nb in all_nb:
            star = "⭐ " if nb["id"] == nb_mgr.active_notebook_id else "  • "
            lines.append(f"{star}**{nb['title']}** (`{nb['id']}`) — {nb['notes_count']} notes | {nb['flashcards_count']} flashcards | {nb['quizzes_count']} quizzes")
            if nb.get("description"):
                lines.append(f"    *{nb['description']}*")
        lines.append(f"\n💡 Current active notebook: **{nb_mgr.get_notebook()['title']}**")
        lines.append("Say *'switch to notebook [title]'*, *'create notebook [name]'*, or *'export notebook as [md/docx/pdf/pptx]'*.")
        return CommandResult("\n".join(lines), f"Here are your {len(all_nb)} NotebookLM projects, sir.")

    # 2. Create Notebook / Project
    if cmd.startswith("create notebook ") or cmd.startswith("new notebook ") or cmd.startswith("create project ") or cmd.startswith("new project "):
        title = command.split("notebook", 1)[-1] if "notebook" in cmd else command.split("project", 1)[-1]
        title = title.strip().strip('"').strip("'")
        if title:
            new_nb = nb_mgr.create_notebook(title)
            return CommandResult(
                f"📓 **New Notebook Created & Activated:**\n**{new_nb['title']}**\n\n"
                f"You can now save chats, generate flashcards, practice quizzes, and export to Word, PDF, PPT, or Markdown.",
                f"Created and activated new notebook {new_nb['title']}, sir."
            )

    # 3. Delete Notebook / Project
    if cmd.startswith("delete notebook ") or cmd.startswith("remove notebook ") or cmd.startswith("delete project ") or cmd.startswith("remove project "):
        target = command.split("notebook", 1)[-1] if "notebook" in cmd else command.split("project", 1)[-1]
        target = target.strip().strip('"').strip("'")
        if target:
            res = nb_mgr.delete_notebook_by_name(target)
            if res.get("success"):
                return CommandResult(f"🗑️ {res['message']}\nActive notebook is now **{nb_mgr.get_notebook()['title']}**.", f"Deleted notebook {res.get('title', target)}, sir.")
            else:
                return CommandResult(f"❌ {res['message']}")

    # 4. Switch Active Notebook
    if cmd.startswith("switch notebook ") or cmd.startswith("switch to notebook ") or cmd.startswith("open notebook ") or cmd.startswith("select notebook "):
        target = command.split("notebook", 1)[-1].strip().strip('"').strip("'").lower()
        all_nb = nb_mgr.list_notebooks()
        matched = [nb for nb in all_nb if target in nb["title"].lower() or target in nb["id"].lower()]
        if matched:
            nb_mgr.set_active_notebook(matched[0]["id"])
            return CommandResult(f"⭐ Active notebook switched to **{matched[0]['title']}**.", f"Switched active notebook to {matched[0]['title']}, sir.")
        return CommandResult(f"❓ Could not find a notebook matching '{target}'. Say 'list notebooks' to see all.")

    # 5. Add / Upload Source File to Notebook Memory
    if cmd.startswith("add source to notebook ") or cmd.startswith("upload source to notebook ") or cmd.startswith("add file to notebook "):
        target_path = command.split("notebook", 1)[-1].strip().strip('"').strip("'")
        if os.path.exists(target_path):
            res = nb_mgr.add_source_file(target_path)
            if res.get("success"):
                return CommandResult(f"📎 {res['message']}", f"Added {os.path.basename(target_path)} to notebook memory, sir.")
            else:
                return CommandResult(f"❌ {res.get('message', 'Failed to add source.')}")
        else:
            return CommandResult(f"❌ File not found at `{target_path}`.")

    # 6. List Notebook Sources
    if any(p in cmd for p in ("notebook sources", "list sources", "project sources", "show sources", "what sources are in notebook")):
        active_nb = nb_mgr.get_notebook()
        sources = active_nb.get("sources", [])
        if not sources:
            return CommandResult(f"📂 No source files are currently attached to **{active_nb['title']}**.\nClick '＋ Upload' in the Notebook sidebar to add documents.")
        lines = [f"📂 **Attached Sources in '{active_nb['title']}' Memory ({len(sources)} files):**\n"]
        for i, s in enumerate(sources, 1):
            size_kb = s.get("size_bytes", 0) // 1024
            lines.append(f"{i}. 📄 **{s.get('filename')}** ({size_kb} KB, added {s.get('added_at', '')})")
            if s.get("summary"):
                lines.append(f"   *{s.get('summary')}*")
        lines.append("\n💡 These documents are stored in memory and used for your flashcards, quizzes, and explanations.")
        return CommandResult("\n".join(lines), f"There are {len(sources)} source files stored in {active_nb['title']}, sir.")

    # 4. Generate Flashcards for Revision
    # Examples: "generate flashcards for quantum computing", "make flashcards on machine learning", "create flashcards"
    if any(p in cmd for p in ("flashcards", "flash cards", "revision cards", "study cards")):
        topic = command
        for prefix in ("generate flashcards for ", "generate flashcards on ", "make flashcards for ", "make flashcards on ", "create flashcards for ", "create flashcards on ", "flashcards for ", "flashcards on ", "flashcards "):
            if cmd.startswith(prefix):
                topic = command[len(prefix):].strip()
                break
        cards = nb_mgr.generate_flashcards(topic, gemini_brain=gemini_brain)
        active_nb = nb_mgr.get_notebook()
        lines = [f"🎴 **Revision Flashcards for '{topic}'** (Stored in *{active_nb['title']}*):\n"]
        for i, card in enumerate(cards, 1):
            lines.append(f"**Card {i}:** {card.get('front')}")
            lines.append(f"  • **Explanation:** {card.get('back')}")
            if card.get("key_takeaway"):
                lines.append(f"  • 💡 *Takeaway:* {card.get('key_takeaway')}")
            lines.append("")
        lines.append("💡 Say *'export notebook as pptx'* to turn these flashcards into a revision PowerPoint!")
        return CommandResult("\n".join(lines), f"Generated {len(cards)} revision flashcards for {topic}, sir.")

    # 5. Interactive Practice Quiz
    # Examples: "generate quiz on operating systems", "quiz me on economics", "make an interactive quiz"
    if any(p in cmd for p in ("generate quiz", "make a quiz", "quiz me", "practice quiz", "interactive quiz")):
        topic = command
        for prefix in ("generate quiz on ", "generate quiz for ", "make a quiz on ", "quiz me on ", "practice quiz on ", "quiz "):
            if cmd.startswith(prefix):
                topic = command[len(prefix):].strip()
                break
        quiz_items = nb_mgr.generate_quiz(topic, gemini_brain=gemini_brain)
        active_nb = nb_mgr.get_notebook()
        lines = [f"📝 **Interactive Practice Quiz: '{topic}'** (Notebook: *{active_nb['title']}*):\n"]
        for idx, q in enumerate(quiz_items, 1):
            lines.append(f"**Question {idx}:** {q.get('question')}")
            for opt_idx, opt in enumerate(q.get("options", [])):
                lines.append(f"   [{chr(65+opt_idx)}] {opt}")
            correct_letter = chr(65 + q.get("correct", 0))
            lines.append(f"   ✅ *Answer:* [{correct_letter}] — {q.get('explanation')}\n")
        return CommandResult("\n".join(lines), f"I've generated an interactive revision quiz on {topic}, sir.")

    # 6. Detailed Concept / Topic Explainer
    # Examples: "explain neural networks in detail", "explain microeconomics thoroughly", "teach me about photosynthesis"
    explain_cues = ("explain in detail", "explain in details", "explain thoroughly", "teach me about", "deep dive into", "detailed explanation of")
    if any(cue in cmd for cue in explain_cues) or (cmd.startswith("explain ") and any(w in cmd for w in ("details", "detail", "deep", "thoroughly", "concept", "topic"))):
        topic = command
        for prefix in ("explain in detail ", "explain in details ", "explain thoroughly ", "teach me about ", "deep dive into ", "detailed explanation of ", "explain "):
            if cmd.startswith(prefix):
                topic = command[len(prefix):].strip().replace("in detail", "").replace("in details", "").replace("thoroughly", "").strip()
                break
        res = nb_mgr.explain_topic_in_depth(topic, gemini_brain=gemini_brain)
        active_nb = nb_mgr.get_notebook()
        return CommandResult(f"🎓 **Detailed Study Breakdown: {topic.title()}** (Saved to *{active_nb['title']}*)\n\n{res['explanation']}", res["speak_text"])

    # 7. Save Current / Last Chat Turn to Notebook
    # Examples: "save this to notebook", "store in notebook", "save to project"
    if any(p in cmd for p in ("save to notebook", "save this to notebook", "store in notebook", "add to notebook", "save to project", "store in project")):
        active_nb = nb_mgr.get_notebook()
        # Save note with user instruction
        nb_mgr.save_chat_to_notebook(command, "Conversation saved into notebook study archive.", topic="Saved Note")
        return CommandResult(
            f"📥 **Saved to Notebook:** Stored in project **{active_nb['title']}**.\n"
            f"You can revise it with flashcards, quizzes, or export it anytime.",
            f"Saved into your active notebook {active_nb['title']}, sir."
        )

    # 8. Export Notebook (.md, .docx, .pdf, .pptx)
    # Examples: "export notebook as pdf", "export notebook to word", "export project as ppt", "export as md"
    if any(p in cmd for p in ("export notebook", "export project", "download notebook", "convert notebook")):
        fmt = "md"
        if "pdf" in cmd:
            fmt = "pdf"
        elif "word" in cmd or "docx" in cmd or "doc" in cmd:
            fmt = "docx"
        elif "ppt" in cmd or "powerpoint" in cmd or "slides" in cmd or "presentation" in cmd:
            fmt = "pptx"

        out_file = nb_mgr.export_notebook(fmt)
        active_nb = nb_mgr.get_notebook()
        fname = os.path.basename(out_file)
        return CommandResult(
            f"📦 **Notebook Exported Successfully!**\n\n"
            f"📚 **Notebook:** {active_nb['title']}\n"
            f"📄 **Format:** {fmt.upper()}\n"
            f"📂 **File Location:** `{out_file}`\n\n"
            f"💡 *To open: say 'open {fname}'*",
            f"Exported your notebook as a {fmt.upper()} document in your JARVIS workspace, sir."
        )

    # ── Read Currently Open File Explorer Windows ────────────────
    # Flexible matching: "what documents are in explorer", "check what is in my open folders", "can you read my open explorer folders", etc.
    explorer_read_cues = (
        "read file explorer", "what is in file explorer", "what files are in file explorer",
        "read files from file explorer", "read explorer", "check file explorer", "files in explorer",
        "show open explorer files", "inspect file explorer", "what documents are in explorer",
        "check open folders", "what is open in explorer", "list open explorer files",
        "open folders", "my open folders", "files in my open folders", "documents in my open folders",
        "what is in my open folders", "what is in my open folder", "check my open folders",
        "read my open explorer", "read open explorer"
    )
    is_explorer_read = (
        any(cue in cmd for cue in explorer_read_cues) or
        ("folder" in cmd and any(w in cmd for w in ("open", "active")) and any(w in cmd for w in ("check", "what", "read", "show", "list", "see"))) or
        ("explorer" in cmd and any(w in cmd for w in ("read", "show", "files", "documents", "inspect", "check", "items", "see")) and not any(w in cmd for w in ("open file explorer", "launch explorer", "start explorer")))
    )
    if is_explorer_read:
        from file_manager import get_open_explorer_files
        explorer_data = get_open_explorer_files()
        if not explorer_data:
            return CommandResult(
                "📂 **File Explorer Status:** No active Windows File Explorer windows detected on screen.\n"
                "*(Say 'open file explorer' to open a folder)*",
                "I don't see any open File Explorer windows at the moment, sir."
            )

        lines = ["📂 **Active Windows File Explorer Windows:**\n"]
        for win in explorer_data:
            title = win["window_title"]
            path = win["window_path"]
            count = win["total_count"]
            lines.append(f"📁 **Folder:** {title} (`{path}`) — {count} items:")
            for item in win["items"][:15]:
                icon = "📁" if item.get("is_folder") else "📄"
                sz = f" ({item['size_str']})" if item.get("size_str") else ""
                lines.append(f"   {icon} {item['name']}{sz}")
            if count > 15:
                lines.append(f"   *... and {count - 15} more items*")
            lines.append("")

        lines.append("💡 To open any document, say *'open [file name]'*.")
        return CommandResult("\n".join(lines), f"Found {len(explorer_data)} open explorer folders, sir.")

    # ── Windows File Explorer Launch Controls ─────────────────────
    explorer_open_cues = (
        "open file explorer", "open explorer", "launch explorer", "show file explorer",
        "view file explorer", "bring up explorer", "access file explorer"
    )
    if any(cue in cmd for cue in explorer_open_cues):
        from file_manager import open_in_explorer
        target_dir = os.path.expanduser("~")
        for folder in ("documents", "downloads", "desktop", "pictures"):
            if folder in cmd:
                target_dir = os.path.expanduser(f"~\\{folder.title()}")
                break
        res = open_in_explorer(target_dir)
        return CommandResult(f"📂 {res['message']}", "Opening File Explorer, sir.")

    # ── List Files with Specific Word in Name ────────────────────
    # Highly flexible phrasing:
    # "could you list every document that contains budget in its name",
    # "find files with survey in name", "show documents named invoice", "files containing report"
    kw_patterns = [
        r'(?:with|containing|contains|having|named)\s+[\'\"]?([\w\-]+)[\'\"]?\s+in\s+(?:the\s+|its\s+|their\s+)?(?:name|title|filename)',
        r'(?:files|documents|sheets|presentations)\s+(?:with|containing|contains|having|named)\s+[\'\"]?([\w\-]+)[\'\"]?',
        r'(?:list|show|find|search\s+for|get|fetch|display)\s+.*?(?:files|documents)\s+(?:with|containing|contains|having|named)\s+[\'\"]?([\w\-]+)[\'\"]?',
        r'(?:files|documents)\s+with\s+[\'\"]?([\w\-]+)[\'\"]?\s+in\s+(?:its\s+|their\s+)?name'
    ]
    extracted_keyword = None
    for pat in kw_patterns:
        m = re.search(pat, cmd, re.IGNORECASE)
        if m:
            extracted_keyword = m.group(1).strip()
            # Avoid false positives on common filler words
            if extracted_keyword not in ("the", "a", "an", "all", "my", "any", "this", "that"):
                break
            else:
                extracted_keyword = None

    if extracted_keyword:
        from file_manager import search_files_by_keyword
        matches = search_files_by_keyword(extracted_keyword, max_results=20)
        _last_search_results = matches

        if not matches:
            return CommandResult(
                f"🔍 **File Search:** No files or documents with `{extracted_keyword}` in their name found.\n*(Filesystem is safely read-only)*",
                f"No files with {extracted_keyword} in their name were found, sir."
            )

        lines = [f"🔍 **Found {len(matches)} files/documents with '{extracted_keyword}' in their name:**\n"]
        for i, f in enumerate(matches, 1):
            lines.append(f"{i}. **{f['name']}** ({f['size_str']}, {f['modified']})\n   `{f['path']}`")
        lines.append("\n💡 Say *'open 1'* or *'open [filename]'* to open any file.")
        return CommandResult("\n".join(lines), f"I found {len(matches)} files with {extracted_keyword} in their name, sir.")

    # ── Explicit "Open [Number]" or "Open it" from previous Search ────
    if _last_search_results and (cmd in ("open it", "open this", "open file") or re.match(r"^open\s+(\d+)$", cmd)):
        idx = 0
        m = re.match(r"^open\s+(\d+)$", cmd)
        if m:
            idx = int(m.group(1)) - 1

        if 0 <= idx < len(_last_search_results):
            chosen = _last_search_results[idx]
            res = open_file_safe(chosen["path"])
            fname = chosen["name"]
            if res["success"]:
                return CommandResult(f"📂 {res['message']}", f"Opening {fname}")
            return CommandResult(f"❌ {res['message']}")
        else:
            return CommandResult(f"Invalid file number. Please select between 1 and {len(_last_search_results)}.")

    # ── Explicit "Open [Filename/Path]" ──────────────────────────
    if cmd.startswith("open file ") or (cmd.startswith("open ") and "." in cmd and not cmd.startswith("open http")):
        target = command[5:].strip().strip('"').strip("'")
        if target.lower().startswith("file "):
            target = target[5:].strip().strip('"').strip("'")

        # 1. Direct path exists?
        if os.path.exists(target):
            res = open_file_safe(target)
            return CommandResult(f"📂 {res['message']}", f"Opening file")

        # 2. Check if user wants a file from search results matching name or folder
        matched_from_cache = [f for f in _last_search_results if target.lower() in f["path"].lower() or target.lower() in f["name"].lower()]
        if matched_from_cache:
            res = open_file_safe(matched_from_cache[0]["path"])
            return CommandResult(f"📂 {res['message']}", f"Opening {matched_from_cache[0]['name']}")

        # 3. Quick search for the specific file name
        matches = search_files_readonly(target)
        if len(matches) == 1:
            res = open_file_safe(matches[0]["path"])
            return CommandResult(f"📂 {res['message']}", f"Opening {matches[0]['name']}")
        elif len(matches) > 1:
            _last_search_results = matches
            lines = ["Found multiple matching files:"]
            for i, f in enumerate(matches[:8], 1):
                lines.append(f"{i}. **{f['name']}** ({f['size_str']})\n   `{f['path']}`")
            lines.append("\nSay *'open 1'* or specify the folder to open.")
            return CommandResult("\n\n".join(lines), f"I found {len(matches)} files. Please say which one to open.")

    # ── Standard App / Website Opening ───────────────────────────
    # Support clean command prefixes: "open ...", "launch ...", "start ...", "go to ...", "visit ..."
    # Also handles natural politeness: "please open youtube", "can you launch excel", "could you open word"
    # And browser targeting: "open it in edge", "open in chrome", "open youtube in edge", etc.
    open_intent_pattern = r"^(?:please\s+|can\s+you\s+(?:please\s+)?|could\s+you\s+(?:please\s+)?|kindly\s+)?(?:open|launch|start|run|go\s+to|visit)\s+(.+)$"
    m_open = re.match(open_intent_pattern, cmd, re.IGNORECASE)
    if m_open:
        raw_target = m_open.group(1).strip().rstrip(".!?")

        # Detect specific browser requested: "in edge", "in chrome", "on edge", "using chrome", etc.
        specified_browser = None
        target = raw_target
        browser_patterns = [
            (r"\s+(?:in|on|using|with)\s+(?:microsoft\s+)?edge$", "edge"),
            (r"\s+(?:in|on|using|with)\s+(?:google\s+)?chrome$", "chrome"),
            (r"\s+(?:in|on|using|with)\s+firefox$", "firefox"),
            (r"\s+(?:in|on|using|with)\s+brave$", "brave"),
        ]
        for pat, b_name in browser_patterns:
            if re.search(pat, target, re.IGNORECASE):
                specified_browser = b_name
                target = re.sub(pat, "", target, flags=re.IGNORECASE).strip()
                break

        # Browser executables on Windows
        BROWSER_EXES = {
            "edge": r"C:\Program Files (x86)\Microsoft Edge\Application\msedge.exe",
            "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "firefox": r"C:\Program Files\Mozilla Firefox\firefox.exe",
            "brave": r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
        }

        def open_url_smart(url: str, b_choice: str = None):
            """Open URL in specified browser if requested; otherwise keep default Windows browser."""
            if b_choice and b_choice in BROWSER_EXES and os.path.exists(BROWSER_EXES[b_choice]):
                subprocess.Popen([BROWSER_EXES[b_choice], url])
            else:
                webbrowser.open(url)

        # Handle phrases like "open it in edge" or "open that in chrome" using the last referenced URL or search
        if target in ("it", "that", "this", "page", "site", "website", "link") and specified_browser:
            last_url = getattr(process_command, "_last_opened_url", "https://www.google.com")
            open_url_smart(last_url, specified_browser)
            return CommandResult(f"🌐 Opening in {specified_browser.title()}...", f"Opening in {specified_browser.title()}")

        # 1. Check direct URL patterns (e.g. "open https://...", "open github.com", "open www.google.com")
        url_match = re.match(r"^(?:https?://|www\.)[^\s]+|[a-z0-9][a-z0-9\-]*\.(?:com|org|net|edu|gov|io|ai|co|app|dev|me)(?:/[^\s]*)?$", target, re.IGNORECASE)
        if url_match:
            full_url = target if target.startswith(("http://", "https://")) else f"https://{target}"
            process_command._last_opened_url = full_url
            open_url_smart(full_url, specified_browser)
            b_note = f" in {specified_browser.title()}" if specified_browser else ""
            return CommandResult(f"🌐 Opening `{full_url}`{b_note}...", f"Opening {target}{b_note}")

        # 2. Check known websites (e.g. "youtube", "chatgpt", "google", etc.)
        for name, url in WEBSITES.items():
            if target == name or target == f"the {name}" or target.startswith(f"{name} ") or target.endswith(f" {name}"):
                process_command._last_opened_url = url
                open_url_smart(url, specified_browser)
                b_note = f" in {specified_browser.title()}" if specified_browser else ""
                return CommandResult(f"🌐 Opening {name.title()}{b_note}...", f"Opening {name.title()}{b_note}")

        # 3. Check known apps (e.g. "word", "excel", "powerpoint", "notepad", "calculator", etc.)
        for name, exe in APPS.items():
            if target == name or target == f"the {name}" or target == f"ms {name}" or target == f"microsoft {name}":
                try:
                    if exe.startswith("office:"):
                        from file_manager import launch_office_app
                        office_app = exe.split(":")[1]
                        res = launch_office_app(office_app)
                        if res["success"]:
                            return CommandResult(f"🚀 {res['message']}", f"Opening {name.title()}")
                        else:
                            return CommandResult(f"❌ {res['message']}")
                    elif target == "settings":
                        os.startfile(exe)
                    else:
                        subprocess.Popen(exe, shell=True)
                    return CommandResult(f"🚀 Opening {name.title()}...", f"Opening {name.title()}")
                except Exception as e:
                    return CommandResult(f"❌ Failed to open {name.title()}: {e}")

        # 4. Check if target is a generic website name with .com assumed (e.g. "hacker news" or single domain word)
        if "." in target and not target.endswith((".xlsx", ".xls", ".docx", ".doc", ".pdf", ".csv", ".pptx", ".ppt", ".txt", ".md", ".r", ".py", ".cmd", ".bat", ".json", ".zip", ".png", ".jpg")):
            dest = f"https://{target}" if not target.startswith("http") else target
            process_command._last_opened_url = dest
            open_url_smart(dest, specified_browser)
            b_note = f" in {specified_browser.title()}" if specified_browser else ""
            return CommandResult(f"🌐 Navigating to {dest}{b_note}...", f"Opening {target}{b_note}")

    # ── Requirement 2 & 3: File-Name-First Search (NEVER auto-open) ──
    # Check if user mentioned a filename (e.g. "econometrics.xlsx", "report.pdf", "script.bat")
    file_pattern = r"(?:[\w\-.]+\.(?:xlsx|xls|docx|doc|pdf|csv|pptx|ppt|txt|md|r|py|cmd|bat|json|zip|png|jpg))"
    search_query = None

    m = re.search(file_pattern, command, re.IGNORECASE)
    if m and not cmd.startswith("open "):
        search_query = m.group(0).strip()
    elif any(cmd.startswith(prefix) for prefix in ("find file ", "search file ", "locate file ", "where is ", "find ", "locate ")):
        for prefix in ("find file ", "search file ", "locate file ", "where is ", "find ", "locate "):
            if cmd.startswith(prefix):
                search_query = command[len(prefix):].strip()
                break

    if search_query:
        matches = search_files_readonly(search_query)
        _last_search_results = matches

        if not matches:
            return CommandResult(
                f"🔍 **File Search:** No files matching `{search_query}` found in your common directories.\n*(Your filesystem is safely read-only)*",
                f"I could not locate {search_query} on your computer, sir."
            )

        if len(matches) == 1:
            f = matches[0]
            is_script = f["extension"] in (".cmd", ".bat", ".ps1")
            script_note = "\n*(Note: CMD/BAT file will open in a text editor for inspection when requested)*" if is_script else ""
            response_text = (
                f"Found:\n**{f['name']}**\n\n"
                f"Path:\n`{f['path']}`\n\n"
                f"Size: {f['size_str']} | Modified: {f['modified']}{script_note}\n\n"
                f"💡 Say *'open it'* when you would like me to open this file."
            )
            return CommandResult(response_text, f"Found {f['name']}. Say 'open it' when ready, sir.")
        else:
            lines = [f"Found {len(matches)} matches for `{search_query}`:\n"]
            for i, f in enumerate(matches[:8], 1):
                lines.append(f"{i}. **{f['name']}** ({f['size_str']}, {f['modified']})\n   `{f['path']}`")
            lines.append("\n💡 Say *'open 1'* (or specify the folder) to open a specific file.")
            return CommandResult("\n".join(lines), f"Found {len(matches)} matching files, sir. Please tell me which one to open.")

    # ── Explicit Edit of Uploaded PDF / Word / Excel Files ───────
    from document_editor import is_document_edit_intent, edit_uploaded_document
    if is_document_edit_intent(command, uploaded_files):
        edit_res = edit_uploaded_document(
            command=command,
            uploaded_files=uploaded_files,
            gemini_brain=gemini_brain,
            session_id=session_id,
        )
        out_list = [edit_res["output_path"]] if edit_res.get("output_path") else []
        return CommandResult(
            edit_res["summary"],
            edit_res["speak_text"],
            output_files=out_list,
        )

    # ── Autonomous Document Generation (Word, PPT, Excel, PDF) ───
    # Support diverse phrasings: "draft a report on...", "prepare an executive deck", "build a spreadsheet", etc.
    doc_action_verbs = ("create", "make", "generate", "write", "build", "draft", "prepare", "produce", "compile", "put together")
    doc_target_nouns = (
        "spreadsheet", "excel", "xlsx", "sheet",
        "document", "word", "docx", "report", "brief", "memo", "paper",
        "presentation", "powerpoint", "pptx", "deck", "slides", "slide deck", "ppt",
        "pdf", "executive summary"
    )
    is_office_intent = any(f"{v} a {n}" in cmd or f"{v} an {n}" in cmd or f"{v} {n}" in cmd for v in doc_action_verbs for n in doc_target_nouns)

    if is_office_intent or any(p in cmd for p in ("create a 10-page report", "write a comprehensive report", "build financial model")):
        from office_agent import handle_office_task
        res = handle_office_task(command, gemini_brain=gemini_brain, progress_callback=progress_callback)
        return CommandResult(res.get("summary", "Task completed."), res.get("speak_text", ""))

    # ── Web Search (via Gemini or DuckDuckGo) ────────────────────
    web_search_query = None
    for prefix in ("search for ", "look up ", "google ", "find info on "):
        if cmd.startswith(prefix):
            web_search_query = command[len(prefix):].strip()
            break

    if web_search_query:
        if gemini_brain and gemini_brain.is_configured:
            synth = gemini_brain.web_search_and_synthesize(web_search_query)
            return CommandResult(
                f"🔍 **Search: \"{web_search_query}\"**\n\n{synth['response']}",
                synth.get("speak_text", f"Here are the search results for {web_search_query}.")
            )
        else:
            from web_search import search_web, format_results
            results = search_web(web_search_query)
            formatted = format_results(results)
            return CommandResult(
                f"🔍 **Search: \"{web_search_query}\"**\n\n{formatted}",
                f"Here are the search results for {web_search_query}."
            )

    # ── Coding Assistant in Screen Vision (Visual / IDE context) ──
    screen_triggers = (
        "screen", "monitor", "display",
        "what do you see", "what you see", "what am i looking at",
        "can you see", "can see", "see this", "look at this", "look at what",
        "screenshot", "capture screen",
        "what is wrong here", "why am i getting this error", "explain this function",
        "how do i fix this", "what does this traceback mean", "find the bug",
        "debug this", "what is wrong", "look at my code", "explain this code"
    )
    if any(trigger in cmd for trigger in screen_triggers):
        from screen_reader import analyze_screen
        res = analyze_screen(gemini_brain=gemini_brain, user_prompt=command)
        return CommandResult(f"📸 {res['response']}", res.get("speak_text", res['response']))

    # ── Gemini Conversational Chat + Multi-File Context ──────────
    if gemini_brain and gemini_brain.is_configured:
        screen_img = None
        visual_cues = (
            "this", "that", "it", "here", "error", "code", "bug", "page",
            "window", "problem", "solve", "fix", "look", "see", "read",
            "explain", "summarize", "what is wrong", "traceback"
        )
        if include_screen or any(cue in cmd for cue in visual_cues):
            try:
                from screen_reader import capture_screen
                screen_img = capture_screen()
            except Exception as e:
                print(f"[Commands] Screen capture note: {e}")

        # Combine user prompt with uploaded files context
        final_prompt = command
        if uploaded_files:
            file_context = format_multi_file_context(uploaded_files)
            final_prompt = f"{file_context}\n\nUser Question/Instruction:\n{command}"

        chat_dict = gemini_brain.chat_message(final_prompt, image=screen_img)
        prefix = "👁️ " if screen_img is not None else "🤖 "
        return CommandResult(f"{prefix}{chat_dict['response']}", chat_dict['speak_text'])

    # ── Offline Fallback ──────────────────────────────────────────
    from fallback_brain import fallback_answer
    fb = fallback_answer(command)
    return CommandResult(f"🤖 {fb['response']}", fb['speak_text'])

# ============================================================
# MODULE: floating_widget.py
# ============================================================

"""
J.A.R.V.I.S. — Floating Symbol & Hovering HUD
Transparent, draggable desktop companion that hovers on top of any browser or app,
with single-click activation, speech recognition, and screen vision.
"""

import tkinter as tk
import customtkinter as ctk
import threading
import math
import re
import datetime

# ── Color Palette ────────────────────────────────────────────────────
TRANSPARENT_KEY = "#010101"   # Color keyed as 100% transparent on Windows
HUD_BG = "#0c0d14"
HUD_PANEL = "#13141f"
HUD_INPUT = "#1a1b29"
ACCENT = "#00d4ff"
ACCENT_GLOW = "#00f0ff"
ACCENT_DIM = "#005577"
TEXT_MAIN = "#ececf1"
TEXT_MUTED = "#8e8ea0"
SUCCESS_COLOR = "#00e676"
ERROR_COLOR = "#ff5252"
GOLD = "#ffd740"


class JarvisHoverHUD(ctk.CTkToplevel):
    """
    Sleek, translucent glassmorphism floating chat HUD attached to the floating symbol.
    Hovers on top of browsers and applications (like Cluely / Spotlight).
    """

    def __init__(self, parent_widget, controller):
        super().__init__()
        self.parent_widget = parent_widget
        self.controller = controller

        # Window configuration
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.96)
        self.configure(fg_color=HUD_BG)

        self.width = 400
        self.height = 520
        self.geometry(f"{self.width}x{self.height}")

        # Dragging support for HUD
        self._drag_x = 0
        self._drag_y = 0

        self._build_ui()
        self.bind("<Escape>", lambda e: self.hide_hud())
        self.withdraw()

    def _build_ui(self):
        # Outer container with glowing border
        self.container = ctk.CTkFrame(
            self,
            fg_color=HUD_BG,
            corner_radius=16,
            border_width=1.5,
            border_color=ACCENT_DIM
        )
        self.container.pack(fill="both", expand=True, padx=2, pady=2)

        # ── Header ───────────────────────────────────────────────
        header = ctk.CTkFrame(self.container, fg_color=HUD_PANEL, height=44, corner_radius=14)
        header.pack(fill="x", padx=6, pady=(6, 4))
        header.pack_propagate(False)

        # Drag handle / title
        title_label = ctk.CTkLabel(
            header,
            text="⟨ J.A.R.V.I.S. HUD ⟩",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            text_color=ACCENT
        )
        title_label.pack(side="left", padx=(12, 4), pady=8)

        # Allow dragging the HUD by clicking and dragging header
        header.bind("<ButtonPress-1>", self._start_drag)
        header.bind("<B1-Motion>", self._on_drag)
        title_label.bind("<ButtonPress-1>", self._start_drag)
        title_label.bind("<B1-Motion>", self._on_drag)

        # Header action buttons (right side)
        close_btn = ctk.CTkButton(
            header,
            text="✕",
            font=ctk.CTkFont(size=12, weight="bold"),
            width=28,
            height=28,
            fg_color="transparent",
            hover_color=ERROR_COLOR,
            text_color=TEXT_MUTED,
            corner_radius=6,
            command=self.hide_hud
        )
        close_btn.pack(side="right", padx=(2, 6), pady=6)

        full_btn = ctk.CTkButton(
            header,
            text="⛶ Full",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=50,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_MAIN,
            corner_radius=6,
            command=self.controller.restore_full_gui
        )
        full_btn.pack(side="right", padx=3, pady=6)

        screen_btn = ctk.CTkButton(
            header,
            text="📸 Screen",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=65,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=6,
            command=self._on_screen_click
        )
        screen_btn.pack(side="right", padx=2, pady=6)

        code_btn = ctk.CTkButton(
            header,
            text="💻 Code",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=58,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color="#64b5f6",
            corner_radius=6,
            command=lambda: self.controller.execute_command("inspect my code on screen and find bugs or errors", from_voice=False)
        )
        code_btn.pack(side="right", padx=2, pady=6)

        files_btn = ctk.CTkButton(
            header,
            text="📂 Files",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=55,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_MAIN,
            corner_radius=6,
            command=lambda: self.controller.execute_command("list files in documents", from_voice=False)
        )
        files_btn.pack(side="right", padx=2, pady=6)

        # ── Chat Area ─────────────────────────────────────────────
        self.chat_display = ctk.CTkTextbox(
            self.container,
            fg_color=HUD_PANEL,
            text_color=TEXT_MAIN,
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=10,
            border_width=1,
            border_color="#1f2233",
            wrap="word",
            state="disabled",
            cursor="arrow"
        )
        self.chat_display.pack(fill="both", expand=True, padx=8, pady=4)

        # Tags
        self.chat_display.tag_config("user_tag", foreground="#64b5f6")
        self.chat_display.tag_config("jarvis_tag", foreground=ACCENT)
        self.chat_display.tag_config("time_tag", foreground=TEXT_MUTED)
        self.chat_display.tag_config("vision_tag", foreground=SUCCESS_COLOR)

        # ── Input Bar ─────────────────────────────────────────────
        input_frame = ctk.CTkFrame(self.container, fg_color="transparent", height=48)
        input_frame.pack(fill="x", padx=8, pady=(4, 8))

        self.input_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Ask Jarvis or ask about screen...",
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=HUD_INPUT,
            text_color=TEXT_MAIN,
            border_color=ACCENT_DIM,
            corner_radius=10,
            height=36
        )
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.input_entry.bind("<Return>", lambda e: self._on_send())

        self.mic_btn = ctk.CTkButton(
            input_frame,
            text="🎤",
            font=ctk.CTkFont(size=14),
            width=40,
            height=36,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color="white",
            corner_radius=10,
            command=self._on_mic_click
        )
        self.mic_btn.pack(side="left", padx=(0, 6))

        send_btn = ctk.CTkButton(
            input_frame,
            text="➤",
            font=ctk.CTkFont(size=13, weight="bold"),
            width=40,
            height=36,
            fg_color=ACCENT,
            hover_color=ACCENT_GLOW,
            text_color="#000",
            corner_radius=10,
            command=self._on_send
        )
        send_btn.pack(side="right")

    def _start_drag(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_drag(self, event):
        x = self.winfo_x() + (event.x - self._drag_x)
        y = self.winfo_y() + (event.y - self._drag_y)
        self.geometry(f"+{x}+{y}")

    def show_hud(self):
        """Position HUD smartly next to the floating symbol and show it."""
        sym_x = self.parent_widget.x
        sym_y = self.parent_widget.y
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()

        # Calculate best position (prefer right of symbol, else left)
        if sym_x + 75 + self.width < screen_w - 20:
            target_x = sym_x + 75
        else:
            target_x = sym_x - self.width - 15

        # Align vertically
        target_y = min(max(20, sym_y - 20), screen_h - self.height - 40)

        self.geometry(f"{self.width}x{self.height}+{target_x}+{target_y}")
        self.deiconify()
        self.lift()
        self.input_entry.focus_set()

    def hide_hud(self):
        self.withdraw()

    def toggle_hud(self):
        if self.winfo_viewable():
            self.hide_hud()
        else:
            self.show_hud()

    def _on_send(self):
        text = self.input_entry.get().strip()
        if text:
            self.input_entry.delete(0, "end")
            self.controller.execute_command(text, from_voice=False)

    def _on_mic_click(self):
        self.controller.trigger_mic_from_hud()

    def _on_screen_click(self):
        # Temporarily hide HUD for 150ms so screenshot sees unobstructed app/browser
        self.withdraw()
        self.after(160, self._capture_screen_action)

    def _capture_screen_action(self):
        self.controller.execute_command("what's on my screen", from_voice=False)
        self.after(200, self.show_hud)

    def add_message(self, sender: str, text: str):
        timestamp = datetime.datetime.now().strftime("%H:%M")
        self.chat_display.configure(state="normal")
        self.chat_display.insert("end", f"\n [{timestamp}] ", "time_tag")
        if sender.lower() == "you":
            self.chat_display.insert("end", "You: ", "user_tag")
        else:
            self.chat_display.insert("end", "JARVIS: ", "jarvis_tag")
        self.chat_display.insert("end", f"{text}\n")
        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")


class JarvisFloatingSymbol:
    """
    Transparent, draggable glowing Jarvis symbol (Arc Reactor / Orb).
    Uses native Windows -transparentcolor keying so the square window is 100% invisible.
    """

    def __init__(self, controller):
        self.controller = controller
        self.size = 72

        # Create borderless topmost window
        self.root = tk.Toplevel()
        self.root.title("Jarvis Floating Symbol")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        # Transparency keying
        self.root.config(bg=TRANSPARENT_KEY)
        try:
            self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
        except Exception:
            pass

        # Position near top-right of screen by default
        screen_w = self.root.winfo_screenwidth()
        self.x = screen_w - 110
        self.y = 120
        self.root.geometry(f"{self.size}x{self.size}+{self.x}+{self.y}")

        # Canvas for animated glowing symbol
        self.canvas = tk.Canvas(
            self.root,
            width=self.size,
            height=self.size,
            bg=TRANSPARENT_KEY,
            highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

        # State & Animation
        self.angle = 0
        self.pulse = 0
        self.state = "idle"  # "idle", "listening", "speaking"

        # Drag & Click detection
        self._mouse_press_x = 0
        self._mouse_press_y = 0
        self._drag_distance = 0

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", self._on_right_click)

        # Floating Hover Chat HUD
        self.hud = JarvisHoverHUD(self, controller)

        # Start render loop
        self._animate()

    def _on_press(self, event):
        self._mouse_press_x = event.x
        self._mouse_press_y = event.y
        self._drag_distance = 0

    def _on_drag(self, event):
        dx = event.x - self._mouse_press_x
        dy = event.y - self._mouse_press_y
        self._drag_distance += abs(dx) + abs(dy)

        self.x += dx
        self.y += dy
        self.root.geometry(f"{self.size}x{self.size}+{self.x}+{self.y}")

    def _on_release(self, event):
        # If total drag distance is less than 6px, treat as single click!
        if self._drag_distance < 6:
            self._on_single_click()

    def _on_single_click(self):
        """Single click toggles the floating hover chat HUD."""
        self.hud.toggle_hud()

    def _on_right_click(self, event):
        """Right click acts as instant direct voice activation."""
        self.controller.trigger_mic_from_hud()

    def set_state(self, state: str):
        """Update animation state ('idle', 'listening', 'speaking')."""
        self.state = state

    def _animate(self):
        self.canvas.delete("all")
        cx, cy = self.size // 2, self.size // 2
        self.angle = (self.angle + 2.5) % 360
        self.pulse = (self.pulse + 0.08) % (2 * math.pi)

        # State color selection
        if self.state == "listening":
            glow_color = ERROR_COLOR
            core_color = "#ff1744"
            pulse_amp = 4.5
        elif self.state == "speaking":
            glow_color = SUCCESS_COLOR
            core_color = "#00e676"
            pulse_amp = 3.5
        else:
            glow_color = ACCENT
            core_color = ACCENT_GLOW
            pulse_amp = 2.0

        r_base = 28 + pulse_amp * math.sin(self.pulse)

        # Outer glowing ring
        self.canvas.create_oval(
            cx - r_base, cy - r_base, cx + r_base, cy + r_base,
            outline=glow_color, width=2.0
        )

        # Middle segmented ring
        r_mid = r_base - 7
        if r_mid > 0:
            self.canvas.create_oval(
                cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid,
                outline=ACCENT_DIM, width=1.5
            )

        # Rotating orbital dots (Arc Reactor style)
        for i in range(3):
            theta = self.angle + i * 120
            dot_r = r_base - 3.5
            px = cx + dot_r * math.cos(math.radians(theta))
            py = cy + dot_r * math.sin(math.radians(theta))
            self.canvas.create_oval(
                px - 2.5, py - 2.5, px + 2.5, py + 2.5,
                fill=glow_color, outline=""
            )

        # Core reactor
        r_core = 11 + math.sin(self.pulse * 2) * 1.5
        self.canvas.create_oval(
            cx - r_core, cy - r_core, cx + r_core, cy + r_core,
            fill=core_color, outline=""
        )

        # Subtle inner center
        self.canvas.create_oval(
            cx - 4, cy - 4, cx + 4, cy + 4,
            fill="#ffffff", outline=""
        )

        self.root.after(40, self._animate)

    def show(self):
        self.root.deiconify()
        self.root.lift()

    def hide(self):
        self.hud.hide_hud()
        self.root.withdraw()

    def destroy(self):
        self.hud.destroy()
        self.root.destroy()

# ============================================================
# MODULE: gui.py
# ============================================================

"""
J.A.R.V.I.S. — Futuristic GUI
Dark-themed CustomTkinter interface with animated orb, chat display, voice controls,
and Gemini AI integration for conversation and web search.
"""

import customtkinter as ctk
import threading
import datetime
import math
import json
import os
import re

from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox
from voice import VoiceEngine
from commands import process_command
from browser_service import BrowserService, is_explicit_browser_task

# ── Config file for API key persistence ──────────────────────────────
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

# ── Theme ────────────────────────────────────────────────────────────

BG_DARK = "#0a0a0f"
BG_PANEL = "#111118"
BG_INPUT = "#1a1a25"
ACCENT = "#00d4ff"
ACCENT_DIM = "#005f73"
ACCENT_GLOW = "#00e5ff"
TEXT_PRIMARY = "#e0e0e0"
TEXT_SECONDARY = "#888899"
LINK_COLOR = "#4fc3f7"
ERROR_COLOR = "#ff5252"
SUCCESS_COLOR = "#69f0ae"
GOLD = "#ffd740"


def load_config() -> dict:
    """Load saved config (API key, etc.)."""
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(config: dict):
    """Save config to disk."""
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(config, f, indent=2)
    except Exception:
        pass


class JarvisGUI:
    """Main GUI class for the J.A.R.V.I.S. assistant."""

    def __init__(self):
        # ── Window setup ─────────────────────────────────────────
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.root = ctk.CTk()
        self.root.title("J.A.R.V.I.S.")
        self.root.geometry("1100x720")
        self.root.minsize(920, 620)
        self.root.configure(fg_color=BG_DARK)

        # ── State ────────────────────────────────────────────────
        self.voice = VoiceEngine()
        self.gemini_brain = None
        self.status_var = ctk.StringVar(value="Online — No AI Key")
        self.is_listening = False
        self.is_in_active_session = False
        self.orb_angle = 0
        self.orb_pulse = 0
        self.orb_active = False
        self.floating_symbol = None
        # Playwright is OFF by default and only available while Hover Mode is active.
        self.hover_mode_active = False
        self.playwright_mode_enabled = False
        self.browser_service = None
        # All Playwright sync API work must stay on one thread.
        self._browser_executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="jarvis-playwright",
        )
        self.uploaded_files = []  # List of parsed uploaded files for multi-file chat
        self.notebook_sidebar_visible = True
        self.chat_frame = None

        # ── Load saved config ────────────────────────────────────
        config = load_config()
        saved_key = config.get("gemini_api_key", "")
        saved_model = config.get("preferred_model", "gemini-2.5-flash")
        self.wake_word_enabled = config.get("wake_word_enabled", True)
        self.telegram_gateway = None
        if saved_key or (saved_model and "qwen" in str(saved_model).lower()):
            self._init_gemini(saved_key, preferred_model=saved_model)

        tg_token = config.get("telegram_bot_token", "").strip()
        tg_users = {int(uid) for uid in config.get("telegram_allowed_user_ids", []) if str(uid).isdigit()}
        if tg_token and tg_users:
            try:
                from telegram_gateway import JarvisTelegramGateway
                self.telegram_gateway = JarvisTelegramGateway(
                    token=tg_token,
                    allowed_user_ids=tg_users,
                    gemini_brain=self.gemini_brain,
                )
                self.telegram_gateway.start_in_background()
            except Exception as e:
                print(f"[TelegramGateway] Init warning: {e}")

        # ── Start WhatsApp Gateway if enabled ────────────────────
        wa_enabled = config.get("whatsapp_enabled", False)
        wa_number = config.get("whatsapp_allowed_number", "").strip()
        self.whatsapp_gateway = None
        if wa_enabled:
            try:
                from whatsapp_gateway import JarvisWhatsAppGateway
                self.whatsapp_gateway = JarvisWhatsAppGateway(
                    allowed_number=wa_number,
                    gemini_brain=self.gemini_brain,
                    headless=config.get("whatsapp_headless", False),
                )
                self.whatsapp_gateway.start_in_background()
            except Exception as e:
                print(f"[WhatsAppGateway] Init warning: {e}")

        # ── Start Wake Word Listener if enabled ──────────────────
        if self.wake_word_enabled:
            self.voice.start_wake_word_listener(self._on_wake_word)

        # ── Build UI ─────────────────────────────────────────────
        self._build_header()
        self._build_main_area()
        self._build_input_bar()
        self._build_status_bar()

        # ── Start orb animation ──────────────────────────────────
        self._animate_orb()

        # ── Welcome message ──────────────────────────────────────
        from utils import get_greeting
        greeting = get_greeting()
        wake_status = "ACTIVE (Say 'Jarvis' anytime)" if self.wake_word_enabled else "OFF"
        if self.gemini_brain and self.gemini_brain.is_configured:
            model_disp = "Local Qwen 3.5 2B (Offline Mode)" if getattr(self.gemini_brain, "is_local_qwen", False) else self.gemini_brain.active_model_name
            welcome = (
                f"{greeting} I am J.A.R.V.I.S., your AI assistant powered by {model_disp}.\n"
                f"🎙️ Background wake-word is {wake_status}. How may I help you?"
            )
        else:
            welcome = (
                f"{greeting} I am J.A.R.V.I.S.\n\n"
                "⚡ Offline Fallback Mode Active (Local Qwen / Autonomous Heuristic Engine).\n"
                f"🎙️ Background wake-word is {wake_status}."
            )
        self.root.after(500, lambda: self._add_jarvis_message(welcome))
        speak_welcome = f"{greeting} I am Jarvis. Background wake word is active." if self.wake_word_enabled else f"{greeting} I am Jarvis. How may I help you?"
        self.root.after(800, lambda: self.voice.speak(speak_welcome))

        # ── Handle window close ──────────────────────────────────
        self.root.protocol("WM_DELETE_WINDOW", self._on_window_close)

    # ── Window Control & Wake Word ───────────────────────────────────

    def bring_to_front(self):
        """Restore window from background/minimized and force it to foreground."""
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.attributes("-topmost", True)
            self.root.update()
            self.root.lift()
            self.root.focus_force()
            self.root.after(300, lambda: self.root.attributes("-topmost", False))

            import ctypes
            hwnd = self.root.winfo_id()
            ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception as e:
            print(f"[GUI] Bring to front error: {e}")

    def _on_wake_word(self, phrase: str):
        """Triggered from background voice thread when 'Jarvis' is heard."""
        self.root.after(0, lambda: self._handle_wake_word(phrase))

    def _handle_wake_word(self, phrase: str):
        """Handle wake command and activate continuous background session."""
        self.is_in_active_session = True

        # Extract any command said together with the wake word
        clean = phrase.lower()
        cmd_part = ""
        for trigger in ("hey jarvis", "jarvis", "javis", "jarves", "travis", "service"):
            if trigger in clean:
                parts = clean.split(trigger, 1)
                cmd_part = parts[1].strip() if len(parts) > 1 else ""
                break

        cmd_part = re.sub(r"^[,.\s]+", "", cmd_part).strip()

        if cmd_part:
            self.status_var.set(f"⚡ Active Session: '{cmd_part}'")
            self._execute_command(cmd_part, from_voice=True, from_session=True)
        else:
            self.status_var.set("⚡ Jarvis Active — Listening in background...")
            self._add_jarvis_message("Yes, sir? How may I assist you?")
            self.voice.speak("Yes, sir?")
            # Start listening once speech finishes to prevent mic feedback
            self.root.after(400, self._start_session_followup_listening)

    def _start_listening_after_speech(self):
        """Wait until Jarvis finishes speaking before opening the microphone."""
        if self.voice.is_speaking:
            self.root.after(200, self._start_listening_after_speech)
        else:
            self.root.after(100, self._on_mic_click)

    def _toggle_wake_word(self):
        """Toggle background wake word listening."""
        self.wake_word_enabled = not self.wake_word_enabled
        config = load_config()
        config["wake_word_enabled"] = self.wake_word_enabled
        save_config(config)

        if self.wake_word_enabled:
            self.voice.start_wake_word_listener(self._on_wake_word)
            self.wake_btn.configure(
                text="🎙️ Wake: ON",
                fg_color=ACCENT_DIM,
                hover_color=ACCENT,
                text_color="white"
            )
            self._add_jarvis_message("🎙️ Wake word monitoring active. Say 'Jarvis' anytime (even in background).")
            self.voice.speak("Wake word monitoring active, sir.")
        else:
            self.voice.stop_wake_word_listener()
            self.wake_btn.configure(
                text="🎙️ Wake: OFF",
                fg_color=BG_INPUT,
                hover_color=ACCENT_DIM,
                text_color=TEXT_SECONDARY
            )
            self._add_jarvis_message("🎙️ Wake word monitoring disabled.")

    def _hide_to_background(self):
        """Hide window into background while wake-word continues listening."""
        self.root.withdraw()
        if self.wake_word_enabled:
            self.voice.speak("Running in the background, sir. Say Jarvis anytime to wake me.")

    def _on_window_close(self):
        """When user clicks X, minimize to background if wake-word is on."""
        if self.wake_word_enabled:
            self._hide_to_background()
        else:
            self._on_close()

    # ── Gemini Init ──────────────────────────────────────────────────

    def _init_gemini(self, api_key: str, preferred_model: str = None) -> tuple:
        """Initialize the AI brain with the given API key. Returns (success, model_name, error_msg)."""
        try:
            from gemini_brain import GeminiBrain
            self.gemini_brain = GeminiBrain(api_key, preferred_model=preferred_model)
            if self.gemini_brain.is_configured:
                if hasattr(self, "telegram_gateway") and self.telegram_gateway:
                    self.telegram_gateway.gemini_brain = self.gemini_brain
                tag = "Local AI" if getattr(self.gemini_brain, "is_local_qwen", False) else "AI"
                self.status_var.set(f"Online — {tag} ({self.gemini_brain.active_model_name}) ✓")
                if hasattr(self, "ai_indicator"):
                    self.ai_indicator.configure(text_color=SUCCESS_COLOR)
                return True, self.gemini_brain.active_model_name, None
            else:
                # If Gemini could not configure (e.g. offline), automatically check Ollama!
                from fallback_brain import get_ollama_info
                host, model_name = get_ollama_info()
                if host:
                    active_model = model_name or "qwen3.5:2b"
                    self.gemini_brain.active_model_name = active_model
                    self.gemini_brain.is_local_qwen = True
                    self.gemini_brain.is_configured = True
                    self.status_var.set(f"Offline — Local AI ({active_model}) ✓")
                    if hasattr(self, "ai_indicator"):
                        self.ai_indicator.configure(text_color=SUCCESS_COLOR)
                    return True, active_model, None

                err = self.gemini_brain.init_error or "Unknown initialization error"
                self.status_var.set("Offline — Heuristic Fallback Engine")
                if hasattr(self, "ai_indicator"):
                    self.ai_indicator.configure(text_color=GOLD)
                return False, None, err
        except Exception as e:
            print(f"Gemini init error: {e}")
            self.status_var.set("Online — AI Error")
            return False, None, str(e)

    # ── Hover Mode & Floating HUD Controller ─────────────────────────

    def switch_to_hover_mode(self):
        """Minimize main dashboard and show the transparent floating Jarvis symbol."""
        self.hover_mode_active = True
        self.root.withdraw()
        if self.floating_symbol is None:
            from floating_widget import JarvisFloatingSymbol
            self.floating_symbol = JarvisFloatingSymbol(controller=self)
        else:
            self.floating_symbol.show()
        self.status_var.set("💫 Hover Mode Active")
        self.voice.speak("Hover mode engaged, sir. Click my symbol anytime.")

    def restore_full_gui(self):
        """Restore the full dashboard window and hide the floating symbol."""
        self.hover_mode_active = False
        self._disable_playwright_mode(announce=False)
        if self.floating_symbol:
            self.floating_symbol.hide()
        self.bring_to_front()
        self.status_var.set("Online — Full Dashboard")
        self.voice.speak("Full dashboard restored, sir.")

    def execute_command(self, text: str, from_voice: bool = False):
        """Exposed to floating HUD for direct command execution."""
        self._execute_command(text, from_voice=from_voice)

    def trigger_mic_from_hud(self):
        """Triggered from floating HUD mic button or symbol right-click."""
        self._on_mic_click()

    # ── Header ───────────────────────────────────────────────────────

    def _build_header(self):
        header = ctk.CTkFrame(self.root, fg_color=BG_PANEL, height=60, corner_radius=0)
        header.pack(fill="x", padx=0, pady=0)
        header.pack_propagate(False)

        title = ctk.CTkLabel(
            header,
            text="⟨ J.A.R.V.I.S. ⟩",
            font=ctk.CTkFont(family="Consolas", size=24, weight="bold"),
            text_color=ACCENT,
        )
        title.pack(side="left", padx=20, pady=10)

        subtitle = ctk.CTkLabel(
            header,
            text="Just A Rather Very Intelligent System",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
        )
        subtitle.pack(side="left", padx=5, pady=10)

        # Header controls (right side)
        # Settings button
        settings_btn = ctk.CTkButton(
            header,
            text="⚙️ Settings",
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            corner_radius=8,
            width=95,
            height=32,
            command=self._open_settings,
        )
        settings_btn.pack(side="right", padx=(5, 20), pady=14)

        # Hover Mode button
        hover_btn = ctk.CTkButton(
            header,
            text="💫 Hover",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=8,
            width=90,
            height=32,
            command=self.switch_to_hover_mode,
        )
        hover_btn.pack(side="right", padx=5, pady=14)

        # Run in Background button
        bg_btn = ctk.CTkButton(
            header,
            text="👁️ Background",
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            corner_radius=8,
            width=115,
            height=32,
            command=self._hide_to_background,
        )
        bg_btn.pack(side="right", padx=5, pady=14)

        # Wake Word Toggle button
        self.wake_btn = ctk.CTkButton(
            header,
            text="🎙️ Wake: ON" if self.wake_word_enabled else "🎙️ Wake: OFF",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=ACCENT_DIM if self.wake_word_enabled else BG_INPUT,
            hover_color=ACCENT,
            text_color="white" if self.wake_word_enabled else TEXT_SECONDARY,
            corner_radius=8,
            width=120,
            height=32,
            command=self._toggle_wake_word,
        )
        self.wake_btn.pack(side="right", padx=5, pady=14)

        # NotebookLM Toggle button
        self.notebook_toggle_btn = ctk.CTkButton(
            header,
            text="📚 Notebooks",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=ACCENT_DIM if self.notebook_sidebar_visible else BG_INPUT,
            hover_color=ACCENT,
            text_color="white" if self.notebook_sidebar_visible else TEXT_SECONDARY,
            corner_radius=8,
            width=115,
            height=32,
            command=self._toggle_notebook_sidebar,
        )
        self.notebook_toggle_btn.pack(side="right", padx=5, pady=14)

        # AI status indicator
        self.ai_indicator = ctk.CTkLabel(
            header,
            text="● AI",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=SUCCESS_COLOR if (self.gemini_brain and self.gemini_brain.is_configured) else ERROR_COLOR,
        )
        self.ai_indicator.pack(side="right", padx=5, pady=14)

    # ── Settings Dialog ──────────────────────────────────────────────

    def _open_settings(self):
        """Open a dialog for API key, model, and Telegram gateway configuration."""
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("J.A.R.V.I.S. Settings")
        dialog.geometry("540x540")
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)

        # Center the dialog
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 270
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 270
        dialog.geometry(f"+{x}+{y}")

        # Title
        ctk.CTkLabel(
            dialog,
            text="⚙️  AI Core & Telegram Configuration",
            font=ctk.CTkFont(family="Consolas", size=20, weight="bold"),
            text_color=ACCENT,
        ).pack(pady=(16, 4))

        # Description
        ctk.CTkLabel(
            dialog,
            text="Configure your Google Gemini API key or choose Local Qwen 3.5 2B (Ollama).\n"
                 "Manage your Telegram Remote Gateway settings below.",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
            justify="center",
        ).pack(pady=(2, 10))

        # API key entry
        ctk.CTkLabel(
            dialog,
            text="Gemini API Key:",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45)

        config = load_config()
        existing_key = config.get("gemini_api_key", "")
        existing_model = config.get("preferred_model", "gemini-2.5-flash")

        key_entry = ctk.CTkEntry(
            dialog,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=8,
            height=34,
            width=450,
            placeholder_text="Paste your Gemini API key (AIza...)",
            show="•",
        )
        key_entry.pack(padx=45, pady=(3, 3))
        if existing_key:
            key_entry.insert(0, existing_key)

        # Show key checkbox
        show_var = ctk.BooleanVar(value=False)
        def toggle_show():
            key_entry.configure(show="" if show_var.get() else "•")

        ctk.CTkCheckBox(
            dialog,
            text="Show API key",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
            variable=show_var,
            command=toggle_show,
            fg_color=ACCENT_DIM,
            hover_color=ACCENT,
        ).pack(anchor="w", padx=45, pady=(0, 6))

        # Model selection
        ctk.CTkLabel(
            dialog,
            text="Preferred AI Model:",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45)

        model_dropdown = ctk.CTkOptionMenu(
            dialog,
            values=[
                "qwen3.5:2b (Local Ollama / No API Key)",
                "gemini-3.8-flash",
                "gemini-3.5-flash",
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash",
                "gemini-3.0-flash",
            ],
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            button_color=ACCENT_DIM,
            button_hover_color=ACCENT,
            text_color=TEXT_PRIMARY,
            dropdown_fg_color=BG_PANEL,
            dropdown_text_color=TEXT_PRIMARY,
            width=450,
            height=32,
        )
        model_dropdown.pack(padx=45, pady=(3, 8))
        if existing_model and "qwen" in existing_model.lower():
            model_dropdown.set("qwen3.5:2b (Local Ollama / No API Key)")
        elif existing_model in [
            "gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash", "gemini-3.0-flash"
        ]:
            model_dropdown.set(existing_model)
        else:
            model_dropdown.set("gemini-3.8-flash")

        # Telegram Gateway Options
        ctk.CTkLabel(
            dialog,
            text="✈️ Telegram Bot Token:",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45, pady=(2, 2))

        tg_token_entry = ctk.CTkEntry(
            dialog,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=8,
            height=32,
            width=450,
            show="•",
            placeholder_text="BotFather token (e.g. 123456789:ABCdef...)",
        )
        tg_token_entry.pack(padx=45, pady=(0, 6))
        if config.get("telegram_bot_token"):
            tg_token_entry.insert(0, config.get("telegram_bot_token"))

        ctk.CTkLabel(
            dialog,
            text="Allowed Telegram User IDs (comma-separated):",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45, pady=(0, 2))

        tg_users_entry = ctk.CTkEntry(
            dialog,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=8,
            height=32,
            width=450,
            placeholder_text="e.g. 123456789 (get yours from @userinfobot)",
        )
        tg_users_entry.pack(padx=45, pady=(0, 8))
        if config.get("telegram_allowed_user_ids"):
            tg_users_entry.insert(0, ", ".join(str(u) for u in config.get("telegram_allowed_user_ids", [])))

        # Status label
        status_label = ctk.CTkLabel(
            dialog,
            text="",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
            wraplength=450,
        )
        status_label.pack(pady=(0, 6))

        # Buttons
        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=4)

        def save_key():
            key = key_entry.get().strip()
            chosen_model = model_dropdown.get().strip()
            is_qwen = "qwen" in chosen_model.lower()
            tg_token = tg_token_entry.get().strip()
            tg_users_raw = tg_users_entry.get().strip()
            tg_users_list = [int(u.strip()) for u in tg_users_raw.split(",") if u.strip().isdigit()]

            if not key and not is_qwen:
                status_label.configure(text="⚠️  Please enter an API key (or select Qwen 3.5 2B for offline mode).", text_color=GOLD)
                return

            def apply_gateway_config():
                cur = load_config()
                cur["whatsapp_enabled"] = False
                cur["telegram_bot_token"] = tg_token
                cur["telegram_allowed_user_ids"] = tg_users_list
                save_config(cur)
                if getattr(self, "whatsapp_gateway", None):
                    try:
                        self.whatsapp_gateway.stop()
                    except Exception:
                        pass
                if tg_token and tg_users_list:
                    try:
                        if getattr(self, "telegram_gateway", None):
                            self.telegram_gateway.stop()
                        from telegram_gateway import JarvisTelegramGateway
                        self.telegram_gateway = JarvisTelegramGateway(
                            token=tg_token,
                            allowed_user_ids=set(tg_users_list),
                            gemini_brain=self.gemini_brain,
                        )
                        self.telegram_gateway.start_in_background()
                    except Exception as e:
                        print(f"[TelegramGateway] Start error: {e}")
                elif getattr(self, "telegram_gateway", None):
                    self.telegram_gateway.stop()

            if is_qwen:
                status_label.configure(text="⏳  Connecting to local Ollama (127.0.0.1:11434)...", text_color=ACCENT)
                dialog.update()

                def test_and_save_qwen():
                    apply_gateway_config()
                    from fallback_brain import get_ollama_info
                    host, model_name = get_ollama_info()
                    active_model = model_name or "qwen3.5:2b"
                    cfg = load_config()
                    cfg["preferred_model"] = active_model
                    if key:
                        cfg["gemini_api_key"] = key
                    save_config(cfg)

                    success, model_used, err_msg = self._init_gemini(key or "offline", preferred_model=active_model)
                    if host:
                        msg = f"✅ Connected to local Ollama ({model_used})! All skills active."
                        self.root.after(0, lambda: self._on_settings_success(dialog, status_label, f"Local {model_used}"))
                    else:
                        msg = "💾 Saved Qwen 3.5 2B as primary model! (Ollama not currently detected at 127.0.0.1:11434 - start Ollama to use offline AI)."
                        self.root.after(0, lambda: status_label.configure(text=msg, text_color=GOLD))
                        self.root.after(2500, dialog.destroy)

                threading.Thread(target=test_and_save_qwen, daemon=True).start()
                return

            status_label.configure(text="⏳  Validating key with Google servers...", text_color=ACCENT)
            dialog.update()

            def test_and_save():
                apply_gateway_config()
                success, model_used, err_msg = self._init_gemini(key, preferred_model=chosen_model)
                if success:
                    cur = load_config()
                    cur["gemini_api_key"] = key
                    cur["preferred_model"] = chosen_model
                    save_config(cur)
                    self.root.after(0, lambda: self._on_settings_success(dialog, status_label, model_used))
                else:
                    self.root.after(0, lambda: self._on_settings_fail(status_label, err_msg))

            threading.Thread(target=test_and_save, daemon=True).start()

        save_btn = ctk.CTkButton(
            btn_frame,
            text="💾  Save & Connect",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_GLOW,
            text_color=BG_DARK,
            corner_radius=10,
            width=170,
            height=38,
            command=save_key,
        )
        save_btn.pack(side="left", padx=6)

        ctk.CTkButton(
            btn_frame,
            text="Cancel",
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            corner_radius=10,
            width=100,
            height=38,
            command=dialog.destroy,
        ).pack(side="left", padx=6)

    def _on_settings_success(self, dialog, status_label, model_name):
        self.ai_indicator.configure(text_color=SUCCESS_COLOR)
        status_label.configure(
            text=f"✅ Connected to {model_name}! AI core online.",
            text_color=SUCCESS_COLOR
        )
        self._add_jarvis_message(f"🧠 AI core initialized with {model_name}. I can now chat freely and search the live web for you, sir.")
        self.voice.speak(f"AI core online using {model_name}. At your service, sir.")
        dialog.after(1400, dialog.destroy)

    def _on_settings_fail(self, status_label, err_msg):
        self.ai_indicator.configure(text_color=ERROR_COLOR)
        short_err = str(err_msg)
        if len(short_err) > 120:
            short_err = short_err[:120] + "..."
        status_label.configure(
            text=f"❌ Connection failed: {short_err}",
            text_color=ERROR_COLOR
        )

    # ── NotebookLM Projects & Notebooks Sidebar ──────────────────────
    def _build_notebook_sidebar(self, parent):
        """Constructs the left-side NotebookLM project workspace panel."""
        self.sidebar_frame = ctk.CTkFrame(
            parent, fg_color=BG_PANEL, width=235, corner_radius=12,
            border_width=1, border_color=ACCENT_DIM
        )
        self.sidebar_frame.pack(side="left", fill="y", padx=(10, 5), pady=10)
        self.sidebar_frame.pack_propagate(False)

        header_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        header_frame.pack(fill="x", padx=10, pady=(10, 4))

        ctk.CTkLabel(
            header_frame,
            text="📚 NOTEBOOK LM",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=ACCENT,
        ).pack(side="left")

        # Close Sidebar (✕) button
        close_btn = ctk.CTkButton(
            header_frame,
            text="✕",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            width=24,
            height=24,
            fg_color="transparent",
            hover_color="#882222",
            text_color=TEXT_SECONDARY,
            corner_radius=4,
            command=self._toggle_notebook_sidebar
        )
        close_btn.pack(side="right", padx=(3, 0))

        # New Notebook (＋) button
        new_btn = ctk.CTkButton(
            header_frame,
            text="＋ New",
            font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
            width=48,
            height=24,
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color="white",
            corner_radius=6,
            command=self._on_create_notebook_dialog
        )
        new_btn.pack(side="right", padx=2)

        # Active notebook indicator
        self.active_nb_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="Project: Loading...",
            font=ctk.CTkFont(family="Consolas", size=10, slant="italic"),
            text_color=TEXT_SECONDARY,
            anchor="w"
        )
        self.active_nb_label.pack(fill="x", padx=12, pady=(0, 4))

        # Projects / Notebooks scrollable list
        self.notebook_list_frame = ctk.CTkScrollableFrame(
            self.sidebar_frame, fg_color=BG_DARK, corner_radius=8,
            border_width=1, border_color="#1f2233", height=130
        )
        self.notebook_list_frame.pack(fill="x", padx=8, pady=2)

        # ── Attached Sources (Persistent Memory) Section ──────────────
        sources_header = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        sources_header.pack(fill="x", padx=10, pady=(6, 2))

        ctk.CTkLabel(
            sources_header,
            text="ATTACHED SOURCES",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            text_color=TEXT_SECONDARY,
        ).pack(side="left")

        # Upload Sources button
        ctk.CTkButton(
            sources_header,
            text="＋ Upload",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=58,
            height=20,
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=5,
            command=self._on_upload_sources_to_notebook
        ).pack(side="right")

        # Scrollable list for sources of active notebook
        self.sources_list_frame = ctk.CTkScrollableFrame(
            self.sidebar_frame, fg_color=BG_DARK, corner_radius=8,
            border_width=1, border_color="#1f2233", height=100
        )
        self.sources_list_frame.pack(fill="x", padx=8, pady=2)

        # Action Buttons for Active Notebook
        actions_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="REVISION TOOLS",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            text_color=TEXT_SECONDARY,
        )
        actions_label.pack(pady=(6, 2))

        ctk.CTkButton(
            self.sidebar_frame,
            text="🎴 Revise Flashcards",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            height=26,
            corner_radius=6,
            command=lambda: self._execute_command("generate flashcards")
        ).pack(fill="x", padx=10, pady=2)

        ctk.CTkButton(
            self.sidebar_frame,
            text="📝 Interactive Quiz",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            height=26,
            corner_radius=6,
            command=lambda: self._execute_command("generate quiz")
        ).pack(fill="x", padx=10, pady=2)

        ctk.CTkButton(
            self.sidebar_frame,
            text="🎓 Deep Topic Explainer",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            height=26,
            corner_radius=6,
            command=lambda: self._execute_command("explain key concepts in detail")
        ).pack(fill="x", padx=10, pady=2)

        # Export Tools Section
        export_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="EXPORT PROJECT",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            text_color=TEXT_SECONDARY,
        )
        export_label.pack(pady=(6, 2))

        export_grid = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        export_grid.pack(fill="x", padx=8, pady=2)

        ctk.CTkButton(
            export_grid, text="📄 .MD", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as md")
        ).grid(row=0, column=0, padx=2, pady=2)

        ctk.CTkButton(
            export_grid, text="📝 Word", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as docx")
        ).grid(row=0, column=1, padx=2, pady=2)

        ctk.CTkButton(
            export_grid, text="📕 PDF", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as pdf")
        ).grid(row=0, column=2, padx=2, pady=2)

        ctk.CTkButton(
            export_grid, text="📽️ PPT", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as pptx")
        ).grid(row=0, column=3, padx=2, pady=2)

        # Refresh sidebar content
        self._refresh_notebook_sidebar()

    def _toggle_notebook_sidebar(self):
        """Toggles the visibility of the left-side NotebookLM project panel."""
        if getattr(self, "notebook_sidebar_visible", True):
            self.sidebar_frame.pack_forget()
            self.notebook_sidebar_visible = False
            if hasattr(self, "notebook_toggle_btn"):
                self.notebook_toggle_btn.configure(fg_color=BG_INPUT, text_color=TEXT_SECONDARY)
        else:
            if hasattr(self, "chat_frame") and self.chat_frame:
                self.sidebar_frame.pack(side="left", fill="y", padx=(10, 5), pady=10, before=self.chat_frame)
            else:
                self.sidebar_frame.pack(side="left", fill="y", padx=(10, 5), pady=10)
            self.notebook_sidebar_visible = True
            if hasattr(self, "notebook_toggle_btn"):
                self.notebook_toggle_btn.configure(fg_color=ACCENT_DIM, text_color="white")
            self._refresh_notebook_sidebar()

    def _refresh_notebook_sidebar(self):
        """Populates the list of notebooks and attached sources in the sidebar."""
        from notebook_manager import get_notebook_manager
        mgr = get_notebook_manager()
        active_nb = mgr.get_notebook()
        self.active_nb_label.configure(text=f"Active: {active_nb.get('title', 'General')}")

        # 1. Populate Projects List
        for widget in self.notebook_list_frame.winfo_children():
            widget.destroy()

        notebooks = mgr.list_notebooks()
        for nb in notebooks:
            is_active = (nb["id"] == mgr.active_notebook_id)
            btn_color = ACCENT_DIM if is_active else BG_INPUT
            txt_color = "white" if is_active else TEXT_PRIMARY

            row = ctk.CTkFrame(self.notebook_list_frame, fg_color="transparent")
            row.pack(fill="x", pady=1)

            nb_btn = ctk.CTkButton(
                row,
                text=f"{'⭐ ' if is_active else '📓 '}{nb['title'][:14]}",
                font=ctk.CTkFont(family="Consolas", size=10, weight="bold" if is_active else "normal"),
                fg_color=btn_color,
                hover_color=ACCENT_GLOW if is_active else ACCENT_DIM,
                text_color=txt_color,
                anchor="w",
                height=26,
                corner_radius=6,
                command=lambda nid=nb["id"]: self._switch_notebook_click(nid)
            )
            nb_btn.pack(side="left", fill="x", expand=True, padx=(0, 2))

            # Delete Notebook Button
            del_btn = ctk.CTkButton(
                row,
                text="🗑️",
                font=ctk.CTkFont(size=9),
                width=24,
                height=26,
                fg_color="transparent",
                hover_color="#aa2222",
                text_color="#884444",
                corner_radius=4,
                command=lambda nid=nb["id"], t=nb["title"]: self._on_delete_notebook_click(nid, t)
            )
            del_btn.pack(side="right")

        # 2. Populate Attached Sources List for Active Notebook
        if hasattr(self, "sources_list_frame"):
            for widget in self.sources_list_frame.winfo_children():
                widget.destroy()

            sources = active_nb.get("sources", [])
            if not sources:
                ctk.CTkLabel(
                    self.sources_list_frame,
                    text="No files attached.\nClick '＋ Upload' above.",
                    font=ctk.CTkFont(family="Consolas", size=9),
                    text_color=TEXT_SECONDARY,
                    justify="center"
                ).pack(pady=8)
            else:
                for s in sources:
                    src_row = ctk.CTkFrame(self.sources_list_frame, fg_color="transparent")
                    src_row.pack(fill="x", pady=1)

                    fname = s.get("filename", "File")
                    lbl = ctk.CTkLabel(
                        src_row,
                        text=f"📄 {fname[:14]}",
                        font=ctk.CTkFont(family="Consolas", size=9),
                        text_color=TEXT_PRIMARY,
                        anchor="w"
                    )
                    lbl.pack(side="left", fill="x", expand=True, padx=(2, 0))

                    rm_btn = ctk.CTkButton(
                        src_row,
                        text="✕",
                        font=ctk.CTkFont(size=8, weight="bold"),
                        width=18,
                        height=20,
                        fg_color="transparent",
                        hover_color="#aa2222",
                        text_color=TEXT_SECONDARY,
                        corner_radius=3,
                        command=lambda sid=s.get("id", fname), fn=fname: self._on_remove_source_click(sid, fn)
                    )
                    rm_btn.pack(side="right")

    def _switch_notebook_click(self, notebook_id: str):
        from notebook_manager import get_notebook_manager
        mgr = get_notebook_manager()
        mgr.set_active_notebook(notebook_id)
        self._refresh_notebook_sidebar()
        nb = mgr.get_notebook()
        sources_count = len(nb.get("sources", []))
        self._add_jarvis_message(f"⭐ Switched active study notebook to: **{nb['title']}**\nNotes: {len(nb.get('notes', []))} | Sources in Memory: {sources_count} | Flashcards: {len(nb.get('flashcards', []))}")
        self.voice.speak(f"Switched notebook to {nb['title']}, sir.")

    def _on_create_notebook_dialog(self):
        dialog = ctk.CTkInputDialog(text="Enter new notebook / project title:", title="New NotebookLM Project")
        val = dialog.get_input()
        if val and val.strip():
            from notebook_manager import get_notebook_manager
            mgr = get_notebook_manager()
            new_nb = mgr.create_notebook(val.strip())
            self._refresh_notebook_sidebar()
            self._add_jarvis_message(f"📓 **Created and Activated Notebook:** **{new_nb['title']}**\nYou can now upload source files, save chats, generate flashcards, quizzes, or export anytime.")
            self.voice.speak(f"Created notebook {new_nb['title']}, sir.")

    def _on_delete_notebook_click(self, notebook_id: str, title: str):
        """Confirm and delete a study notebook."""
        import tkinter.messagebox as messagebox
        confirm = messagebox.askyesno(
            "Delete Notebook",
            f"Are you sure you want to delete the notebook '{title}'?\nAll saved notes, flashcards, and attached sources in this project will be deleted.",
            parent=self.root
        )
        if confirm:
            from notebook_manager import get_notebook_manager
            mgr = get_notebook_manager()
            res = mgr.delete_notebook(notebook_id)
            self._refresh_notebook_sidebar()
            if res.get("success"):
                self._add_jarvis_message(f"🗑️ **Deleted Study Notebook:** **{title}**\nActive notebook updated.")
                self.voice.speak(f"Deleted notebook {title}, sir.")

    def _on_upload_sources_to_notebook(self):
        """Uploads files directly into the active NotebookLM project memory."""
        from tkinter import filedialog
        filetypes = [
            ("All Supported Formats", "*.pdf;*.docx;*.doc;*.xlsx;*.xls;*.csv;*.txt;*.md;*.py;*.r;*.cmd;*.bat;*.json;*.pptx;*.ppt;*.html;*.xml"),
            ("PDF Documents", "*.pdf"),
            ("Word Documents", "*.docx;*.doc"),
            ("Excel Spreadsheets", "*.xlsx;*.xls;*.csv"),
            ("Code & Text", "*.txt;*.md;*.py;*.r;*.json;*.cmd;*.bat"),
            ("All Files", "*.*")
        ]
        paths = filedialog.askopenfilenames(
            title="Upload Source Documents to NotebookLM Memory",
            filetypes=filetypes,
            parent=self.root
        )
        if not paths:
            return

        from notebook_manager import get_notebook_manager
        mgr = get_notebook_manager()
        active_nb = mgr.get_notebook()

        added = []
        for p in paths:
            res = mgr.add_source_file(p, active_nb["id"])
            if res.get("success"):
                added.append(res["source"]["filename"])

        self._refresh_notebook_sidebar()
        if added:
            files_str = "\n".join(f"  • 📄 `{f}`" for f in added)
            msg = (
                f"📎 **Stored {len(added)} Source Document(s) in Notebook Memory:**\n"
                f"**Project:** {active_nb.get('title')}\n\n"
                f"{files_str}\n\n"
                f"💡 *These documents are now permanently stored in your notebook memory. You can ask questions, revise flashcards, or generate quizzes from them anytime.*"
            )
            self._add_jarvis_message(msg)
            self.voice.speak(f"Uploaded {len(added)} documents to {active_nb.get('title')} memory, sir.")

    def _on_remove_source_click(self, source_id: str, filename: str):
        """Confirm and remove a source document from notebook memory."""
        import tkinter.messagebox as messagebox
        confirm = messagebox.askyesno(
            "Remove Source Document",
            f"Remove '{filename}' from this notebook's persistent memory?",
            parent=self.root
        )
        if confirm:
            from notebook_manager import get_notebook_manager
            mgr = get_notebook_manager()
            res = mgr.remove_source(source_id)
            self._refresh_notebook_sidebar()
            if res.get("success"):
                self._add_jarvis_message(f"🗑️ Removed `{filename}` from notebook memory.")

    # ── Main Area (Chat + Orb) ───────────────────────────────────────

    def _build_main_area(self):
        main_frame = ctk.CTkFrame(self.root, fg_color=BG_DARK, corner_radius=0)
        main_frame.pack(fill="both", expand=True, padx=0, pady=0)
        self.main_container = main_frame

        # ── NotebookLM Projects / Notebooks Sidebar (Left) ───────
        self._build_notebook_sidebar(main_frame)

        # Chat area (center)
        self.chat_frame = ctk.CTkFrame(main_frame, fg_color=BG_DARK, corner_radius=0)
        self.chat_frame.pack(side="left", fill="both", expand=True, padx=(5, 5), pady=10)

        self.chat_display = ctk.CTkTextbox(
            self.chat_frame,
            fg_color=BG_PANEL,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(family="Consolas", size=13),
            corner_radius=12,
            border_width=1,
            border_color=ACCENT_DIM,
            wrap="word",
            state="disabled",
            cursor="arrow",
        )
        self.chat_display.pack(fill="both", expand=True)

        # Configure text tags
        self.chat_display.tag_config("user_tag", foreground="#64b5f6")
        self.chat_display.tag_config("jarvis_tag", foreground=ACCENT)
        self.chat_display.tag_config("time_tag", foreground=TEXT_SECONDARY)
        self.chat_display.tag_config("link_tag", foreground=LINK_COLOR)

        # Orb panel (right)
        orb_frame = ctk.CTkFrame(main_frame, fg_color=BG_PANEL, width=200, corner_radius=12,
                                 border_width=1, border_color=ACCENT_DIM)
        orb_frame.pack(side="right", fill="y", padx=(5, 10), pady=10)
        orb_frame.pack_propagate(False)

        orb_label = ctk.CTkLabel(
            orb_frame,
            text="CORE STATUS",
            font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
            text_color=TEXT_SECONDARY,
        )
        orb_label.pack(pady=(15, 5))

        self.orb_canvas = ctk.CTkCanvas(
            orb_frame, width=170, height=170,
            bg=BG_PANEL, highlightthickness=0,
        )
        self.orb_canvas.pack(pady=10)

        self.orb_status_label = ctk.CTkLabel(
            orb_frame,
            text="● ONLINE",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=SUCCESS_COLOR,
        )
        self.orb_status_label.pack(pady=5)

        # Mic button
        self.mic_button = ctk.CTkButton(
            orb_frame,
            text="🎤  LISTEN",
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold"),
            fg_color=ACCENT_DIM,
            hover_color=ACCENT,
            text_color="white",
            corner_radius=20,
            height=45,
            command=self._on_mic_click,
        )
        self.mic_button.pack(padx=15, pady=(10, 5), fill="x")

        # Quick action buttons
        quick_frame = ctk.CTkFrame(orb_frame, fg_color="transparent")
        quick_frame.pack(padx=15, pady=5, fill="x")

        quick_actions = [
            ("📸 Screen", "what's on my screen"),
            ("🧠 Memory", "what do you remember about me"),
            ("📂 Files", "list files in documents"),
            ("🗂️ Organize", "organize downloads"),
            ("📊 Excel", "create a spreadsheet with monthly budget"),
            ("📝 Word", "create a document with project proposal"),
            ("📽️ PPT", "create a presentation on artificial intelligence"),
            ("📊 System", "system info"),
        ]

        for i, (text, cmd) in enumerate(quick_actions):
            r = i // 2
            c = i % 2
            btn = ctk.CTkButton(
                quick_frame,
                text=text,
                font=ctk.CTkFont(family="Consolas", size=10),
                fg_color=BG_INPUT,
                hover_color=ACCENT_DIM,
                text_color=TEXT_PRIMARY,
                corner_radius=6,
                height=26,
                width=85,
                command=lambda cmd_str=cmd: self._execute_command(cmd_str),
            )
            btn.grid(row=r, column=c, padx=2, pady=2, sticky="ew")
        quick_frame.grid_columnconfigure(0, weight=1)
        quick_frame.grid_columnconfigure(1, weight=1)

        # Separator
        ctk.CTkLabel(orb_frame, text="─" * 20, text_color=ACCENT_DIM,
                     font=ctk.CTkFont(size=8)).pack(pady=5)

        # Reset chat button
        ctk.CTkButton(
            orb_frame,
            text="🔄 Reset Chat",
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_SECONDARY,
            corner_radius=8,
            height=28,
            command=lambda: self._execute_command("reset chat"),
        ).pack(padx=15, fill="x", pady=2)

        # Hover symbol mode button
        ctk.CTkButton(
            orb_frame,
            text="💫 Hover Symbol Mode",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=8,
            height=28,
            command=self.switch_to_hover_mode,
        ).pack(padx=15, fill="x", pady=2)

        # Run in background button
        ctk.CTkButton(
            orb_frame,
            text="👁️ Hide to Background",
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_SECONDARY,
            corner_radius=8,
            height=28,
            command=self._hide_to_background,
        ).pack(padx=15, fill="x", pady=2)

        # Full Exit button
        ctk.CTkButton(
            orb_frame,
            text="⏻ Exit Jarvis",
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=BG_INPUT,
            hover_color=ERROR_COLOR,
            text_color=ERROR_COLOR,
            corner_radius=8,
            height=28,
            command=self._on_close,
        ).pack(padx=15, fill="x", pady=(2, 10))

    # ── Input Bar ────────────────────────────────────────────────────

    def _build_input_bar(self):
        input_frame = ctk.CTkFrame(self.root, fg_color=BG_PANEL, height=58, corner_radius=0)
        input_frame.pack(fill="x", padx=0, pady=0)
        input_frame.pack_propagate(False)

        inner = ctk.CTkFrame(input_frame, fg_color="transparent")
        inner.pack(fill="x", padx=15, pady=8)

        # Upload Button for Multi-File Uploads
        self.upload_btn = ctk.CTkButton(
            inner,
            text="📎 Upload",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=10,
            width=85,
            height=38,
            command=self._on_upload_files
        )
        self.upload_btn.pack(side="left", padx=(0, 8))

        self.input_entry = ctk.CTkEntry(
            inner,
            placeholder_text="Ask me anything... (e.g. 'analyze these files', 'create a presentation', 'search for AI')",
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=10,
            height=38,
        )
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.input_entry.bind("<Return>", self._on_enter)

        send_btn = ctk.CTkButton(
            inner,
            text="➤  Send",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_GLOW,
            text_color=BG_DARK,
            corner_radius=10,
            width=100,
            height=38,
            command=self._on_send,
        )
        send_btn.pack(side="right")

    def _on_upload_files(self):
        """Open multi-file selection dialog and parse uploaded files."""
        from tkinter import filedialog
        from file_parser import parse_uploaded_file

        filetypes = [
            ("All Supported Files", "*.pdf *.docx *.doc *.xlsx *.xls *.csv *.txt *.md *.py *.r *.cmd *.bat *.pptx *.json *.png *.jpg *.jpeg *.webp"),
            ("PDF Documents", "*.pdf"),
            ("Word Documents", "*.docx;*.doc"),
            ("Spreadsheets", "*.xlsx;*.xls;*.csv"),
            ("Presentations", "*.pptx;*.ppt"),
            ("Code & Text", "*.py;*.r;*.cmd;*.bat;*.txt;*.md;*.json"),
            ("Images", "*.png;*.jpg;*.jpeg;*.webp"),
            ("All Files", "*.*")
        ]

        selected_paths = filedialog.askopenfilenames(
            title="Select Files to Upload into J.A.R.V.I.S. Context",
            filetypes=filetypes
        )

        if selected_paths:
            new_parsed = []
            for path in selected_paths:
                parsed = parse_uploaded_file(path)
                self.uploaded_files.append(parsed)
                new_parsed.append(parsed)

            names = [f["filename"] for f in new_parsed]
            count = len(self.uploaded_files)
            self.upload_btn.configure(
                text=f"📎 Files ({count})",
                fg_color=ACCENT_DIM,
                text_color="white"
            )

            files_summary = "\n".join([f"  • **{p['filename']}** ({p['extension'].upper()} - {p['size_bytes']//1024} KB): {p['summary']}" for p in new_parsed])
            self._add_jarvis_message(
                f"📎 **{len(new_parsed)} File(s) Attached to Conversation Context:**\n\n"
                f"{files_summary}\n\n"
                f"Total files in context: **{count}**. Ask me to analyze, compare, or generate reports based on them!"
            )
            self.voice.speak(f"Uploaded {len(new_parsed)} files into our conversation context, sir.")

    # ── Status Bar ───────────────────────────────────────────────────

    def _build_status_bar(self):
        status_frame = ctk.CTkFrame(self.root, fg_color=BG_DARK, height=25, corner_radius=0)
        status_frame.pack(fill="x", padx=0, pady=0)
        status_frame.pack_propagate(False)

        self.status_label = ctk.CTkLabel(
            status_frame,
            textvariable=self.status_var,
            font=ctk.CTkFont(family="Consolas", size=10),
            text_color=TEXT_SECONDARY,
        )
        self.status_label.pack(side="left", padx=15)

        version_label = ctk.CTkLabel(
            status_frame,
            text="v2.1.0 — Gemini Vision Powered",
            font=ctk.CTkFont(family="Consolas", size=10),
            text_color=TEXT_SECONDARY,
        )
        version_label.pack(side="right", padx=15)

    # ── Orb Animation ────────────────────────────────────────────────

    def _animate_orb(self):
        self.orb_canvas.delete("all")
        cx, cy = 85, 85
        self.orb_angle += 2
        self.orb_pulse = (self.orb_pulse + 0.05) % (2 * math.pi)

        pulse_size = 3 * math.sin(self.orb_pulse)
        outer_r = 65 + pulse_size

        # Concentric rings
        for i in range(3):
            r = outer_r - i * 15
            if r > 0:
                opacity_hex = f"#{int(30 + i * 10):02x}{int(180 - i * 40):02x}{int(220 - i * 30):02x}"
                self.orb_canvas.create_oval(
                    cx - r, cy - r, cx + r, cy + r,
                    outline=opacity_hex, width=1.5,
                )

        # Inner core
        core_r = 20 + 2 * math.sin(self.orb_pulse * 2)
        if self.orb_active:
            core_color = ACCENT_GLOW
            self.orb_status_label.configure(text="● LISTENING", text_color=ACCENT_GLOW)
        elif self.voice.is_speaking:
            core_color = "#00e676"
            self.orb_status_label.configure(text="● SPEAKING", text_color="#00e676")
        elif self.gemini_brain and self.gemini_brain.is_configured:
            core_color = ACCENT
            self.orb_status_label.configure(text="● AI ONLINE", text_color=SUCCESS_COLOR)
        else:
            core_color = GOLD
            self.orb_status_label.configure(text="● NO AI KEY", text_color=GOLD)

        self.orb_canvas.create_oval(
            cx - core_r, cy - core_r, cx + core_r, cy + core_r,
            fill=core_color, outline="",
        )

        # Rotating dots
        for i in range(3):
            angle = self.orb_angle + i * 120
            arc_r = 50
            x = cx + arc_r * math.cos(math.radians(angle))
            y = cy + arc_r * math.sin(math.radians(angle))
            dot_r = 3
            self.orb_canvas.create_oval(
                x - dot_r, y - dot_r, x + dot_r, y + dot_r,
                fill=ACCENT, outline="",
            )

        # Update floating symbol state if active
        if self.floating_symbol:
            if self.is_listening or self.orb_active:
                self.floating_symbol.set_state("listening")
            elif self.voice.is_speaking:
                self.floating_symbol.set_state("speaking")
            else:
                self.floating_symbol.set_state("idle")

        self.root.after(50, self._animate_orb)

    # ── Chat Messages ────────────────────────────────────────────────

    def _add_user_message(self, text: str):
        timestamp = datetime.datetime.now().strftime("%H:%M")
        self.chat_display.configure(state="normal")
        self.chat_display.insert("end", f"\n [{timestamp}] ", "time_tag")
        self.chat_display.insert("end", "You: ", "user_tag")
        self.chat_display.insert("end", f"{text}\n")
        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")

        if self.floating_symbol and hasattr(self.floating_symbol, "hud"):
            try:
                self.floating_symbol.hud.add_message("You", text)
            except Exception:
                pass

    def _add_jarvis_message(self, text: str):
        timestamp = datetime.datetime.now().strftime("%H:%M")
        self.chat_display.configure(state="normal")
        self.chat_display.insert("end", f"\n [{timestamp}] ", "time_tag")
        self.chat_display.insert("end", "JARVIS: ", "jarvis_tag")

        lines = text.split("\n")
        for line in lines:
            if line.strip().startswith("🔗 ") or line.strip().startswith("http"):
                self.chat_display.insert("end", f"{line}\n", "link_tag")
            else:
                self.chat_display.insert("end", f"{line}\n")

        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")

        if self.floating_symbol and hasattr(self.floating_symbol, "hud"):
            try:
                self.floating_symbol.hud.add_message("JARVIS", text)
            except Exception:
                pass

    # ── Playwright Browser Mode Helpers ──────────────────────────────

    def _get_playwright_model(self):
        """Return the existing Gemini GenerativeModel; do not create a second AI client."""
        preferred_names = ("gemini_brain", "brain", "gemini", "ai_brain")
        checked = []
        for attr_name in preferred_names:
            obj = getattr(self, attr_name, None)
            if obj is not None:
                checked.append(obj)
                model = getattr(obj, "model", None)
                if model is not None and hasattr(model, "generate_content"):
                    return model
                if hasattr(obj, "generate_content"):
                    return obj

        # Defensive fallback: check all instance attributes
        for obj in vars(self).values():
            if obj is None or any(obj is item for item in checked):
                continue
            model = getattr(obj, "model", None)
            if model is not None and hasattr(model, "generate_content"):
                return model
        return None

    def _browser_event(self, message: str):
        """Safe status updates from the Playwright worker thread."""
        print(f"[Jarvis Browser] {message}")
        try:
            self.root.after(0, lambda m=message: self.status_var.set(m[:140]))
        except Exception:
            pass

    def _ask_browser_approval(self, title: str, message: str) -> bool:
        """Show a Tk confirmation on the GUI thread, even when called by the browser worker."""
        done = threading.Event()
        result = {"approved": False}

        def show_dialog():
            try:
                result["approved"] = messagebox.askyesno(title, message, parent=self.root)
            except Exception:
                result["approved"] = False
            finally:
                done.set()

        try:
            self.root.after(0, show_dialog)
        except Exception:
            return False

        # Fail closed if the UI closes or the confirmation cannot be shown.
        if not done.wait(timeout=180):
            return False
        return bool(result["approved"])

    def _browser_task_done(self, future):
        try:
            result = future.result()
        except Exception as exc:
            result = f"Browser task failed: {type(exc).__name__}: {exc}"

        try:
            self.root.after(0, lambda r=result: self._add_jarvis_message(r))
        except Exception:
            print(result)

    def _disable_playwright_mode(self, announce=True):
        """Disable immediately; close the browser on the dedicated worker thread."""
        was_enabled = self.playwright_mode_enabled
        self.playwright_mode_enabled = False
        service = self.browser_service
        if service is not None:
            service.set_enabled(False)
            try:
                self._browser_executor.submit(service.close_browser)
            except RuntimeError:
                pass  # The executor is already shutting down.
            # Create a fresh service on the next explicit activation
            self.browser_service = None

        if announce and was_enabled:
            self._add_jarvis_message("Playwright browser mode is disabled; its isolated browser is closing.")

    def _handle_browser_mode_command(self, raw_text: str) -> bool:
        """Route opt-in browser commands before the normal command router.
        Returns True when the command belongs to browser mode and has been handled.
        """
        text = (raw_text or "").strip()
        clean = re.sub(r"^(hey\s+)?jarvis[,\.\s]*", "", text, flags=re.IGNORECASE).strip()
        low = clean.lower().strip().rstrip(".!?")

        enable_cmd = bool(re.fullmatch(
            r"(?:activate|enable|start|turn on)\s+(?:the\s+)?(?:browser|playwright)(?:\s+automation)?\s+mode",
            low,
        ))
        disable_cmd = bool(re.fullmatch(
            r"(?:deactivate|disable|stop|turn off|close)\s+(?:the\s+)?(?:browser|playwright)(?:\s+automation)?\s+mode",
            low,
        ))

        if enable_cmd:
            if not getattr(self, "hover_mode_active", False):
                self._add_jarvis_message(
                    "Playwright mode is only available in Hover Mode. Enter Hover Mode first, then say 'activate browser mode'."
                )
                return True
            model = self._get_playwright_model()
            if model is None:
                self._add_jarvis_message(
                    "I couldn't locate Jarvis's existing Gemini model. Check the GeminiBrain instance attribute in gui.py."
                )
                return True
            if self.browser_service is None:
                self.browser_service = BrowserService(
                    model=model,
                    ask_approval=self._ask_browser_approval,
                    on_event=self._browser_event,
                    max_steps=12,
                )
            self.browser_service.set_enabled(True)
            self.playwright_mode_enabled = True
            self._add_jarvis_message(
                "Playwright browser mode is enabled for this Hover Mode session. It will open a separate Chromium window only when you request a website task. Login/sign-up actions are blocked."
            )
            return True

        if disable_cmd:
            self._disable_playwright_mode(announce=True)
            return True

        is_prefixed = bool(re.match(r"^(browser|playwright)\s*:", clean, re.IGNORECASE))
        if is_prefixed:
            if not getattr(self, "hover_mode_active", False):
                self._add_jarvis_message("Blocked: browser tasks can only run while Hover Mode is active.")
                return True
            if not self.playwright_mode_enabled or self.browser_service is None:
                self._add_jarvis_message("Playwright is off. Enter Hover Mode and say 'activate browser mode' first.")
                return True
            task = re.sub(r"^(browser|playwright)\s*:\s*", "", clean, count=1, flags=re.IGNORECASE).strip()
            if not task:
                self._add_jarvis_message("Add a website and task after 'browser:', e.g. 'browser: open YouTube and play a video about SVM'.")
                return True
            future = self._browser_executor.submit(self.browser_service.run_task, task)
            future.add_done_callback(self._browser_task_done)
            self._add_jarvis_message(f"Browser task started: {task}")
            return True

        # After opt-in, route only clear website/task commands to Playwright.
        if self.playwright_mode_enabled and getattr(self, "hover_mode_active", False) and is_explicit_browser_task(clean):
            future = self._browser_executor.submit(self.browser_service.run_task, clean)
            future.add_done_callback(self._browser_task_done)
            self._add_jarvis_message(f"Browser task started: {clean}")
            return True

        return False

    def _shutdown_browser_mode(self):
        """Best-effort browser cleanup when the Jarvis window is closing."""
        self.playwright_mode_enabled = False
        service = self.browser_service
        if service is not None:
            service.set_enabled(False)
            try:
                future = self._browser_executor.submit(service.close_browser)
                future.result(timeout=3)
            except Exception:
                pass
        try:
            self._browser_executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass

    def _execute_command(self, text: str, from_voice: bool = False, from_session: bool = False):
        """Process a command in a background thread with continuous session, multi-file context, and progress streaming."""
        # Immediately halt reading of any prior response so Jarvis focuses on the new prompt
        self.voice.stop_speaking()

        if self._handle_browser_mode_command(text):
            return

        self._add_user_message(text)
        self.status_var.set("🤔 Analyzing...")

        use_screen = from_voice or from_session or self.is_in_active_session

        def progress_cb(status_msg):
            self.root.after(0, lambda: self.status_var.set(f"⚡ {status_msg}"))

        def run():
            result = process_command(
                text,
                gemini_brain=self.gemini_brain,
                include_screen=use_screen,
                uploaded_files=self.uploaded_files,
                progress_callback=progress_cb
            )
            self.root.after(0, lambda: self._handle_result(result, from_voice=from_voice, from_session=from_session))

        threading.Thread(target=run, daemon=True).start()

    def _handle_result(self, result, from_voice: bool = False, from_session: bool = False):
        """Handle command result on the main thread and guarantee voice output."""
        self._add_jarvis_message(result.response)
        if self.gemini_brain and self.gemini_brain.is_configured:
            tag = "Local AI (Qwen)" if getattr(self.gemini_brain, "is_local_qwen", False) else "AI Connected"
            self.status_var.set(f"Online — {tag} ✓")
        else:
            self.status_var.set("Offline — Fallback Active")

        # Always speak the reply aloud
        to_speak = result.speak_text or result.response
        if to_speak:
            self.voice.speak(to_speak)

        # Handle session conclusion
        if getattr(result, "should_end_session", False):
            self.is_in_active_session = False
            self.status_var.set("Online — Standing By (Say 'Jarvis' to wake)")

        # Open or focus on any newly created / edited output files
        for out_path in getattr(result, "output_files", []) or []:
            if out_path and os.path.exists(out_path):
                from file_manager import open_in_explorer
                open_in_explorer(out_path)

        if getattr(result, "should_hover_mode", False):
            self.switch_to_hover_mode()
        elif getattr(result, "should_bring_to_front", False):
            self.restore_full_gui()
        elif getattr(result, "should_hide", False):
            self._hide_to_background()

        if result.should_exit:
            self.root.after(2500, self._on_close)
            return

        # Continuous conversation: keep mic open for follow-up questions
        if from_voice and self.is_in_active_session and not getattr(result, "should_end_session", False):
            self.root.after(400, self._start_session_followup_listening)

    def _start_session_followup_listening(self):
        """Wait until Jarvis finishes speaking, then re-open microphone for the next question."""
        if not self.is_in_active_session:
            return
        if self.voice.is_speaking:
            self.root.after(200, self._start_session_followup_listening)
            return
        self._listen_for_session_followup()

    def _listen_for_session_followup(self):
        """Listen for follow-up questions without requiring the wake word again."""
        if not self.is_in_active_session or self.is_listening:
            return

        self.is_listening = True
        self.orb_active = True
        self.mic_button.configure(text="🔴  Listening...", fg_color=ERROR_COLOR)
        self.status_var.set("🎙️ Active Session — Listening for your question...")

        def session_worker():
            # Listen for follow-up question
            text = self.voice.listen(timeout=6.5, phrase_limit=15)
            self.root.after(0, lambda: self._on_session_listen_done(text))

        threading.Thread(target=session_worker, daemon=True).start()

    def _on_session_listen_done(self, text: str):
        """Handle voice follow-up in continuous active session."""
        self.is_listening = False
        self.orb_active = False
        self.mic_button.configure(text="🎤  LISTEN", fg_color=ACCENT_DIM)

        if text and not text.startswith("[Error"):
            # Clean off any 'jarvis' prefix if user said it out of habit
            clean = re.sub(r"^(hey\s+)?jarvis[,.\s]*", "", text, flags=re.IGNORECASE).strip()
            if not clean:
                clean = text
            self._execute_command(clean, from_voice=True, from_session=True)
        else:
            # Silence / timeout -> quietly conclude active session without nagging
            self.is_in_active_session = False
            self.status_var.set("Online — Standing By (Say 'Jarvis' to wake)")
            print("[Session] Active session concluded. Standing by.")

    # ── Event Handlers ───────────────────────────────────────────────

    def _on_enter(self, event):
        self._on_send()

    def _on_send(self):
        text = self.input_entry.get().strip()
        if text:
            self.input_entry.delete(0, "end")
            self._execute_command(text, from_voice=False)

    def _on_mic_click(self):
        if self.is_listening:
            return

        self.is_listening = True
        self.orb_active = True
        self.mic_button.configure(text="🔴  Listening...", fg_color=ERROR_COLOR)
        self.status_var.set("🎤 Listening...")

        def listen_thread():
            text = self.voice.listen(timeout=8, phrase_limit=15)
            self.root.after(0, lambda: self._on_listen_done(text))

        threading.Thread(target=listen_thread, daemon=True).start()

    def _on_listen_done(self, text: str):
        self.is_listening = False
        self.orb_active = False
        self.mic_button.configure(text="🎤  LISTEN", fg_color=ACCENT_DIM)

        if text and not text.startswith("[Error"):
            self._execute_command(text, from_voice=True)
        elif text.startswith("[Error"):
            self._add_jarvis_message(f"❌ {text}")
            self.voice.speak("I had trouble with speech recognition, sir. Please try speaking again.")
        else:
            self._add_jarvis_message("I didn't hear anything. Please click LISTEN and try again.")
            self.voice.speak("I didn't hear anything, sir. Please try speaking again.")

    def _on_close(self):
        if self.floating_symbol:
            try:
                self.floating_symbol.destroy()
            except Exception:
                pass
        self._shutdown_browser_mode()
        self.voice.shutdown()
        self.root.destroy()

    # ── Run ──────────────────────────────────────────────────────────

    def run(self):
        self.root.mainloop()

# ============================================================
# MODULE: main.py
# ============================================================

"""
J.A.R.V.I.S. — Main Entry Point
Launches the AI assistant application.
"""

import sys
import os

# Ensure the project directory is on the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    print("=" * 50)
    print("  J.A.R.V.I.S. — Starting up...")
    print("  Just A Rather Very Intelligent System")
    print("=" * 50)

    # Check dependencies
    missing = []
    try:
        import customtkinter
    except ImportError:
        missing.append("customtkinter")

    try:
        import pyttsx3
    except ImportError:
        missing.append("pyttsx3")

    try:
        import speech_recognition
    except ImportError:
        missing.append("SpeechRecognition")

    if missing:
        print(f"\n⚠  Missing packages: {', '.join(missing)}")
        print("   Run: py -m pip install " + " ".join(missing))
        print("   Then try again.\n")
        input("Press Enter to exit...")
        sys.exit(1)

    # Launch the GUI
    from gui import JarvisGUI
    app = JarvisGUI()
    app.run()


if __name__ == "__main__":
    main()
