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
