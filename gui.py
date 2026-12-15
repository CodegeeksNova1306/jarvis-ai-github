"""
J.A.R.V.I.S. — Futuristic GUI
Dark-themed CustomTkinter interface with animated orb, chat display, voice controls,
and Gemini AI integration for conversation and web search.
"""

import customtkinter as ctk
import threading
import datetime
import math
import json
import os
import re

from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox
from voice import VoiceEngine
from commands import process_command
from browser_service import BrowserService, is_explicit_browser_task

# ── Config file for API key persistence ──────────────────────────────
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

# ── Theme ────────────────────────────────────────────────────────────

BG_DARK = "#0a0a0f"
BG_PANEL = "#111118"
BG_INPUT = "#1a1a25"
ACCENT = "#00d4ff"
ACCENT_DIM = "#005f73"
ACCENT_GLOW = "#00e5ff"
TEXT_PRIMARY = "#e0e0e0"
TEXT_SECONDARY = "#888899"
LINK_COLOR = "#4fc3f7"
ERROR_COLOR = "#ff5252"
SUCCESS_COLOR = "#69f0ae"
GOLD = "#ffd740"


def load_config() -> dict:
    """Load saved config (API key, etc.)."""
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(config: dict):
    """Save config to disk."""
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(config, f, indent=2)
    except Exception:
        pass


