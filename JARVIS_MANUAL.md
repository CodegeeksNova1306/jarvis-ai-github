# J.A.R.V.I.S. (Just A Rather Very Intelligent System)
## Complete Technical Documentation, Architecture & Natural Language User Guide

---

## 1. System Overview & Safety Philosophy

J.A.R.V.I.S. operates as an intelligent personal assistant and operating layer powered by Google Gemini, designed for deep desktop workflows, multimodal screen reading, multi-file synthesis, executive document generation, and a full-featured **NotebookLM Study, Revision & Memory Engine**.

### 🛡️ Core Safety & Privacy Principles
1. **Windows File Explorer is Strictly READ-ONLY**: J.A.R.V.I.S. will NEVER edit, delete, rename, move, reorganize, or overwrite any personal files in your Windows filesystem.
2. **Privacy Guaranteed — No IP Inspection**: All legacy IP-checking code has been completely removed from the assistant codebase. J.A.R.V.I.S. never queries or inspects your IP address.
3. **Dedicated J.A.R.V.I.S. Workspace**: All generated Word, PowerPoint, Excel, and PDF files are saved to `C:\Users\Pragyan\Documents\JARVIS_Workspace`.
4. **NotebookLM Persistent Memory**: All study projects, uploaded source documents, notes, flashcards, and quizzes are maintained in `C:\Users\Pragyan\Documents\JARVIS_Notebooks\`.
5. **File-Name-First Search**: Mentioning a filename simply locates it, reports its exact path, size, and modified date, and waits for your instruction (*"Open it"*, *"Open 1"*). It never opens files automatically.
6. **CMD / BAT Script Protection**: Script files (`.cmd`, `.bat`, `.ps1`, `.vbs`) are never executed automatically. Saying *"open it"* opens them in Notepad for code inspection only.

---

## 2. NotebookLM Feature & Study Sidebar

Whenever J.A.R.V.I.S. opens, a dedicated **NotebookLM Workspace Panel** appears on the left side of the window:

```
+-----------------------------------+-----------------------------------------+
|  📚 NOTEBOOK LM        [＋][✕]    |  🤖 J.A.R.V.I.S. Chat & Work Area       |
|  Active: ⭐ Quantum Computing     |                                         |
|                                   |                                         |
|  PROJECTS:                        |                                         |
|  [⭐ Quantum Computing ] [🗑️]   |                                         |
|  [📓 Robotics & AI     ] [🗑️]   |                                         |
|                                   |                                         |
|  ATTACHED SOURCES        [＋Upload]|                                        |
|  [📄 physics_notes.pdf]   [✕]     |                                         |
|  [📄 dataset.csv      ]   [✕]     |                                         |
|                                   |                                         |
|  REVISION TOOLS:                  |                                         |
|  [ 🎴 Revise Flashcards ]         |                                         |
|  [ 📝 Interactive Quiz ]          |                                         |
|  [ 🎓 Deep Topic Explainer ]      |                                         |
|                                   |                                         |
|  EXPORT PROJECT:                  |                                         |
|  [ 📄 .MD ]  [ 📝 Word ]          |                                         |
|  [ 📕 PDF ]  [ 📽️ PPT ]           |                                         |
+-----------------------------------+-----------------------------------------+
```

### 2.1. Closing and Reopening the Side Panel
- **Close the Side Panel**: Click the **`✕`** button in the top-right corner of the NotebookLM sidebar at any time. The panel closes smoothly, and the chat area expands to full window width.
- **Reopen the Side Panel**: Click the **`📚 Notebooks`** toggle button in the top header bar to bring the sidebar back.

### 2.2. Deleting Notebooks
- **In the GUI**: Next to each notebook in the projects list is a **`🗑️`** delete button. Clicking it displays a confirmation dialog (*"Are you sure you want to delete '...'?"*) preventing accidental deletion.
- **Via Commands**: You can delete any notebook by name or ID:
  - *"delete notebook Robotics & AI"*
  - *"remove project Quantum Physics"*
- If you delete the active notebook, J.A.R.V.I.S. automatically switches to another available notebook or creates a clean default workspace.

### 2.3. Uploading Source Files to Persistent Memory (Separate from Regular Chat)
- Unlike regular chat file attachments (which apply only to the immediate prompt), documents uploaded to a notebook are **permanently saved in the notebook's persistent memory** (`C:\Users\Pragyan\Documents\JARVIS_Notebooks\<id>.json`).
- **How to Upload**:
  1. Click **`＋ Upload`** under the **ATTACHED SOURCES** header in the sidebar.
  2. Select one or multiple documents (PDF, Word, Excel, CSV, Text, Markdown, Python, JSON, PPTX, etc.).
  3. J.A.R.V.I.S. parses and indexes each document, extracting full structured content and adding it to the notebook memory.
  4. **Next time you open J.A.R.V.I.S.**, all uploaded documents are automatically loaded from memory!
- **Unlinking Sources**: Click the small **`✕`** button next to any source file in the list to remove it from memory.

### 2.4. Interactive Flashcards Revision
- Ask J.A.R.V.I.S. to generate flashcards from your notebook notes or any topic:
  - *"generate flashcards on Superposition"*
  - *"create flashcards for this project"*
- Click **"🎴 Revise Flashcards"** in the sidebar to open an interactive study card viewer with **Flip Card**, **Next**, and **Previous** buttons.

### 2.5. Interactive Quizzes
- Test your comprehension with interactive multiple-choice quizzes:
  - *"generate quiz on Qubits"*
  - *"quiz me on Machine Learning"*
- Click **"📝 Interactive Quiz"** to open a real-time question runner featuring multiple-choice options, instant scoring, and conceptual explanations.

### 2.6. In-Depth Topic Explanations
- Ask J.A.R.V.I.S. to break down difficult concepts into comprehensive pedagogical masterclasses:
  - *"explain Neural Networks in detail"*
  - *"teach me about Quantum Entanglement"*
- J.A.R.V.I.S. provides core intuitions, mathematical/mechanical breakdowns, real-world examples, pitfalls, and revision summaries, auto-saved to your notebook notes.

### 2.7. Multi-Format Project Export
Export your entire notebook (including notes, sources, flashcards, and quizzes) with one click or command:
- **Markdown (`.md`)**: Complete clean Markdown summary.
- **Word (`.docx`)**: Professional document with custom title, tables for flashcards, and formatted study sections.
- **PDF (`.pdf`)**: Native PDF document ready for printing or sharing.
- **PowerPoint (`.pptx`)**: Revision presentation slide deck summarizing key concepts and flashcard topics.
- All exported files are saved to `C:\Users\Pragyan\Documents\JARVIS_Workspace`.

---

## 3. Natural Language Command Reference

| Action | Example Flexible Phrasings | Result |
| :--- | :--- | :--- |
| **List Notebooks** | *"list notebooks"*, *"show my projects"*, *"my study notebooks"* | Lists all projects with notes, source, flashcard, and quiz counts. |
| **Create Notebook** | *"create notebook Quantum Physics"*, *"new project Machine Learning"* | Creates and activates a new NotebookLM study project. |
| **Delete Notebook** | *"delete notebook Robotics & AI"*, *"remove project Econometrics"* | Permanently removes the notebook and reassigns active workspace. |
| **Switch Notebook** | *"switch notebook Econometrics"*, *"open project Quantum Physics"* | Switches active study project context. |
| **Upload Source to Memory** | *"add source to notebook C:\...\notes.pdf"*, *"upload source to notebook"* | Parses and stores document in persistent memory for long-term revision. |
| **List Sources** | *"list sources"*, *"notebook sources"*, *"what sources are in notebook"* | Displays all attached documents in the active project memory. |
| **Generate Flashcards** | *"generate flashcards on Superposition"*, *"make flashcards for revision"* | Synthesizes flashcards grounded in attached sources and notes. |
| **Generate Quiz** | *"generate quiz on Qubits"*, *"quiz me on topic"* | Builds interactive 4-option quiz with explanations. |
| **Deep Explanation** | *"explain Quantum Superposition in detail"*, *"teach me about Transformers"* | Produces deep pedagogical breakdown and saves to notebook. |
| **Save Chat** | *"save to notebook"*, *"store this in project"* | Appends recent conversation turn to notebook notes. |
| **Export Notebook** | *"export notebook as md"*, *"export notebook as docx"*, *"export notebook as pdf"*, *"export notebook as pptx"* | Generates `.md`, `.docx`, `.pdf`, or `.pptx` file in `JARVIS_Workspace`. |
| **Search by Keyword** | *"could you list documents containing budget in their name?"*, *"find files with survey"* | Lists all matching files across PC with paths and sizes. (Read-only) |
| **Inspect Open Explorer** | *"check what is in my open folders"*, *"what documents are in file explorer?"* | Reads out files inside open Windows Explorer windows. |
| **Open File** | *"open econometrics.xlsx"*, *"open 1"*, *"open it"* | Launches selected file in native application. |
| **Autonomous Report** | *"draft a report on renewable energy trends"* | Researches, plans, and generates Word document with charts. |
| **Autonomous Slides** | *"prepare a presentation about quantum computing"* | Structures storyline and builds PowerPoint slides with visual themes. |
| **Spreadsheet** | *"build an excel spreadsheet for quarterly budget"* | Builds Excel workbook with formulas, formatting, and auto-filters. |
| **Pair-Programming** | *"what is wrong with my code?"*, *"how do I fix this error?"* | Captures active IDE screen and analyzes code/errors. |
| **Interrupt Speech** | *Submit any new prompt while Jarvis is talking* | Immediately interrupts previous response and processes the new prompt. |

---

## 4. Playwright Browser Mode (Opt-in in Hover Mode)

J.A.R.V.I.S. includes an opt-in **Playwright browser automation mode** running inside a separate, visible Chromium window:

### 🛡️ Browser Policy & Safety Constraints
1. **Hover Mode Only**: Playwright starts completely disabled and can only be activated while in Hover Mode.
2. **Dedicated Context**: Launches a fresh, visible Chromium session — never touches or reuses your personal Chrome profile, cookies, or history.
3. **Strict Credential & Auth Protection**: All automated login, sign-in, sign-up, registration, account creation, OAuth, and password entry actions are strictly **BLOCKED**.
4. **Document Mutation Approval**: Any web document or spreadsheet edit (e.g. Google Docs, Office 365) triggers a native confirmation dialog before performing modifications.
5. **Auto-Cleanup**: Leaving Hover Mode or exiting J.A.R.V.I.S. automatically closes the browser session and frees resources.

### How to Use Playwright Mode:
1. Switch to Hover Mode: say *"hover mode"* or click the hover button.
2. Activate browser mode: say *"activate browser mode"*.
3. Execute web tasks:
   - `browser: open YouTube and search for machine learning tutorials`
   - `browser: open ChatGPT and ask it to explain SVM in simple terms`
   - `browser: open https://example.org and summarize the content`
4. Deactivate anytime: say *"deactivate browser mode"* or return to the full dashboard.

---

## 5. Instant App & Website Launcher

J.A.R.V.I.S. provides ultra-fast opening for websites, Office applications, and Windows tools without waiting for web searches:

- **Websites**: *"open youtube"*, *"please open google"*, *"can you open github.com"*, *"go to reddit"*
- **Office**: *"open word"*, *"launch excel"*, *"can you open powerpoint"*
- **Tools**: *"open notepad"*, *"launch calculator"*, *"open cmd"*, *"open terminal"*, *"open settings"*

---

## 6. How to Run

### Option 1: Modular Launch
```powershell
py main.py
```

### Option 2: Standalone Compiled File
```powershell
py jarvis_compiled.py
```
*(Single self-contained file containing all 16 integrated modules including Playwright Browser Mode, NotebookLM study engine, Office agent, and fast launcher).*

