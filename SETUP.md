# J.A.R.V.I.S. AI — Setup & Installation Guide

Welcome to **J.A.R.V.I.S.** (Just A Rather Very Intelligent System), a modular Python desktop AI assistant with voice interaction, screen reading, document editing (PDF, Word, Excel, PowerPoint), browser automation, local Ollama (Qwen) offline fallback, and an optional Telegram remote gateway.

---

## 1. Prerequisites

Before setting up J.A.R.V.I.S. on your PC, make sure you have:

1. **Operating System**: Windows 10 or Windows 11 (64-bit).
2. **Python**: Python **3.9 – 3.12** (64-bit) installed and added to `PATH`.
   - Download from [python.org](https://www.python.org/downloads/).
   - Verify in PowerShell:
     ```powershell
     python --version
     ```
3. **Google Gemini API Key** *(for cloud AI)*:
   - Get a free or paid API key from [Google AI Studio](https://aistudio.google.com/app/apikey).
4. **Ollama + Qwen (Optional — for Offline / Local AI Mode)**:
   - Download and install [Ollama](https://ollama.com/download).
   - Pull the local Qwen model in PowerShell:
     ```powershell
     ollama pull qwen3.5:2b
     ```

---

## 2. Installation (PowerShell)

Open **PowerShell**, navigate into the extracted J.A.R.V.I.S. folder, and run the following commands step by step:

### Step 1: Create & Activate a Virtual Environment (Recommended)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
*(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` once and retry.)*

### Step 2: Install Python Dependencies
```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```
> **Note for `PyAudio` on Windows:** If `PyAudio` fails to build, install it via `pipwin` or download the matching `.whl` for your Python version, or install Microsoft C++ Build Tools.

### Step 3: Install Playwright & Chromium Browser
J.A.R.V.I.S. uses Playwright + Chromium for browser automation tasks. Install Playwright and download the Chromium browser binary in PowerShell:
```powershell
python -m pip install playwright
python -m playwright install chromium
```
*(Optional: if you run on a fresh system and Playwright reports missing browser dependencies, run `python -m playwright install-deps chromium`.)*

---

## 3. Insert Your Own API Key & Configure J.A.R.V.I.S.

You can set up your own API key in **either** of two ways:

### Option A: Using the J.A.R.V.I.S. Settings UI (Easiest)
1. Launch J.A.R.V.I.S.:
   ```powershell
   python main.py
   ```
   *(Or run the single-file bundle: `python jarvis_compiled.py`)*
2. Click the **⚙️ Settings** button in the top bar.
3. Paste **your own Google Gemini API key** (`AIza...`) into the **Gemini API Key** field.
   - *(Or, to run 100% offline with no API key, choose `qwen3.5:2b (Local Ollama / No API Key)` from the model dropdown while Ollama is running.)*
4. Click **💾 Save & Connect**. J.A.R.V.I.S. will automatically create `config.json` locally on your machine.

### Option B: Manually via `config.json`
1. Copy `config.example.json` to `config.json`:
   ```powershell
   Copy-Item config.example.json config.json
   ```
2. Open `config.json` and insert your own Gemini API key:
   ```json
   {
     "gemini_api_key": "YOUR_GEMINI_API_KEY_HERE",
     "preferred_model": "gemini-3.8-flash",
     "whatsapp_enabled": false,
     "whatsapp_allowed_number": "",
     "telegram_bot_token": "",
     "telegram_allowed_user_ids": []
   }
   ```
   > ⚠️ **Never commit `config.json` to GitHub!** It is already listed in `.gitignore` so your personal API keys stay private.

---

## 4. Optional: Enable Telegram Remote Gateway

To control J.A.R.V.I.S. remotely from Telegram:
1. Message **@BotFather** on Telegram and run `/newbot` to get your **Bot Token**.
2. Message **@userinfobot** on Telegram to get your numeric **User ID**.
3. Open **⚙️ Settings** in J.A.R.V.I.S. (or edit `config.json`) and enter both the **Telegram Bot Token** and your **Allowed Telegram User ID**.
4. Click **💾 Save & Connect**. Only your authorized User ID(s) can interact with your bot.

---

## 5. Running J.A.R.V.I.S.

From the project folder in PowerShell (with `.venv` activated):
```powershell
python main.py
```
Or run the compiled single-file version:
```powershell
python jarvis_compiled.py
```
