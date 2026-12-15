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
