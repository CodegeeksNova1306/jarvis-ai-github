from __future__ import annotations

"""J.A.R.V.I.S. — Telegram Remote Gateway
- Serializes commands per user via OpenClaw-style LaneCommandQueue.
- Accepts uploaded PDF, Word, and Excel documents from Telegram.
- Sends inline Approve/Deny buttons for SafetyManager prompts.
- Automatically sends edited/generated files back to the Telegram chat.
- STRICT PRIVACY GUARD: Responds and operates ONLY within authorized chat(s). Never messages third parties.
"""
import asyncio
import logging
import os
import threading
import uuid
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Awaitable, Callable
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from commands import process_command
from file_manager import get_jarvis_workspace
from file_parser import parse_uploaded_file
from safety_manager import get_safety_manager

logger = logging.getLogger("jarvis.telegram")
TELEGRAM_MAX_LEN = 4096


class LaneCommandQueue:
    """Per-session lane queue (max_concurrent=1) so file edits never collide.

    All asyncio.Semaphore objects are created lazily inside the bot's event loop
    (never in __init__), so they are always bound to the correct loop.
    """

    def __init__(self):
        # NOTE: Do NOT create any asyncio primitives here — they must be created
        # inside a running event loop to avoid the Python 3.9 cross-loop error.
        self._semaphores: dict[str, asyncio.Semaphore] = {}

    async def enqueue(self, lane: str, task_fn: Callable[[], Awaitable[Any]], timeout_sec: float = 180.0) -> Any:
        if lane not in self._semaphores:
            self._semaphores[lane] = asyncio.Semaphore(1)
        async with self._semaphores[lane]:
            return await asyncio.wait_for(task_fn(), timeout=timeout_sec)


@dataclass
class PendingApproval:
    future: asyncio.Future[bool]
    user_id: int
    summary: str


class TelegramApprovalBridge:
    def __init__(self, app: Application, timeout_sec: float = 120.0):
        self.app = app
        self.timeout_sec = timeout_sec
        self._pending: dict[str, PendingApproval] = {}

    async def request_approval(self, session_id: str, action_type: str, target: str) -> bool:
        user_id = int(session_id.split(":", 1)[1])
        approval_id = uuid.uuid4().hex[:12]
        loop = asyncio.get_running_loop()
        future: asyncio.Future[bool] = loop.create_future()
        summary = f"Action: {action_type}\nTarget: {target}"
        self._pending[approval_id] = PendingApproval(future=future, user_id=user_id, summary=summary)

        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("✅ Approve", callback_data=f"safety:approve:{approval_id}"),
                    InlineKeyboardButton("❌ Deny", callback_data=f"safety:deny:{approval_id}"),
                ]
            ]
        )
        msg = await self.app.bot.send_message(
            chat_id=user_id,
            text=(
                "🛡️ *J.A.R.V.I.S. Safety Manager — Permission Required*\n\n"
                f"`{summary}`\n\n"
                f"_Auto-denying in {int(self.timeout_sec)}s if unanswered._"
            ),
            parse_mode="Markdown",
            reply_markup=keyboard,
        )
        try:
            return await asyncio.wait_for(future, timeout=self.timeout_sec)
        except asyncio.TimeoutError:
            await msg.edit_text(f"⏱️ *Timed Out (Auto-Denied)*\n\n`{summary}`", parse_mode="Markdown")
            return False
        finally:
            self._pending.pop(approval_id, None)

    def resolve(self, approval_id: str, user_id: int, approved: bool) -> tuple[bool, str]:
        record = self._pending.get(approval_id)
        if not record:
            return False, "⚠️ Request expired or already handled."
        if record.user_id != user_id:
            return False, "🚫 Unauthorized user."
        if not record.future.done():
            record.future.set_result(approved)
        badge = "✅ Approved" if approved else "❌ Denied"
        return True, f"{badge}\n\n`{record.summary}`"


def _chunk_text(text: str, limit: int = TELEGRAM_MAX_LEN) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts = [text[i : i + limit - 12] for i in range(0, len(text), limit - 12)]
    return [f"{p}\n[{idx + 1}/{len(parts)}]" for idx, p in enumerate(parts)]


