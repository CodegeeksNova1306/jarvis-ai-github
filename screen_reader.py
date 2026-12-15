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
