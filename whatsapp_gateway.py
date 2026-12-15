from __future__ import annotations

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