class JarvisTelegramGateway:
    def __init__(self, token: str, allowed_user_ids: set[int], gemini_brain=None):
        self.token = token
        self.allowed_user_ids = allowed_user_ids
        self.gemini_brain = gemini_brain
        self.lane_queue: LaneCommandQueue | None = None
        self.session_files: dict[str, list[dict]] = defaultdict(list)
        self.app: Application | None = None
        self.approval_bridge: TelegramApprovalBridge | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop_event: asyncio.Event | None = None

    def _is_allowed(self, user_id: int | None) -> bool:
        """STRICT ISOLATION CHECK: Jarvis will never process or respond to any ID not in allowed_user_ids."""
        return user_id is not None and user_id in self.allowed_user_ids

    async def _on_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        if not user or not self._is_allowed(user.id):
            return
        await update.message.reply_text(
            "J.A.R.V.I.S. Telegram Gateway online, sir.\n"
            "• Send any instruction.\n"
            "• Upload a PDF, Word (.docx), or Excel (.xlsx) file and tell me what to edit.\n"
            "• Use /clearfiles to clear uploaded files from your Telegram context."
        )

    async def _on_clear_files(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        if not user or not self._is_allowed(user.id):
            return
        lane = f"telegram:{user.id}"
        self.session_files[lane].clear()
        await update.message.reply_text("🗑️ Cleared all uploaded files from your Telegram session context, sir.")

    async def _on_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        msg = update.message
        if not user or not msg or not msg.document or not self._is_allowed(user.id):
            return

        lane = f"telegram:{user.id}"
        doc = msg.document
        fname = doc.file_name or f"upload_{uuid.uuid4().hex[:8]}"
        inbox_dir = os.path.join(get_jarvis_workspace(), "telegram_inbox")
        os.makedirs(inbox_dir, exist_ok=True)
        local_path = os.path.join(inbox_dir, fname)

        tg_file = await context.bot.get_file(doc.file_id)
        await tg_file.download_to_drive(custom_path=local_path)

        parsed = await asyncio.to_thread(parse_uploaded_file, local_path)
        self.session_files[lane].append(parsed)

        caption = (msg.caption or "").strip()
        if caption:
            await self._execute_and_reply(update, lane, caption)
        else:
            await msg.reply_text(
                f"📎 Received **{fname}** ({parsed['summary']}).\n"
                "Tell me what you would like me to analyze or edit in this file, sir.",
                parse_mode="Markdown",
            )

    async def _on_text(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user = update.effective_user
        msg = update.message
        if not user or not msg or not msg.text or not self._is_allowed(user.id):
            return
        await self._execute_and_reply(update, f"telegram:{user.id}", msg.text)

    async def _execute_and_reply(self, update: Update, lane: str, command_text: str) -> None:
        msg = update.message
        await update.effective_chat.send_action("typing")

        async def _task():
            return await asyncio.to_thread(
                process_command,
                command_text,
                self.gemini_brain,
                False,
                self.session_files[lane],
                None,
                lane,
            )

        try:
            result = await self.lane_queue.enqueue(lane, _task)
        except Exception as exc:
            await msg.reply_text(f"❌ Execution error: {exc}")
            return

        for chunk in _chunk_text(result.response):
            await msg.reply_text(chunk)

        # Send back any edited or newly created PDF/DOCX/XLSX files
        for fpath in getattr(result, "output_files", []) or []:
            if fpath and os.path.exists(fpath):
                with open(fpath, "rb") as doc_fp:
                    await msg.reply_document(
                        document=doc_fp,
                        filename=os.path.basename(fpath),
                        caption=f"📄 {os.path.basename(fpath)}",
                    )

    async def _on_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        user = update.effective_user
        if not query or not user or not query.data:
            return
        await query.answer()
        if not self._is_allowed(user.id):
            return

        _, decision, approval_id = query.data.split(":", 2)
        ok, status_text = self.approval_bridge.resolve(approval_id, user.id, decision == "approve")
        if ok:
            await query.edit_message_text(status_text, parse_mode="Markdown")
        else:
            await query.answer(status_text, show_alert=True)

    def start_in_background(self) -> None:
        """Builds Application and runs polling inside the same background event loop."""
        def _runner():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loop = loop

            try:
                # Build Application, LaneCommandQueue, and Bridge INSIDE the worker loop (Python 3.9 requirement)
                self.lane_queue = LaneCommandQueue()
                self.app = Application.builder().token(self.token).concurrent_updates(True).build()
                self.approval_bridge = TelegramApprovalBridge(self.app)

                self.app.add_handler(CommandHandler("start", self._on_start))
                self.app.add_handler(CommandHandler("clearfiles", self._on_clear_files))
                self.app.add_handler(CallbackQueryHandler(self._on_callback, pattern=r"^safety:(approve|deny):"))
                self.app.add_handler(MessageHandler(filters.Document.ALL, self._on_document))
                self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._on_text))

                get_safety_manager().attach_telegram_bridge(loop, self.approval_bridge.request_approval)
                logger.info("[TelegramGateway] Polling started successfully.")
                self.app.run_polling(allowed_updates=Update.ALL_TYPES, stop_signals=None)
            except Exception as e:
                logger.error(f"[TelegramGateway] Worker exited: {e}")

        threading.Thread(target=_runner, daemon=True, name="jarvis-telegram-gateway").start()

    def stop(self) -> None:
        """Signals the background Telegram polling loop to shut down cleanly."""
        if self.app and self._loop and not self._loop.is_closed():
            try:
                self._loop.call_soon_threadsafe(self.app.stop_running)
            except Exception:
                pass
