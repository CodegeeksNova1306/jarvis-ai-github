from __future__ import annotations

"""J.A.R.V.I.S. — Deterministic Safety Manager & Approval Bridge
Enforces AUTO / ASK / BLOCK rules independently of Gemini.
Routes confirmation prompts to either the Desktop GUI or Telegram inline buttons.
"""
import asyncio
import json
import os
import re
import threading
import tkinter as tk
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from tkinter import messagebox
from typing import Any, Awaitable, Callable


class PermissionPolicy(str, Enum):
    AUTO = "auto"
    ASK = "ask"
    BLOCK = "block"


class SafetyViolationError(PermissionError):
    """Raised when an action is blocked by policy or denied by the user."""


@dataclass(frozen=True)
class ActionRequest:
    action_type: str
    target: str
    session_id: str = "desktop:local"
    metadata: dict[str, Any] = field(default_factory=dict)


DEFAULT_POLICIES: dict[str, PermissionPolicy] = {
    "answer_question": PermissionPolicy.AUTO,
    "read_file": PermissionPolicy.AUTO,
    "summarize_content": PermissionPolicy.AUTO,
    "open_app": PermissionPolicy.AUTO,
    "edit_document": PermissionPolicy.ASK,
    "delete_file": PermissionPolicy.ASK,
    "execute_terminal": PermissionPolicy.ASK,
    "playwright_action": PermissionPolicy.ASK,
    "auth_login": PermissionPolicy.BLOCK,
    "auth_signup": PermissionPolicy.BLOCK,
    "enter_password": PermissionPolicy.BLOCK,
}

DANGEROUS_PATTERNS = [
    re.compile(r"\b(rm\s+-rf|del\s+/f|format\s+[a-z]:|mkfs|shutdown|reg\s+delete)\b", re.I),
    re.compile(r"(password|passwd|secret|api[_-]?key|token|credential)", re.I),
]


class SafetyManager:
    def __init__(self, audit_log_path: str | None = None):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.audit_log_path = Path(audit_log_path or os.path.join(base_dir, "safety_audit_log.jsonl"))
        self.policies = dict(DEFAULT_POLICIES)
        # Async callback registered by JarvisTelegramGateway:
        # async def fn(session_id: str, action_type: str, target: str) -> bool
        self.telegram_approver: Callable[[str, str, str], Awaitable[bool]] | None = None
        self._telegram_loop: asyncio.AbstractEventLoop | None = None
        # Sync callback registered by JarvisWhatsAppGateway:
        # def fn(session_id: str, action_type: str, target: str) -> bool
        self.whatsapp_approver: Callable[[str, str, str], bool] | None = None

    def attach_telegram_bridge(
        self,
        loop: asyncio.AbstractEventLoop,
        approver_fn: Callable[[str, str, str], Awaitable[bool]],
    ) -> None:
        self._telegram_loop = loop
        self.telegram_approver = approver_fn

    def attach_whatsapp_bridge(
        self,
        approver_fn: Callable[[str, str, str], bool],
    ) -> None:
        self.whatsapp_approver = approver_fn

    def _write_audit(self, req: ActionRequest, policy: PermissionPolicy, decision: str, reason: str) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": req.session_id,
            "action_type": req.action_type,
            "target": req.target,
            "policy": policy.value,
            "decision": decision,
            "reason": reason,
        }
        try:
            with self.audit_log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            print(f"[SafetyManager] Audit log error: {e}")

    def _ask_desktop_sync(self, req: ActionRequest) -> bool:
        """Thread-safe native Windows confirmation popup for desktop/voice sessions."""
        result_holder = {"approved": False}
        done_event = threading.Event()

        def _popup():
            try:
                root = tk.Tk()
                root.withdraw()
                root.attributes("-topmost", True)
                result_holder["approved"] = messagebox.askyesno(
                    title="J.A.R.V.I.S. Safety Manager — Permission Required",
                    message=(
                        f"Action: {req.action_type}\n"
                        f"Target: {req.target}\n\n"
                        "Allow J.A.R.V.I.S. to proceed?"
                    ),
                    icon="warning",
                )
                root.destroy()
            except Exception as e:
                print(f"[SafetyManager] Desktop dialog error: {e}")
            finally:
                done_event.set()

        threading.Thread(target=_popup, daemon=True).start()
        done_event.wait(timeout=120.0)
        return result_holder["approved"]

    def authorize_sync(self, req: ActionRequest) -> None:
        """
        Synchronous gatekeeper safe to call from commands.py worker threads
        (works for both Desktop GUI threads and Telegram bot threads).
        """
        for pat in DANGEROUS_PATTERNS:
            if pat.search(req.target):
                self._write_audit(req, PermissionPolicy.BLOCK, "BLOCKED", f"Matched {pat.pattern}")
                raise SafetyViolationError(f"Blocked by Safety Policy: {req.target}")

        policy = self.policies.get(req.action_type, PermissionPolicy.ASK)
        if policy == PermissionPolicy.BLOCK:
            self._write_audit(req, policy, "BLOCKED", "Explicitly blocked action")
            raise SafetyViolationError(f"Action '{req.action_type}' is strictly prohibited.")

        if policy == PermissionPolicy.AUTO:
            self._write_audit(req, policy, "ALLOWED_AUTO", "Auto-approved policy")
            return

        # Policy == PermissionPolicy.ASK
        if req.session_id.startswith("telegram:") and self.telegram_approver and self._telegram_loop:
            future = asyncio.run_coroutine_threadsafe(
                self.telegram_approver(req.session_id, req.action_type, req.target),
                self._telegram_loop,
            )
            approved = future.result(timeout=130.0)
        elif req.session_id.startswith("whatsapp:") and self.whatsapp_approver:
            approved = self.whatsapp_approver(req.session_id, req.action_type, req.target)
        else:
            approved = self._ask_desktop_sync(req)

        if approved:
            self._write_audit(req, policy, "APPROVED_BY_USER", "User confirmed action")
            return

        self._write_audit(req, policy, "DENIED_BY_USER", "User denied or timed out")
        raise SafetyViolationError("Action cancelled — permission denied by user.")


_global_safety_manager: SafetyManager | None = None


def get_safety_manager() -> SafetyManager:
    global _global_safety_manager
    if _global_safety_manager is None:
        _global_safety_manager = SafetyManager()
    return _global_safety_manager