class JarvisGUI:
    """Main GUI class for the J.A.R.V.I.S. assistant."""

    def __init__(self):
        # ── Window setup ─────────────────────────────────────────
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.root = ctk.CTk()
        self.root.title("J.A.R.V.I.S.")
        self.root.geometry("1100x720")
        self.root.minsize(920, 620)
        self.root.configure(fg_color=BG_DARK)

        # ── State ────────────────────────────────────────────────
        self.voice = VoiceEngine()
        self.gemini_brain = None
        self.status_var = ctk.StringVar(value="Online — No AI Key")
        self.is_listening = False
        self.is_in_active_session = False
        self.orb_angle = 0
        self.orb_pulse = 0
        self.orb_active = False
        self.floating_symbol = None
        # Playwright is OFF by default and only available while Hover Mode is active.
        self.hover_mode_active = False
        self.playwright_mode_enabled = False
        self.browser_service = None
        # All Playwright sync API work must stay on one thread.
        self._browser_executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="jarvis-playwright",
        )
        self.uploaded_files = []  # List of parsed uploaded files for multi-file chat
        self.notebook_sidebar_visible = True
        self.chat_frame = None

        # ── Load saved config ────────────────────────────────────
        config = load_config()
        saved_key = config.get("gemini_api_key", "")
        saved_model = config.get("preferred_model", "gemini-2.5-flash")
        self.wake_word_enabled = config.get("wake_word_enabled", True)
        self.telegram_gateway = None
        if saved_key or (saved_model and "qwen" in str(saved_model).lower()):
            self._init_gemini(saved_key, preferred_model=saved_model)

        tg_token = config.get("telegram_bot_token", "").strip()
        tg_users = {int(uid) for uid in config.get("telegram_allowed_user_ids", []) if str(uid).isdigit()}
        if tg_token and tg_users:
            try:
                from telegram_gateway import JarvisTelegramGateway
                self.telegram_gateway = JarvisTelegramGateway(
                    token=tg_token,
                    allowed_user_ids=tg_users,
                    gemini_brain=self.gemini_brain,
                )
                self.telegram_gateway.start_in_background()
            except Exception as e:
                print(f"[TelegramGateway] Init warning: {e}")

        # ── Start WhatsApp Gateway if enabled ────────────────────
        wa_enabled = config.get("whatsapp_enabled", False)
        wa_number = config.get("whatsapp_allowed_number", "").strip()
        self.whatsapp_gateway = None
        if wa_enabled:
            try:
                from whatsapp_gateway import JarvisWhatsAppGateway
                self.whatsapp_gateway = JarvisWhatsAppGateway(
                    allowed_number=wa_number,
                    gemini_brain=self.gemini_brain,
                    headless=config.get("whatsapp_headless", False),
                )
                self.whatsapp_gateway.start_in_background()
            except Exception as e:
                print(f"[WhatsAppGateway] Init warning: {e}")

        # ── Start Wake Word Listener if enabled ──────────────────
        if self.wake_word_enabled:
            self.voice.start_wake_word_listener(self._on_wake_word)

        # ── Build UI ─────────────────────────────────────────────
        self._build_header()
        self._build_main_area()
        self._build_input_bar()
        self._build_status_bar()

        # ── Start orb animation ──────────────────────────────────
        self._animate_orb()

        # ── Welcome message ──────────────────────────────────────
        from utils import get_greeting
        greeting = get_greeting()
        wake_status = "ACTIVE (Say 'Jarvis' anytime)" if self.wake_word_enabled else "OFF"
        if self.gemini_brain and self.gemini_brain.is_configured:
            model_disp = "Local Qwen 3.5 2B (Offline Mode)" if getattr(self.gemini_brain, "is_local_qwen", False) else self.gemini_brain.active_model_name
            welcome = (
                f"{greeting} I am J.A.R.V.I.S., your AI assistant powered by {model_disp}.\n"
                f"🎙️ Background wake-word is {wake_status}. How may I help you?"
            )
        else:
            welcome = (
                f"{greeting} I am J.A.R.V.I.S.\n\n"
                "⚡ Offline Fallback Mode Active (Local Qwen / Autonomous Heuristic Engine).\n"
                f"🎙️ Background wake-word is {wake_status}."
            )
        self.root.after(500, lambda: self._add_jarvis_message(welcome))
        speak_welcome = f"{greeting} I am Jarvis. Background wake word is active." if self.wake_word_enabled else f"{greeting} I am Jarvis. How may I help you?"
        self.root.after(800, lambda: self.voice.speak(speak_welcome))

        # ── Handle window close ──────────────────────────────────
        self.root.protocol("WM_DELETE_WINDOW", self._on_window_close)

    # ── Window Control & Wake Word ───────────────────────────────────

    def bring_to_front(self):
        """Restore window from background/minimized and force it to foreground."""
        try:
            self.root.deiconify()
            self.root.state("normal")
            self.root.attributes("-topmost", True)
            self.root.update()
            self.root.lift()
            self.root.focus_force()
            self.root.after(300, lambda: self.root.attributes("-topmost", False))

            import ctypes
            hwnd = self.root.winfo_id()
            ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception as e:
            print(f"[GUI] Bring to front error: {e}")

    def _on_wake_word(self, phrase: str):
        """Triggered from background voice thread when 'Jarvis' is heard."""
        self.root.after(0, lambda: self._handle_wake_word(phrase))

    def _handle_wake_word(self, phrase: str):
        """Handle wake command and activate continuous background session."""
        self.is_in_active_session = True

        # Extract any command said together with the wake word
        clean = phrase.lower()
        cmd_part = ""
        for trigger in ("hey jarvis", "jarvis", "javis", "jarves", "travis", "service"):
            if trigger in clean:
                parts = clean.split(trigger, 1)
                cmd_part = parts[1].strip() if len(parts) > 1 else ""
                break

        cmd_part = re.sub(r"^[,.\s]+", "", cmd_part).strip()

        if cmd_part:
            self.status_var.set(f"⚡ Active Session: '{cmd_part}'")
            self._execute_command(cmd_part, from_voice=True, from_session=True)
        else:
            self.status_var.set("⚡ Jarvis Active — Listening in background...")
            self._add_jarvis_message("Yes, sir? How may I assist you?")
            self.voice.speak("Yes, sir?")
            # Start listening once speech finishes to prevent mic feedback
            self.root.after(400, self._start_session_followup_listening)

    def _start_listening_after_speech(self):
        """Wait until Jarvis finishes speaking before opening the microphone."""
        if self.voice.is_speaking:
            self.root.after(200, self._start_listening_after_speech)
        else:
            self.root.after(100, self._on_mic_click)

    def _toggle_wake_word(self):
        """Toggle background wake word listening."""
        self.wake_word_enabled = not self.wake_word_enabled
        config = load_config()
        config["wake_word_enabled"] = self.wake_word_enabled
        save_config(config)

        if self.wake_word_enabled:
            self.voice.start_wake_word_listener(self._on_wake_word)
            self.wake_btn.configure(
                text="🎙️ Wake: ON",
                fg_color=ACCENT_DIM,
                hover_color=ACCENT,
                text_color="white"
            )
            self._add_jarvis_message("🎙️ Wake word monitoring active. Say 'Jarvis' anytime (even in background).")
            self.voice.speak("Wake word monitoring active, sir.")
        else:
            self.voice.stop_wake_word_listener()
            self.wake_btn.configure(
                text="🎙️ Wake: OFF",
                fg_color=BG_INPUT,
                hover_color=ACCENT_DIM,
                text_color=TEXT_SECONDARY
            )
            self._add_jarvis_message("🎙️ Wake word monitoring disabled.")

    def _hide_to_background(self):
        """Hide window into background while wake-word continues listening."""
        self.root.withdraw()
        if self.wake_word_enabled:
            self.voice.speak("Running in the background, sir. Say Jarvis anytime to wake me.")

    def _on_window_close(self):
        """When user clicks X, minimize to background if wake-word is on."""
        if self.wake_word_enabled:
            self._hide_to_background()
        else:
            self._on_close()

    # ── Gemini Init ──────────────────────────────────────────────────

    def _init_gemini(self, api_key: str, preferred_model: str = None) -> tuple:
        """Initialize the AI brain with the given API key. Returns (success, model_name, error_msg)."""
        try:
            from gemini_brain import GeminiBrain
            self.gemini_brain = GeminiBrain(api_key, preferred_model=preferred_model)
            if self.gemini_brain.is_configured:
                if hasattr(self, "telegram_gateway") and self.telegram_gateway:
                    self.telegram_gateway.gemini_brain = self.gemini_brain
                tag = "Local AI" if getattr(self.gemini_brain, "is_local_qwen", False) else "AI"
                self.status_var.set(f"Online — {tag} ({self.gemini_brain.active_model_name}) ✓")
                if hasattr(self, "ai_indicator"):
                    self.ai_indicator.configure(text_color=SUCCESS_COLOR)
                return True, self.gemini_brain.active_model_name, None
            else:
                # If Gemini could not configure (e.g. offline), automatically check Ollama!
                from fallback_brain import get_ollama_info
                host, model_name = get_ollama_info()
                if host:
                    active_model = model_name or "qwen3.5:2b"
                    self.gemini_brain.active_model_name = active_model
                    self.gemini_brain.is_local_qwen = True
                    self.gemini_brain.is_configured = True
                    self.status_var.set(f"Offline — Local AI ({active_model}) ✓")
                    if hasattr(self, "ai_indicator"):
                        self.ai_indicator.configure(text_color=SUCCESS_COLOR)
                    return True, active_model, None

                err = self.gemini_brain.init_error or "Unknown initialization error"
                self.status_var.set("Offline — Heuristic Fallback Engine")
                if hasattr(self, "ai_indicator"):
                    self.ai_indicator.configure(text_color=GOLD)
                return False, None, err
        except Exception as e:
            print(f"Gemini init error: {e}")
            self.status_var.set("Online — AI Error")
            return False, None, str(e)

    # ── Hover Mode & Floating HUD Controller ─────────────────────────

    def switch_to_hover_mode(self):
        """Minimize main dashboard and show the transparent floating Jarvis symbol."""
        self.hover_mode_active = True
        self.root.withdraw()
        if self.floating_symbol is None:
            from floating_widget import JarvisFloatingSymbol
            self.floating_symbol = JarvisFloatingSymbol(controller=self)
        else:
            self.floating_symbol.show()
        self.status_var.set("💫 Hover Mode Active")
        self.voice.speak("Hover mode engaged, sir. Click my symbol anytime.")

    def restore_full_gui(self):
        """Restore the full dashboard window and hide the floating symbol."""
        self.hover_mode_active = False
        self._disable_playwright_mode(announce=False)
        if self.floating_symbol:
            self.floating_symbol.hide()
        self.bring_to_front()
        self.status_var.set("Online — Full Dashboard")
        self.voice.speak("Full dashboard restored, sir.")

    def execute_command(self, text: str, from_voice: bool = False):
        """Exposed to floating HUD for direct command execution."""
        self._execute_command(text, from_voice=from_voice)

    def trigger_mic_from_hud(self):
        """Triggered from floating HUD mic button or symbol right-click."""
        self._on_mic_click()

    # ── Header ───────────────────────────────────────────────────────

    def _build_header(self):
        header = ctk.CTkFrame(self.root, fg_color=BG_PANEL, height=60, corner_radius=0)
        header.pack(fill="x", padx=0, pady=0)
        header.pack_propagate(False)

        title = ctk.CTkLabel(
            header,
            text="⟨ J.A.R.V.I.S. ⟩",
            font=ctk.CTkFont(family="Consolas", size=24, weight="bold"),
            text_color=ACCENT,
        )
        title.pack(side="left", padx=20, pady=10)

        subtitle = ctk.CTkLabel(
            header,
            text="Just A Rather Very Intelligent System",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
        )
        subtitle.pack(side="left", padx=5, pady=10)

        # Header controls (right side)
        # Settings button
        settings_btn = ctk.CTkButton(
            header,
            text="⚙️ Settings",
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            corner_radius=8,
            width=95,
            height=32,
            command=self._open_settings,
        )
        settings_btn.pack(side="right", padx=(5, 20), pady=14)

        # Hover Mode button
        hover_btn = ctk.CTkButton(
            header,
            text="💫 Hover",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=8,
            width=90,
            height=32,
            command=self.switch_to_hover_mode,
        )
        hover_btn.pack(side="right", padx=5, pady=14)

        # Run in Background button
        bg_btn = ctk.CTkButton(
            header,
            text="👁️ Background",
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            corner_radius=8,
            width=115,
            height=32,
            command=self._hide_to_background,
        )
        bg_btn.pack(side="right", padx=5, pady=14)

        # Wake Word Toggle button
        self.wake_btn = ctk.CTkButton(
            header,
            text="🎙️ Wake: ON" if self.wake_word_enabled else "🎙️ Wake: OFF",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=ACCENT_DIM if self.wake_word_enabled else BG_INPUT,
            hover_color=ACCENT,
            text_color="white" if self.wake_word_enabled else TEXT_SECONDARY,
            corner_radius=8,
            width=120,
            height=32,
            command=self._toggle_wake_word,
        )
        self.wake_btn.pack(side="right", padx=5, pady=14)

        # NotebookLM Toggle button
        self.notebook_toggle_btn = ctk.CTkButton(
            header,
            text="📚 Notebooks",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=ACCENT_DIM if self.notebook_sidebar_visible else BG_INPUT,
            hover_color=ACCENT,
            text_color="white" if self.notebook_sidebar_visible else TEXT_SECONDARY,
            corner_radius=8,
            width=115,
            height=32,
            command=self._toggle_notebook_sidebar,
        )
        self.notebook_toggle_btn.pack(side="right", padx=5, pady=14)

        # AI status indicator
        self.ai_indicator = ctk.CTkLabel(
            header,
            text="● AI",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=SUCCESS_COLOR if (self.gemini_brain and self.gemini_brain.is_configured) else ERROR_COLOR,
        )
        self.ai_indicator.pack(side="right", padx=5, pady=14)

    # ── Settings Dialog ──────────────────────────────────────────────

    def _open_settings(self):
        """Open a dialog for API key, model, and Telegram gateway configuration."""
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("J.A.R.V.I.S. Settings")
        dialog.geometry("540x540")
        dialog.configure(fg_color=BG_DARK)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)

        # Center the dialog
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 270
        y = self.root.winfo_y() + (self.root.winfo_height() // 2) - 270
        dialog.geometry(f"+{x}+{y}")

        # Title
        ctk.CTkLabel(
            dialog,
            text="⚙️  AI Core & Telegram Configuration",
            font=ctk.CTkFont(family="Consolas", size=20, weight="bold"),
            text_color=ACCENT,
        ).pack(pady=(16, 4))

        # Description
        ctk.CTkLabel(
            dialog,
            text="Configure your Google Gemini API key or choose Local Qwen 3.5 2B (Ollama).\n"
                 "Manage your Telegram Remote Gateway settings below.",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
            justify="center",
        ).pack(pady=(2, 10))

        # API key entry
        ctk.CTkLabel(
            dialog,
            text="Gemini API Key:",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45)

        config = load_config()
        existing_key = config.get("gemini_api_key", "")
        existing_model = config.get("preferred_model", "gemini-2.5-flash")

        key_entry = ctk.CTkEntry(
            dialog,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=8,
            height=34,
            width=450,
            placeholder_text="Paste your Gemini API key (AIza...)",
            show="•",
        )
        key_entry.pack(padx=45, pady=(3, 3))
        if existing_key:
            key_entry.insert(0, existing_key)

        # Show key checkbox
        show_var = ctk.BooleanVar(value=False)
        def toggle_show():
            key_entry.configure(show="" if show_var.get() else "•")

        ctk.CTkCheckBox(
            dialog,
            text="Show API key",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
            variable=show_var,
            command=toggle_show,
            fg_color=ACCENT_DIM,
            hover_color=ACCENT,
        ).pack(anchor="w", padx=45, pady=(0, 6))

        # Model selection
        ctk.CTkLabel(
            dialog,
            text="Preferred AI Model:",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45)

        model_dropdown = ctk.CTkOptionMenu(
            dialog,
            values=[
                "qwen3.5:2b (Local Ollama / No API Key)",
                "gemini-3.8-flash",
                "gemini-3.5-flash",
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash",
                "gemini-3.0-flash",
            ],
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            button_color=ACCENT_DIM,
            button_hover_color=ACCENT,
            text_color=TEXT_PRIMARY,
            dropdown_fg_color=BG_PANEL,
            dropdown_text_color=TEXT_PRIMARY,
            width=450,
            height=32,
        )
        model_dropdown.pack(padx=45, pady=(3, 8))
        if existing_model and "qwen" in existing_model.lower():
            model_dropdown.set("qwen3.5:2b (Local Ollama / No API Key)")
        elif existing_model in [
            "gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash", "gemini-3.0-flash"
        ]:
            model_dropdown.set(existing_model)
        else:
            model_dropdown.set("gemini-3.8-flash")

        # Telegram Gateway Options
        ctk.CTkLabel(
            dialog,
            text="✈️ Telegram Bot Token:",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45, pady=(2, 2))

        tg_token_entry = ctk.CTkEntry(
            dialog,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=8,
            height=32,
            width=450,
            show="•",
            placeholder_text="BotFather token (e.g. 123456789:ABCdef...)",
        )
        tg_token_entry.pack(padx=45, pady=(0, 6))
        if config.get("telegram_bot_token"):
            tg_token_entry.insert(0, config.get("telegram_bot_token"))

        ctk.CTkLabel(
            dialog,
            text="Allowed Telegram User IDs (comma-separated):",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=45, pady=(0, 2))

        tg_users_entry = ctk.CTkEntry(
            dialog,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=8,
            height=32,
            width=450,
            placeholder_text="e.g. 123456789 (get yours from @userinfobot)",
        )
        tg_users_entry.pack(padx=45, pady=(0, 8))
        if config.get("telegram_allowed_user_ids"):
            tg_users_entry.insert(0, ", ".join(str(u) for u in config.get("telegram_allowed_user_ids", [])))

        # Status label
        status_label = ctk.CTkLabel(
            dialog,
            text="",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=TEXT_SECONDARY,
            wraplength=450,
        )
        status_label.pack(pady=(0, 6))

        # Buttons
        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(pady=4)

        def save_key():
            key = key_entry.get().strip()
            chosen_model = model_dropdown.get().strip()
            is_qwen = "qwen" in chosen_model.lower()
            tg_token = tg_token_entry.get().strip()
            tg_users_raw = tg_users_entry.get().strip()
            tg_users_list = [int(u.strip()) for u in tg_users_raw.split(",") if u.strip().isdigit()]

            if not key and not is_qwen:
                status_label.configure(text="⚠️  Please enter an API key (or select Qwen 3.5 2B for offline mode).", text_color=GOLD)
                return

            def apply_gateway_config():
                cur = load_config()
                cur["whatsapp_enabled"] = False
                cur["telegram_bot_token"] = tg_token
                cur["telegram_allowed_user_ids"] = tg_users_list
                save_config(cur)
                if getattr(self, "whatsapp_gateway", None):
                    try:
                        self.whatsapp_gateway.stop()
                    except Exception:
                        pass
                if tg_token and tg_users_list:
                    try:
                        if getattr(self, "telegram_gateway", None):
                            self.telegram_gateway.stop()
                        from telegram_gateway import JarvisTelegramGateway
                        self.telegram_gateway = JarvisTelegramGateway(
                            token=tg_token,
                            allowed_user_ids=set(tg_users_list),
                            gemini_brain=self.gemini_brain,
                        )
                        self.telegram_gateway.start_in_background()
                    except Exception as e:
                        print(f"[TelegramGateway] Start error: {e}")
                elif getattr(self, "telegram_gateway", None):
                    self.telegram_gateway.stop()

            if is_qwen:
                status_label.configure(text="⏳  Connecting to local Ollama (127.0.0.1:11434)...", text_color=ACCENT)
                dialog.update()

                def test_and_save_qwen():
                    apply_gateway_config()
                    from fallback_brain import get_ollama_info
                    host, model_name = get_ollama_info()
                    active_model = model_name or "qwen3.5:2b"
                    cfg = load_config()
                    cfg["preferred_model"] = active_model
                    if key:
                        cfg["gemini_api_key"] = key
                    save_config(cfg)

                    success, model_used, err_msg = self._init_gemini(key or "offline", preferred_model=active_model)
                    if host:
                        msg = f"✅ Connected to local Ollama ({model_used})! All skills active."
                        self.root.after(0, lambda: self._on_settings_success(dialog, status_label, f"Local {model_used}"))
                    else:
                        msg = "💾 Saved Qwen 3.5 2B as primary model! (Ollama not currently detected at 127.0.0.1:11434 - start Ollama to use offline AI)."
                        self.root.after(0, lambda: status_label.configure(text=msg, text_color=GOLD))
                        self.root.after(2500, dialog.destroy)

                threading.Thread(target=test_and_save_qwen, daemon=True).start()
                return

            status_label.configure(text="⏳  Validating key with Google servers...", text_color=ACCENT)
            dialog.update()

            def test_and_save():
                apply_gateway_config()
                success, model_used, err_msg = self._init_gemini(key, preferred_model=chosen_model)
                if success:
                    cur = load_config()
                    cur["gemini_api_key"] = key
                    cur["preferred_model"] = chosen_model
                    save_config(cur)
                    self.root.after(0, lambda: self._on_settings_success(dialog, status_label, model_used))
                else:
                    self.root.after(0, lambda: self._on_settings_fail(status_label, err_msg))

            threading.Thread(target=test_and_save, daemon=True).start()

        save_btn = ctk.CTkButton(
            btn_frame,
            text="💾  Save & Connect",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_GLOW,
            text_color=BG_DARK,
            corner_radius=10,
            width=170,
            height=38,
            command=save_key,
        )
        save_btn.pack(side="left", padx=6)

        ctk.CTkButton(
            btn_frame,
            text="Cancel",
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            corner_radius=10,
            width=100,
            height=38,
            command=dialog.destroy,
        ).pack(side="left", padx=6)

    def _on_settings_success(self, dialog, status_label, model_name):
        self.ai_indicator.configure(text_color=SUCCESS_COLOR)
        status_label.configure(
            text=f"✅ Connected to {model_name}! AI core online.",
            text_color=SUCCESS_COLOR
        )
        self._add_jarvis_message(f"🧠 AI core initialized with {model_name}. I can now chat freely and search the live web for you, sir.")
        self.voice.speak(f"AI core online using {model_name}. At your service, sir.")
        dialog.after(1400, dialog.destroy)

    def _on_settings_fail(self, status_label, err_msg):
        self.ai_indicator.configure(text_color=ERROR_COLOR)
        short_err = str(err_msg)
        if len(short_err) > 120:
            short_err = short_err[:120] + "..."
        status_label.configure(
            text=f"❌ Connection failed: {short_err}",
            text_color=ERROR_COLOR
        )

    # ── NotebookLM Projects & Notebooks Sidebar ──────────────────────
    def _build_notebook_sidebar(self, parent):
        """Constructs the left-side NotebookLM project workspace panel."""
        self.sidebar_frame = ctk.CTkFrame(
            parent, fg_color=BG_PANEL, width=235, corner_radius=12,
            border_width=1, border_color=ACCENT_DIM
        )
        self.sidebar_frame.pack(side="left", fill="y", padx=(10, 5), pady=10)
        self.sidebar_frame.pack_propagate(False)

        header_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        header_frame.pack(fill="x", padx=10, pady=(10, 4))

        ctk.CTkLabel(
            header_frame,
            text="📚 NOTEBOOK LM",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            text_color=ACCENT,
        ).pack(side="left")

        # Close Sidebar (✕) button
        close_btn = ctk.CTkButton(
            header_frame,
            text="✕",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            width=24,
            height=24,
            fg_color="transparent",
            hover_color="#882222",
            text_color=TEXT_SECONDARY,
            corner_radius=4,
            command=self._toggle_notebook_sidebar
        )
        close_btn.pack(side="right", padx=(3, 0))

        # New Notebook (＋) button
        new_btn = ctk.CTkButton(
            header_frame,
            text="＋ New",
            font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
            width=48,
            height=24,
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color="white",
            corner_radius=6,
            command=self._on_create_notebook_dialog
        )
        new_btn.pack(side="right", padx=2)

        # Active notebook indicator
        self.active_nb_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="Project: Loading...",
            font=ctk.CTkFont(family="Consolas", size=10, slant="italic"),
            text_color=TEXT_SECONDARY,
            anchor="w"
        )
        self.active_nb_label.pack(fill="x", padx=12, pady=(0, 4))

        # Projects / Notebooks scrollable list
        self.notebook_list_frame = ctk.CTkScrollableFrame(
            self.sidebar_frame, fg_color=BG_DARK, corner_radius=8,
            border_width=1, border_color="#1f2233", height=130
        )
        self.notebook_list_frame.pack(fill="x", padx=8, pady=2)

        # ── Attached Sources (Persistent Memory) Section ──────────────
        sources_header = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        sources_header.pack(fill="x", padx=10, pady=(6, 2))

        ctk.CTkLabel(
            sources_header,
            text="ATTACHED SOURCES",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            text_color=TEXT_SECONDARY,
        ).pack(side="left")

        # Upload Sources button
        ctk.CTkButton(
            sources_header,
            text="＋ Upload",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=58,
            height=20,
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=5,
            command=self._on_upload_sources_to_notebook
        ).pack(side="right")

        # Scrollable list for sources of active notebook
        self.sources_list_frame = ctk.CTkScrollableFrame(
            self.sidebar_frame, fg_color=BG_DARK, corner_radius=8,
            border_width=1, border_color="#1f2233", height=100
        )
        self.sources_list_frame.pack(fill="x", padx=8, pady=2)

        # Action Buttons for Active Notebook
        actions_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="REVISION TOOLS",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            text_color=TEXT_SECONDARY,
        )
        actions_label.pack(pady=(6, 2))

        ctk.CTkButton(
            self.sidebar_frame,
            text="🎴 Revise Flashcards",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            height=26,
            corner_radius=6,
            command=lambda: self._execute_command("generate flashcards")
        ).pack(fill="x", padx=10, pady=2)

        ctk.CTkButton(
            self.sidebar_frame,
            text="📝 Interactive Quiz",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            height=26,
            corner_radius=6,
            command=lambda: self._execute_command("generate quiz")
        ).pack(fill="x", padx=10, pady=2)

        ctk.CTkButton(
            self.sidebar_frame,
            text="🎓 Deep Topic Explainer",
            font=ctk.CTkFont(family="Consolas", size=10),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_PRIMARY,
            height=26,
            corner_radius=6,
            command=lambda: self._execute_command("explain key concepts in detail")
        ).pack(fill="x", padx=10, pady=2)

        # Export Tools Section
        export_label = ctk.CTkLabel(
            self.sidebar_frame,
            text="EXPORT PROJECT",
            font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            text_color=TEXT_SECONDARY,
        )
        export_label.pack(pady=(6, 2))

        export_grid = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        export_grid.pack(fill="x", padx=8, pady=2)

        ctk.CTkButton(
            export_grid, text="📄 .MD", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as md")
        ).grid(row=0, column=0, padx=2, pady=2)

        ctk.CTkButton(
            export_grid, text="📝 Word", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as docx")
        ).grid(row=0, column=1, padx=2, pady=2)

        ctk.CTkButton(
            export_grid, text="📕 PDF", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as pdf")
        ).grid(row=0, column=2, padx=2, pady=2)

        ctk.CTkButton(
            export_grid, text="📽️ PPT", font=ctk.CTkFont(family="Consolas", size=9, weight="bold"),
            width=48, height=24, fg_color=BG_INPUT, hover_color=ACCENT_DIM, text_color=TEXT_PRIMARY,
            corner_radius=6, command=lambda: self._execute_command("export notebook as pptx")
        ).grid(row=0, column=3, padx=2, pady=2)

        # Refresh sidebar content
        self._refresh_notebook_sidebar()

    def _toggle_notebook_sidebar(self):
        """Toggles the visibility of the left-side NotebookLM project panel."""
        if getattr(self, "notebook_sidebar_visible", True):
            self.sidebar_frame.pack_forget()
            self.notebook_sidebar_visible = False
            if hasattr(self, "notebook_toggle_btn"):
                self.notebook_toggle_btn.configure(fg_color=BG_INPUT, text_color=TEXT_SECONDARY)
        else:
            if hasattr(self, "chat_frame") and self.chat_frame:
                self.sidebar_frame.pack(side="left", fill="y", padx=(10, 5), pady=10, before=self.chat_frame)
            else:
                self.sidebar_frame.pack(side="left", fill="y", padx=(10, 5), pady=10)
            self.notebook_sidebar_visible = True
            if hasattr(self, "notebook_toggle_btn"):
                self.notebook_toggle_btn.configure(fg_color=ACCENT_DIM, text_color="white")
            self._refresh_notebook_sidebar()

    def _refresh_notebook_sidebar(self):
        """Populates the list of notebooks and attached sources in the sidebar."""
        from notebook_manager import get_notebook_manager
        mgr = get_notebook_manager()
        active_nb = mgr.get_notebook()
        self.active_nb_label.configure(text=f"Active: {active_nb.get('title', 'General')}")

        # 1. Populate Projects List
        for widget in self.notebook_list_frame.winfo_children():
            widget.destroy()

        notebooks = mgr.list_notebooks()
        for nb in notebooks:
            is_active = (nb["id"] == mgr.active_notebook_id)
            btn_color = ACCENT_DIM if is_active else BG_INPUT
            txt_color = "white" if is_active else TEXT_PRIMARY

            row = ctk.CTkFrame(self.notebook_list_frame, fg_color="transparent")
            row.pack(fill="x", pady=1)

            nb_btn = ctk.CTkButton(
                row,
                text=f"{'⭐ ' if is_active else '📓 '}{nb['title'][:14]}",
                font=ctk.CTkFont(family="Consolas", size=10, weight="bold" if is_active else "normal"),
                fg_color=btn_color,
                hover_color=ACCENT_GLOW if is_active else ACCENT_DIM,
                text_color=txt_color,
                anchor="w",
                height=26,
                corner_radius=6,
                command=lambda nid=nb["id"]: self._switch_notebook_click(nid)
            )
            nb_btn.pack(side="left", fill="x", expand=True, padx=(0, 2))

            # Delete Notebook Button
            del_btn = ctk.CTkButton(
                row,
                text="🗑️",
                font=ctk.CTkFont(size=9),
                width=24,
                height=26,
                fg_color="transparent",
                hover_color="#aa2222",
                text_color="#884444",
                corner_radius=4,
                command=lambda nid=nb["id"], t=nb["title"]: self._on_delete_notebook_click(nid, t)
            )
            del_btn.pack(side="right")

        # 2. Populate Attached Sources List for Active Notebook
        if hasattr(self, "sources_list_frame"):
            for widget in self.sources_list_frame.winfo_children():
                widget.destroy()

            sources = active_nb.get("sources", [])
            if not sources:
                ctk.CTkLabel(
                    self.sources_list_frame,
                    text="No files attached.\nClick '＋ Upload' above.",
                    font=ctk.CTkFont(family="Consolas", size=9),
                    text_color=TEXT_SECONDARY,
                    justify="center"
                ).pack(pady=8)
            else:
                for s in sources:
                    src_row = ctk.CTkFrame(self.sources_list_frame, fg_color="transparent")
                    src_row.pack(fill="x", pady=1)

                    fname = s.get("filename", "File")
                    lbl = ctk.CTkLabel(
                        src_row,
                        text=f"📄 {fname[:14]}",
                        font=ctk.CTkFont(family="Consolas", size=9),
                        text_color=TEXT_PRIMARY,
                        anchor="w"
                    )
                    lbl.pack(side="left", fill="x", expand=True, padx=(2, 0))

                    rm_btn = ctk.CTkButton(
                        src_row,
                        text="✕",
                        font=ctk.CTkFont(size=8, weight="bold"),
                        width=18,
                        height=20,
                        fg_color="transparent",
                        hover_color="#aa2222",
                        text_color=TEXT_SECONDARY,
                        corner_radius=3,
                        command=lambda sid=s.get("id", fname), fn=fname: self._on_remove_source_click(sid, fn)
                    )
                    rm_btn.pack(side="right")

    def _switch_notebook_click(self, notebook_id: str):
        from notebook_manager import get_notebook_manager
        mgr = get_notebook_manager()
        mgr.set_active_notebook(notebook_id)
        self._refresh_notebook_sidebar()
        nb = mgr.get_notebook()
        sources_count = len(nb.get("sources", []))
        self._add_jarvis_message(f"⭐ Switched active study notebook to: **{nb['title']}**\nNotes: {len(nb.get('notes', []))} | Sources in Memory: {sources_count} | Flashcards: {len(nb.get('flashcards', []))}")
        self.voice.speak(f"Switched notebook to {nb['title']}, sir.")

    def _on_create_notebook_dialog(self):
        dialog = ctk.CTkInputDialog(text="Enter new notebook / project title:", title="New NotebookLM Project")
        val = dialog.get_input()
        if val and val.strip():
            from notebook_manager import get_notebook_manager
            mgr = get_notebook_manager()
            new_nb = mgr.create_notebook(val.strip())
            self._refresh_notebook_sidebar()
            self._add_jarvis_message(f"📓 **Created and Activated Notebook:** **{new_nb['title']}**\nYou can now upload source files, save chats, generate flashcards, quizzes, or export anytime.")
            self.voice.speak(f"Created notebook {new_nb['title']}, sir.")

    def _on_delete_notebook_click(self, notebook_id: str, title: str):
        """Confirm and delete a study notebook."""
        import tkinter.messagebox as messagebox
        confirm = messagebox.askyesno(
            "Delete Notebook",
            f"Are you sure you want to delete the notebook '{title}'?\nAll saved notes, flashcards, and attached sources in this project will be deleted.",
            parent=self.root
        )
        if confirm:
            from notebook_manager import get_notebook_manager
            mgr = get_notebook_manager()
            res = mgr.delete_notebook(notebook_id)
            self._refresh_notebook_sidebar()
            if res.get("success"):
                self._add_jarvis_message(f"🗑️ **Deleted Study Notebook:** **{title}**\nActive notebook updated.")
                self.voice.speak(f"Deleted notebook {title}, sir.")

    def _on_upload_sources_to_notebook(self):
        """Uploads files directly into the active NotebookLM project memory."""
        from tkinter import filedialog
        filetypes = [
            ("All Supported Formats", "*.pdf;*.docx;*.doc;*.xlsx;*.xls;*.csv;*.txt;*.md;*.py;*.r;*.cmd;*.bat;*.json;*.pptx;*.ppt;*.html;*.xml"),
            ("PDF Documents", "*.pdf"),
            ("Word Documents", "*.docx;*.doc"),
            ("Excel Spreadsheets", "*.xlsx;*.xls;*.csv"),
            ("Code & Text", "*.txt;*.md;*.py;*.r;*.json;*.cmd;*.bat"),
            ("All Files", "*.*")
        ]
        paths = filedialog.askopenfilenames(
            title="Upload Source Documents to NotebookLM Memory",
            filetypes=filetypes,
            parent=self.root
        )
        if not paths:
            return

        from notebook_manager import get_notebook_manager
        mgr = get_notebook_manager()
        active_nb = mgr.get_notebook()

        added = []
        for p in paths:
            res = mgr.add_source_file(p, active_nb["id"])
            if res.get("success"):
                added.append(res["source"]["filename"])

        self._refresh_notebook_sidebar()
        if added:
            files_str = "\n".join(f"  • 📄 `{f}`" for f in added)
            msg = (
                f"📎 **Stored {len(added)} Source Document(s) in Notebook Memory:**\n"
                f"**Project:** {active_nb.get('title')}\n\n"
                f"{files_str}\n\n"
                f"💡 *These documents are now permanently stored in your notebook memory. You can ask questions, revise flashcards, or generate quizzes from them anytime.*"
            )
            self._add_jarvis_message(msg)
            self.voice.speak(f"Uploaded {len(added)} documents to {active_nb.get('title')} memory, sir.")

    def _on_remove_source_click(self, source_id: str, filename: str):
        """Confirm and remove a source document from notebook memory."""
        import tkinter.messagebox as messagebox
        confirm = messagebox.askyesno(
            "Remove Source Document",
            f"Remove '{filename}' from this notebook's persistent memory?",
            parent=self.root
        )
        if confirm:
            from notebook_manager import get_notebook_manager
            mgr = get_notebook_manager()
            res = mgr.remove_source(source_id)
            self._refresh_notebook_sidebar()
            if res.get("success"):
                self._add_jarvis_message(f"🗑️ Removed `{filename}` from notebook memory.")

    # ── Main Area (Chat + Orb) ───────────────────────────────────────

    def _build_main_area(self):
        main_frame = ctk.CTkFrame(self.root, fg_color=BG_DARK, corner_radius=0)
        main_frame.pack(fill="both", expand=True, padx=0, pady=0)
        self.main_container = main_frame

        # ── NotebookLM Projects / Notebooks Sidebar (Left) ───────
        self._build_notebook_sidebar(main_frame)

        # Chat area (center)
        self.chat_frame = ctk.CTkFrame(main_frame, fg_color=BG_DARK, corner_radius=0)
        self.chat_frame.pack(side="left", fill="both", expand=True, padx=(5, 5), pady=10)

        self.chat_display = ctk.CTkTextbox(
            self.chat_frame,
            fg_color=BG_PANEL,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(family="Consolas", size=13),
            corner_radius=12,
            border_width=1,
            border_color=ACCENT_DIM,
            wrap="word",
            state="disabled",
            cursor="arrow",
        )
        self.chat_display.pack(fill="both", expand=True)

        # Configure text tags
        self.chat_display.tag_config("user_tag", foreground="#64b5f6")
        self.chat_display.tag_config("jarvis_tag", foreground=ACCENT)
        self.chat_display.tag_config("time_tag", foreground=TEXT_SECONDARY)
        self.chat_display.tag_config("link_tag", foreground=LINK_COLOR)

        # Orb panel (right)
        orb_frame = ctk.CTkFrame(main_frame, fg_color=BG_PANEL, width=200, corner_radius=12,
                                 border_width=1, border_color=ACCENT_DIM)
        orb_frame.pack(side="right", fill="y", padx=(5, 10), pady=10)
        orb_frame.pack_propagate(False)

        orb_label = ctk.CTkLabel(
            orb_frame,
            text="CORE STATUS",
            font=ctk.CTkFont(family="Consolas", size=10, weight="bold"),
            text_color=TEXT_SECONDARY,
        )
        orb_label.pack(pady=(15, 5))

        self.orb_canvas = ctk.CTkCanvas(
            orb_frame, width=170, height=170,
            bg=BG_PANEL, highlightthickness=0,
        )
        self.orb_canvas.pack(pady=10)

        self.orb_status_label = ctk.CTkLabel(
            orb_frame,
            text="● ONLINE",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            text_color=SUCCESS_COLOR,
        )
        self.orb_status_label.pack(pady=5)

        # Mic button
        self.mic_button = ctk.CTkButton(
            orb_frame,
            text="🎤  LISTEN",
            font=ctk.CTkFont(family="Consolas", size=14, weight="bold"),
            fg_color=ACCENT_DIM,
            hover_color=ACCENT,
            text_color="white",
            corner_radius=20,
            height=45,
            command=self._on_mic_click,
        )
        self.mic_button.pack(padx=15, pady=(10, 5), fill="x")

        # Quick action buttons
        quick_frame = ctk.CTkFrame(orb_frame, fg_color="transparent")
        quick_frame.pack(padx=15, pady=5, fill="x")

        quick_actions = [
            ("📸 Screen", "what's on my screen"),
            ("🧠 Memory", "what do you remember about me"),
            ("📂 Files", "list files in documents"),
            ("🗂️ Organize", "organize downloads"),
            ("📊 Excel", "create a spreadsheet with monthly budget"),
            ("📝 Word", "create a document with project proposal"),
            ("📽️ PPT", "create a presentation on artificial intelligence"),
            ("📊 System", "system info"),
        ]

        for i, (text, cmd) in enumerate(quick_actions):
            r = i // 2
            c = i % 2
            btn = ctk.CTkButton(
                quick_frame,
                text=text,
                font=ctk.CTkFont(family="Consolas", size=10),
                fg_color=BG_INPUT,
                hover_color=ACCENT_DIM,
                text_color=TEXT_PRIMARY,
                corner_radius=6,
                height=26,
                width=85,
                command=lambda cmd_str=cmd: self._execute_command(cmd_str),
            )
            btn.grid(row=r, column=c, padx=2, pady=2, sticky="ew")
        quick_frame.grid_columnconfigure(0, weight=1)
        quick_frame.grid_columnconfigure(1, weight=1)

        # Separator
        ctk.CTkLabel(orb_frame, text="─" * 20, text_color=ACCENT_DIM,
                     font=ctk.CTkFont(size=8)).pack(pady=5)

        # Reset chat button
        ctk.CTkButton(
            orb_frame,
            text="🔄 Reset Chat",
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_SECONDARY,
            corner_radius=8,
            height=28,
            command=lambda: self._execute_command("reset chat"),
        ).pack(padx=15, fill="x", pady=2)

        # Hover symbol mode button
        ctk.CTkButton(
            orb_frame,
            text="💫 Hover Symbol Mode",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=8,
            height=28,
            command=self.switch_to_hover_mode,
        ).pack(padx=15, fill="x", pady=2)

        # Run in background button
        ctk.CTkButton(
            orb_frame,
            text="👁️ Hide to Background",
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_SECONDARY,
            corner_radius=8,
            height=28,
            command=self._hide_to_background,
        ).pack(padx=15, fill="x", pady=2)

        # Full Exit button
        ctk.CTkButton(
            orb_frame,
            text="⏻ Exit Jarvis",
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color=BG_INPUT,
            hover_color=ERROR_COLOR,
            text_color=ERROR_COLOR,
            corner_radius=8,
            height=28,
            command=self._on_close,
        ).pack(padx=15, fill="x", pady=(2, 10))

    # ── Input Bar ────────────────────────────────────────────────────

    def _build_input_bar(self):
        input_frame = ctk.CTkFrame(self.root, fg_color=BG_PANEL, height=58, corner_radius=0)
        input_frame.pack(fill="x", padx=0, pady=0)
        input_frame.pack_propagate(False)

        inner = ctk.CTkFrame(input_frame, fg_color="transparent")
        inner.pack(fill="x", padx=15, pady=8)

        # Upload Button for Multi-File Uploads
        self.upload_btn = ctk.CTkButton(
            inner,
            text="📎 Upload",
            font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
            fg_color=BG_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=10,
            width=85,
            height=38,
            command=self._on_upload_files
        )
        self.upload_btn.pack(side="left", padx=(0, 8))

        self.input_entry = ctk.CTkEntry(
            inner,
            placeholder_text="Ask me anything... (e.g. 'analyze these files', 'create a presentation', 'search for AI')",
            font=ctk.CTkFont(family="Consolas", size=13),
            fg_color=BG_INPUT,
            text_color=TEXT_PRIMARY,
            border_color=ACCENT_DIM,
            corner_radius=10,
            height=38,
        )
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.input_entry.bind("<Return>", self._on_enter)

        send_btn = ctk.CTkButton(
            inner,
            text="➤  Send",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_GLOW,
            text_color=BG_DARK,
            corner_radius=10,
            width=100,
            height=38,
            command=self._on_send,
        )
        send_btn.pack(side="right")

    def _on_upload_files(self):
        """Open multi-file selection dialog and parse uploaded files."""
        from tkinter import filedialog
        from file_parser import parse_uploaded_file

        filetypes = [
            ("All Supported Files", "*.pdf *.docx *.doc *.xlsx *.xls *.csv *.txt *.md *.py *.r *.cmd *.bat *.pptx *.json *.png *.jpg *.jpeg *.webp"),
            ("PDF Documents", "*.pdf"),
            ("Word Documents", "*.docx;*.doc"),
            ("Spreadsheets", "*.xlsx;*.xls;*.csv"),
            ("Presentations", "*.pptx;*.ppt"),
            ("Code & Text", "*.py;*.r;*.cmd;*.bat;*.txt;*.md;*.json"),
            ("Images", "*.png;*.jpg;*.jpeg;*.webp"),
            ("All Files", "*.*")
        ]

        selected_paths = filedialog.askopenfilenames(
            title="Select Files to Upload into J.A.R.V.I.S. Context",
            filetypes=filetypes
        )

        if selected_paths:
            new_parsed = []
            for path in selected_paths:
                parsed = parse_uploaded_file(path)
                self.uploaded_files.append(parsed)
                new_parsed.append(parsed)

            names = [f["filename"] for f in new_parsed]
            count = len(self.uploaded_files)
            self.upload_btn.configure(
                text=f"📎 Files ({count})",
                fg_color=ACCENT_DIM,
                text_color="white"
            )

            files_summary = "\n".join([f"  • **{p['filename']}** ({p['extension'].upper()} - {p['size_bytes']//1024} KB): {p['summary']}" for p in new_parsed])
            self._add_jarvis_message(
                f"📎 **{len(new_parsed)} File(s) Attached to Conversation Context:**\n\n"
                f"{files_summary}\n\n"
                f"Total files in context: **{count}**. Ask me to analyze, compare, or generate reports based on them!"
            )
            self.voice.speak(f"Uploaded {len(new_parsed)} files into our conversation context, sir.")

    # ── Status Bar ───────────────────────────────────────────────────

    def _build_status_bar(self):
        status_frame = ctk.CTkFrame(self.root, fg_color=BG_DARK, height=25, corner_radius=0)
        status_frame.pack(fill="x", padx=0, pady=0)
        status_frame.pack_propagate(False)

        self.status_label = ctk.CTkLabel(
            status_frame,
            textvariable=self.status_var,
            font=ctk.CTkFont(family="Consolas", size=10),
            text_color=TEXT_SECONDARY,
        )
        self.status_label.pack(side="left", padx=15)

        version_label = ctk.CTkLabel(
            status_frame,
            text="v2.1.0 — Gemini Vision Powered",
            font=ctk.CTkFont(family="Consolas", size=10),
            text_color=TEXT_SECONDARY,
        )
        version_label.pack(side="right", padx=15)

    # ── Orb Animation ────────────────────────────────────────────────

    def _animate_orb(self):
        self.orb_canvas.delete("all")
        cx, cy = 85, 85
        self.orb_angle += 2
        self.orb_pulse = (self.orb_pulse + 0.05) % (2 * math.pi)

        pulse_size = 3 * math.sin(self.orb_pulse)
        outer_r = 65 + pulse_size

        # Concentric rings
        for i in range(3):
            r = outer_r - i * 15
            if r > 0:
                opacity_hex = f"#{int(30 + i * 10):02x}{int(180 - i * 40):02x}{int(220 - i * 30):02x}"
                self.orb_canvas.create_oval(
                    cx - r, cy - r, cx + r, cy + r,
                    outline=opacity_hex, width=1.5,
                )

        # Inner core
        core_r = 20 + 2 * math.sin(self.orb_pulse * 2)
        if self.orb_active:
            core_color = ACCENT_GLOW
            self.orb_status_label.configure(text="● LISTENING", text_color=ACCENT_GLOW)
        elif self.voice.is_speaking:
            core_color = "#00e676"
            self.orb_status_label.configure(text="● SPEAKING", text_color="#00e676")
        elif self.gemini_brain and self.gemini_brain.is_configured:
            core_color = ACCENT
            self.orb_status_label.configure(text="● AI ONLINE", text_color=SUCCESS_COLOR)
        else:
            core_color = GOLD
            self.orb_status_label.configure(text="● NO AI KEY", text_color=GOLD)

        self.orb_canvas.create_oval(
            cx - core_r, cy - core_r, cx + core_r, cy + core_r,
            fill=core_color, outline="",
        )

        # Rotating dots
        for i in range(3):
            angle = self.orb_angle + i * 120
            arc_r = 50
            x = cx + arc_r * math.cos(math.radians(angle))
            y = cy + arc_r * math.sin(math.radians(angle))
            dot_r = 3
            self.orb_canvas.create_oval(
                x - dot_r, y - dot_r, x + dot_r, y + dot_r,
                fill=ACCENT, outline="",
            )

        # Update floating symbol state if active
        if self.floating_symbol:
            if self.is_listening or self.orb_active:
                self.floating_symbol.set_state("listening")
            elif self.voice.is_speaking:
                self.floating_symbol.set_state("speaking")
            else:
                self.floating_symbol.set_state("idle")

        self.root.after(50, self._animate_orb)

    # ── Chat Messages ────────────────────────────────────────────────

    def _add_user_message(self, text: str):
        timestamp = datetime.datetime.now().strftime("%H:%M")
        self.chat_display.configure(state="normal")
        self.chat_display.insert("end", f"\n [{timestamp}] ", "time_tag")
        self.chat_display.insert("end", "You: ", "user_tag")
        self.chat_display.insert("end", f"{text}\n")
        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")

        if self.floating_symbol and hasattr(self.floating_symbol, "hud"):
            try:
                self.floating_symbol.hud.add_message("You", text)
            except Exception:
                pass

    def _add_jarvis_message(self, text: str):
        timestamp = datetime.datetime.now().strftime("%H:%M")
        self.chat_display.configure(state="normal")
        self.chat_display.insert("end", f"\n [{timestamp}] ", "time_tag")
        self.chat_display.insert("end", "JARVIS: ", "jarvis_tag")

        lines = text.split("\n")
        for line in lines:
            if line.strip().startswith("🔗 ") or line.strip().startswith("http"):
                self.chat_display.insert("end", f"{line}\n", "link_tag")
            else:
                self.chat_display.insert("end", f"{line}\n")

        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")

        if self.floating_symbol and hasattr(self.floating_symbol, "hud"):
            try:
                self.floating_symbol.hud.add_message("JARVIS", text)
            except Exception:
                pass

    # ── Playwright Browser Mode Helpers ──────────────────────────────

    def _get_playwright_model(self):
        """Return the existing Gemini GenerativeModel; do not create a second AI client."""
        preferred_names = ("gemini_brain", "brain", "gemini", "ai_brain")
        checked = []
        for attr_name in preferred_names:
            obj = getattr(self, attr_name, None)
            if obj is not None:
                checked.append(obj)
                model = getattr(obj, "model", None)
                if model is not None and hasattr(model, "generate_content"):
                    return model
                if hasattr(obj, "generate_content"):
                    return obj

        # Defensive fallback: check all instance attributes
        for obj in vars(self).values():
            if obj is None or any(obj is item for item in checked):
                continue
            model = getattr(obj, "model", None)
            if model is not None and hasattr(model, "generate_content"):
                return model
        return None

    def _browser_event(self, message: str):
        """Safe status updates from the Playwright worker thread."""
        print(f"[Jarvis Browser] {message}")
        try:
            self.root.after(0, lambda m=message: self.status_var.set(m[:140]))
        except Exception:
            pass

    def _ask_browser_approval(self, title: str, message: str) -> bool:
        """Show a Tk confirmation on the GUI thread, even when called by the browser worker."""
        done = threading.Event()
        result = {"approved": False}

        def show_dialog():
            try:
                result["approved"] = messagebox.askyesno(title, message, parent=self.root)
            except Exception:
                result["approved"] = False
            finally:
                done.set()

        try:
            self.root.after(0, show_dialog)
        except Exception:
            return False

        # Fail closed if the UI closes or the confirmation cannot be shown.
        if not done.wait(timeout=180):
            return False
        return bool(result["approved"])

    def _browser_task_done(self, future):
        try:
            result = future.result()
        except Exception as exc:
            result = f"Browser task failed: {type(exc).__name__}: {exc}"

        try:
            self.root.after(0, lambda r=result: self._add_jarvis_message(r))
        except Exception:
            print(result)

    def _disable_playwright_mode(self, announce=True):
        """Disable immediately; close the browser on the dedicated worker thread."""
        was_enabled = self.playwright_mode_enabled
        self.playwright_mode_enabled = False
        service = self.browser_service
        if service is not None:
            service.set_enabled(False)
            try:
                self._browser_executor.submit(service.close_browser)
            except RuntimeError:
                pass  # The executor is already shutting down.
            # Create a fresh service on the next explicit activation
            self.browser_service = None

        if announce and was_enabled:
            self._add_jarvis_message("Playwright browser mode is disabled; its isolated browser is closing.")

    def _handle_browser_mode_command(self, raw_text: str) -> bool:
        """Route opt-in browser commands before the normal command router.
        Returns True when the command belongs to browser mode and has been handled.
        """
        text = (raw_text or "").strip()
        clean = re.sub(r"^(hey\s+)?jarvis[,\.\s]*", "", text, flags=re.IGNORECASE).strip()
        low = clean.lower().strip().rstrip(".!?")

        enable_cmd = bool(re.fullmatch(
            r"(?:activate|enable|start|turn on)\s+(?:the\s+)?(?:browser|playwright)(?:\s+automation)?\s+mode",
            low,
        ))
        disable_cmd = bool(re.fullmatch(
            r"(?:deactivate|disable|stop|turn off|close)\s+(?:the\s+)?(?:browser|playwright)(?:\s+automation)?\s+mode",
            low,
        ))

        if enable_cmd:
            if not getattr(self, "hover_mode_active", False):
                self._add_jarvis_message(
                    "Playwright mode is only available in Hover Mode. Enter Hover Mode first, then say 'activate browser mode'."
                )
                return True
            model = self._get_playwright_model()
            if model is None:
                self._add_jarvis_message(
                    "I couldn't locate Jarvis's existing Gemini model. Check the GeminiBrain instance attribute in gui.py."
                )
                return True
            if self.browser_service is None:
                self.browser_service = BrowserService(
                    model=model,
                    ask_approval=self._ask_browser_approval,
                    on_event=self._browser_event,
                    max_steps=12,
                )
            self.browser_service.set_enabled(True)
            self.playwright_mode_enabled = True
            self._add_jarvis_message(
                "Playwright browser mode is enabled for this Hover Mode session. It will open a separate Chromium window only when you request a website task. Login/sign-up actions are blocked."
            )
            return True

        if disable_cmd:
            self._disable_playwright_mode(announce=True)
            return True

        is_prefixed = bool(re.match(r"^(browser|playwright)\s*:", clean, re.IGNORECASE))
        if is_prefixed:
            if not getattr(self, "hover_mode_active", False):
                self._add_jarvis_message("Blocked: browser tasks can only run while Hover Mode is active.")
                return True
            if not self.playwright_mode_enabled or self.browser_service is None:
                self._add_jarvis_message("Playwright is off. Enter Hover Mode and say 'activate browser mode' first.")
                return True
            task = re.sub(r"^(browser|playwright)\s*:\s*", "", clean, count=1, flags=re.IGNORECASE).strip()
            if not task:
                self._add_jarvis_message("Add a website and task after 'browser:', e.g. 'browser: open YouTube and play a video about SVM'.")
                return True
            future = self._browser_executor.submit(self.browser_service.run_task, task)
            future.add_done_callback(self._browser_task_done)
            self._add_jarvis_message(f"Browser task started: {task}")
            return True

        # After opt-in, route only clear website/task commands to Playwright.
        if self.playwright_mode_enabled and getattr(self, "hover_mode_active", False) and is_explicit_browser_task(clean):
            future = self._browser_executor.submit(self.browser_service.run_task, clean)
            future.add_done_callback(self._browser_task_done)
            self._add_jarvis_message(f"Browser task started: {clean}")
            return True

        return False

    def _shutdown_browser_mode(self):
        """Best-effort browser cleanup when the Jarvis window is closing."""
        self.playwright_mode_enabled = False
        service = self.browser_service
        if service is not None:
            service.set_enabled(False)
            try:
                future = self._browser_executor.submit(service.close_browser)
                future.result(timeout=3)
            except Exception:
                pass
        try:
            self._browser_executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass

    def _execute_command(self, text: str, from_voice: bool = False, from_session: bool = False):
        """Process a command in a background thread with continuous session, multi-file context, and progress streaming."""
        # Immediately halt reading of any prior response so Jarvis focuses on the new prompt
        self.voice.stop_speaking()

        if self._handle_browser_mode_command(text):
            return

        self._add_user_message(text)
        self.status_var.set("🤔 Analyzing...")

        use_screen = from_voice or from_session or self.is_in_active_session

        def progress_cb(status_msg):
            self.root.after(0, lambda: self.status_var.set(f"⚡ {status_msg}"))

        def run():
            result = process_command(
                text,
                gemini_brain=self.gemini_brain,
                include_screen=use_screen,
                uploaded_files=self.uploaded_files,
                progress_callback=progress_cb
            )
            self.root.after(0, lambda: self._handle_result(result, from_voice=from_voice, from_session=from_session))

        threading.Thread(target=run, daemon=True).start()

    def _handle_result(self, result, from_voice: bool = False, from_session: bool = False):
        """Handle command result on the main thread and guarantee voice output."""
        self._add_jarvis_message(result.response)
        if self.gemini_brain and self.gemini_brain.is_configured:
            tag = "Local AI (Qwen)" if getattr(self.gemini_brain, "is_local_qwen", False) else "AI Connected"
            self.status_var.set(f"Online — {tag} ✓")
        else:
            self.status_var.set("Offline — Fallback Active")

        # Always speak the reply aloud
        to_speak = result.speak_text or result.response
        if to_speak:
            self.voice.speak(to_speak)

        # Handle session conclusion
        if getattr(result, "should_end_session", False):
            self.is_in_active_session = False
            self.status_var.set("Online — Standing By (Say 'Jarvis' to wake)")

        # Open or focus on any newly created / edited output files
        for out_path in getattr(result, "output_files", []) or []:
            if out_path and os.path.exists(out_path):
                from file_manager import open_in_explorer
                open_in_explorer(out_path)

        if getattr(result, "should_hover_mode", False):
            self.switch_to_hover_mode()
        elif getattr(result, "should_bring_to_front", False):
            self.restore_full_gui()
        elif getattr(result, "should_hide", False):
            self._hide_to_background()

        if result.should_exit:
            self.root.after(2500, self._on_close)
            return

        # Continuous conversation: keep mic open for follow-up questions
        if from_voice and self.is_in_active_session and not getattr(result, "should_end_session", False):
            self.root.after(400, self._start_session_followup_listening)

    def _start_session_followup_listening(self):
        """Wait until Jarvis finishes speaking, then re-open microphone for the next question."""
        if not self.is_in_active_session:
            return
        if self.voice.is_speaking:
            self.root.after(200, self._start_session_followup_listening)
            return
        self._listen_for_session_followup()

    def _listen_for_session_followup(self):
        """Listen for follow-up questions without requiring the wake word again."""
        if not self.is_in_active_session or self.is_listening:
            return

        self.is_listening = True
        self.orb_active = True
        self.mic_button.configure(text="🔴  Listening...", fg_color=ERROR_COLOR)
        self.status_var.set("🎙️ Active Session — Listening for your question...")

        def session_worker():
            # Listen for follow-up question
            text = self.voice.listen(timeout=6.5, phrase_limit=15)
            self.root.after(0, lambda: self._on_session_listen_done(text))

        threading.Thread(target=session_worker, daemon=True).start()

    def _on_session_listen_done(self, text: str):
        """Handle voice follow-up in continuous active session."""
        self.is_listening = False
        self.orb_active = False
        self.mic_button.configure(text="🎤  LISTEN", fg_color=ACCENT_DIM)

        if text and not text.startswith("[Error"):
            # Clean off any 'jarvis' prefix if user said it out of habit
            clean = re.sub(r"^(hey\s+)?jarvis[,.\s]*", "", text, flags=re.IGNORECASE).strip()
            if not clean:
                clean = text
            self._execute_command(clean, from_voice=True, from_session=True)
        else:
            # Silence / timeout -> quietly conclude active session without nagging
            self.is_in_active_session = False
            self.status_var.set("Online — Standing By (Say 'Jarvis' to wake)")
            print("[Session] Active session concluded. Standing by.")

    # ── Event Handlers ───────────────────────────────────────────────

    def _on_enter(self, event):
        self._on_send()

    def _on_send(self):
        text = self.input_entry.get().strip()
        if text:
            self.input_entry.delete(0, "end")
            self._execute_command(text, from_voice=False)

    def _on_mic_click(self):
        if self.is_listening:
            return

        self.is_listening = True
        self.orb_active = True
        self.mic_button.configure(text="🔴  Listening...", fg_color=ERROR_COLOR)
        self.status_var.set("🎤 Listening...")

        def listen_thread():
            text = self.voice.listen(timeout=8, phrase_limit=15)
            self.root.after(0, lambda: self._on_listen_done(text))

        threading.Thread(target=listen_thread, daemon=True).start()

    def _on_listen_done(self, text: str):
        self.is_listening = False
        self.orb_active = False
        self.mic_button.configure(text="🎤  LISTEN", fg_color=ACCENT_DIM)

        if text and not text.startswith("[Error"):
            self._execute_command(text, from_voice=True)
        elif text.startswith("[Error"):
            self._add_jarvis_message(f"❌ {text}")
            self.voice.speak("I had trouble with speech recognition, sir. Please try speaking again.")
        else:
            self._add_jarvis_message("I didn't hear anything. Please click LISTEN and try again.")
            self.voice.speak("I didn't hear anything, sir. Please try speaking again.")

    def _on_close(self):
        if self.floating_symbol:
            try:
                self.floating_symbol.destroy()
            except Exception:
                pass
        self._shutdown_browser_mode()
        self.voice.shutdown()
        self.root.destroy()

    # ── Run ──────────────────────────────────────────────────────────

    def run(self):
        self.root.mainloop()
