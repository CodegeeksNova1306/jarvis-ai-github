Just A Rather Very Intelligent System — A modular Python desktop AI assistant for Windows featuring voice interaction, screen reading, document editing, browser automation, local offline AI fallback, and an optional Telegram remote gateway.
FEATURES:
Cloud & Local AI Brains
Google Gemini (gemini-3.8-flash, gemini-3.5-flash, gemini-3.5-flash-lite, gemini-3.1-flash, gemini-3.0-flash) for fast reasoning, chat, and screen analysis.
Offline Fallback (qwen3.5:2b via Ollama) — Automatically switches to local Qwen when offline or rate-limited, with tool-calling support and no API key required.
Voice & Wake Word Support — Speech recognition and text-to-speech (SpeechRecognition, PyAudio, pyttsx3).
Document & Office Automation — Read, create, and edit PDF, Word (.docx), Excel (.xlsx), and PowerPoint (.pptx) files via built-in skills and SkillManager.
Browser Automation — Automated web browsing powered by Playwright + Chromium.
Screen Reader — Captures and analyzes your screen to help debug errors, inspect code, or explain what is on display.
Safety Manager — Built-in confirmation prompts (ASK / BLOCK policies) and audit logging before executing sensitive file or system actions.
Telegram Remote Gateway — Control J.A.R.V.I.S., upload documents, and approve/deny safety prompts remotely from Telegram (restricted strictly to your authorized user ID). Needs Jarvis to be on in your PC
Prerequisites:
OS: Windows 10 or Windows 11 (64-bit)
Python: Python 3.9 – 3.12 (64-bit) added to PATH
Google Gemini API Key: Get one from Google AI Studio
Ollama (Optional, for Offline AI)
Quick setup using powershell:
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd jarvis-ai-github
create and active a virtual environment:
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Install python dependencies:
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
install playwright and chromium:
python -m pip install playwright
python -m playwright install chromium
Running jarvis:
python main.py
or run single file compiled bundle:
python jarvis_compiled.py
(could vary as per file path)
Structure:
main.py — Application entry point
gui.py — CustomTkinter desktop interface & Settings dialog
commands.py — Natural language command router
gemini_brain.py — Google Gemini integration & fast offline detection
fallback_brain.py — Local Ollama (qwen3.5:2b) + offline fallback engine
skill_manager.py — Permanent document editors & dynamic custom skills
browser_service.py — Playwright + Chromium browser automation
telegram_gateway.py — Optional Telegram remote control gateway
safety_manager.py — Action authorization & safety policies
jarvis_compiled.py — Single-file compiled bundle of all modules
SETUP.md — Detailed installation & configuration guid

