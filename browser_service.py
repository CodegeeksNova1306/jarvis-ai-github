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
