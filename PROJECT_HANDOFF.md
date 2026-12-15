# J.A.R.V.I.S. (Just A Rather Very Intelligent System) — LLM Developer & Architecture Handoff

## Overview
This package contains the complete, production-ready codebase of **J.A.R.V.I.S.**, an agentic AI desktop companion and executive operating layer for Windows powered by Google Gemini.

This document serves as a complete briefing for any LLM or developer continuing development.

---

## 1. System Architecture & Components

The application is structured into 16 modular components plus a single compiled build:

1. **`main.py`**:
   - Application entry point. Validates core dependencies (`customtkinter`, `pyttsx3`, `speech_recognition`) and instantiates `JarvisGUI`.
2. **`gui.py`**:
   - Modern CustomTkinter-based glassmorphism desktop interface.
   - Manages main chat display, command dispatching, status streaming, NotebookLM side panel toggle, and Hover Mode transitions.
   - Integrates the Playwright thread executor and event callbacks.
3. **`floating_widget.py`**:
   - Draggable, transparent floating HUD symbol that stays always-on-top over other apps/browsers during Hover Mode.
   - Features quick-access HUD chat bar, voice mic activation, and screen capture trigger.
4. **`commands.py`**:
   - Core natural language command parser and router.
   - Dispatches system queries, file search, document generation, NotebookLM tools, Playwright tasks, and fallback conversations.
   - Supports browser targeting (e.g., *"open youtube in edge"*, *"open it in chrome"*).
5. **`gemini_brain.py`**:
   - Interfaces Google Gemini (`google-generativeai`).
   - Handles multi-turn conversational chat, multimodal visual analysis (screenshots), document synthesis, and automated task planning.
6. **`browser_service.py`**:
   - Autonomous Playwright browser automation with stealth bot evasion (`navigator.webdriver` removal).
   - Uses a persistent user data profile (`browser_profile/`) so logins to Google, YouTube, and ChatGPT persist across sessions.
   - Features fast-path handlers for direct YouTube search/video playback and ChatGPT prompt injection.
   - Strict confinement: only executes user-requested actions, blocks automated password entry, and requires user approval for document mutations.
7. **`notebook_manager.py`**:
   - Dedicated NotebookLM study engine.
   - Manages persistent project notebooks, flashcard decks, interactive quizzes with instant scoring, and in-depth topic explainers.
   - Multi-format project exporter: Markdown (`.md`), Word (`.docx`), PDF (`.pdf`), and PowerPoint (`.pptx`).
8. **`office_agent.py`**:
   - Autonomous document synthesis engine for generating professional Word documents, PowerPoint decks, and Excel spreadsheets.
9. **`file_manager.py`**:
   - Read-only Windows File Explorer inspection and search engine.
   - Enforces strict safety: user filesystem is 100% read-only; scripts (`.bat`, `.cmd`, `.ps1`) are never auto-executed (opened in Notepad for inspection only).
   - Manages dedicated output workspace directory.
10. **`file_parser.py`**:
    - Multi-format document parser extracting structured text/tables from PDF, DOCX, PPTX, XLSX, CSV, TXT, MD, JSON, and code files.
11. **`screen_reader.py`**:
    - Screen capture and visual reasoning for IDE code inspection, bug diagnosis, and UI awareness.
12. **`voice.py`**:
    - Dual text-to-speech engine (`pyttsx3`) and speech recognition (`SpeechRecognition`).
    - Supports immediate speech interruption upon receiving a new prompt.
13. **`memory.py`**:
    - Persistent long-term memory store (`memory.json`) storing user facts, preferences, and automated learning.
14. **`web_search.py`**:
    - Real-time web search fallback using DuckDuckGo.
15. **`fallback_brain.py`**:
    - Offline conversational rules and emergency responses when Gemini is offline or rate-limited.
16. **`utils.py`**:
    - System telemetry helpers (battery, CPU, time, date, formatting). Note: IP inspection functions have been completely excised for privacy.
17. **`jarvis_compiled.py`**:
    - Self-contained, single-file compilation of all 16 modules with dynamic module aliasing for zero-dependency execution.
18. **`jarvis.spec`**:
    - PyInstaller specification file for compiling into a native `JARVIS.exe` Windows desktop application.

---

## 2. Dependencies & Environment

- **Python Version**: Python 3.9+ (Windows)
- **Required Libraries** (`requirements.txt`):
  - `customtkinter`
  - `pyttsx3`
  - `SpeechRecognition`
  - `PyAudio`
  - `duckduckgo-search`
  - `psutil`
  - `google-generativeai`
  - `Pillow`
  - `openpyxl`
  - `python-docx`
  - `python-pptx`
  - `pywin32`
  - `playwright`

- **One-time Playwright Browser Setup**:
  ```powershell
  py -m playwright install chromium
  ```

---

## 3. Running J.A.R.V.I.S.

- **Standard Launch (Modular)**:
  ```powershell
  py main.py
  ```
- **Single-File Compiled Launch**:
  ```powershell
  py jarvis_compiled.py
  ```
- **Recompiling `jarvis_compiled.py`**:
  If any module is modified, concatenate all modules in order using `utils`, `web_search`, `fallback_brain`, `voice`, `memory`, `screen_reader`, `file_parser`, `file_manager`, `gemini_brain`, `office_agent`, `notebook_manager`, `browser_service`, `commands`, `floating_widget`, `gui`, `main`.

---

## 4. Key Design Rules to Maintain

1. **Safety First**:
   - The user's filesystem outside the workspace is strictly READ-ONLY.
   - Script files (`.bat`, `.cmd`, `.ps1`, `.vbs`) must never be executed automatically.
   - IP address inspection must never be re-introduced.
2. **Browser Confinement**:
   - The Playwright agent must only execute the user's explicit command (no wandering, no ad clicking, no automated credential scraping).
   - Standard navigation honors default vs. specified browsers (`edge` vs `chrome`).
3. **NotebookLM Workspace**:
   - Persistent study notes, source attachments, flashcards, and quizzes are saved in `notebooks/`.
