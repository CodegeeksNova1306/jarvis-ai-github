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
