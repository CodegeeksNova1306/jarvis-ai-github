"""
J.A.R.V.I.S. — Floating Symbol & Hovering HUD
Transparent, draggable desktop companion that hovers on top of any browser or app,
with single-click activation, speech recognition, and screen vision.
"""

import tkinter as tk
import customtkinter as ctk
import threading
import math
import re
import datetime

# ── Color Palette ────────────────────────────────────────────────────
TRANSPARENT_KEY = "#010101"   # Color keyed as 100% transparent on Windows
HUD_BG = "#0c0d14"
HUD_PANEL = "#13141f"
HUD_INPUT = "#1a1b29"
ACCENT = "#00d4ff"
ACCENT_GLOW = "#00f0ff"
ACCENT_DIM = "#005577"
TEXT_MAIN = "#ececf1"
TEXT_MUTED = "#8e8ea0"
SUCCESS_COLOR = "#00e676"
ERROR_COLOR = "#ff5252"
GOLD = "#ffd740"


class JarvisHoverHUD(ctk.CTkToplevel):
    """
    Sleek, translucent glassmorphism floating chat HUD attached to the floating symbol.
    Hovers on top of browsers and applications (like Cluely / Spotlight).
    """

    def __init__(self, parent_widget, controller):
        super().__init__()
        self.parent_widget = parent_widget
        self.controller = controller

        # Window configuration
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.96)
        self.configure(fg_color=HUD_BG)

        self.width = 400
        self.height = 520
        self.geometry(f"{self.width}x{self.height}")

        # Dragging support for HUD
        self._drag_x = 0
        self._drag_y = 0

        self._build_ui()
        self.bind("<Escape>", lambda e: self.hide_hud())
        self.withdraw()

    def _build_ui(self):
        # Outer container with glowing border
        self.container = ctk.CTkFrame(
            self,
            fg_color=HUD_BG,
            corner_radius=16,
            border_width=1.5,
            border_color=ACCENT_DIM
        )
        self.container.pack(fill="both", expand=True, padx=2, pady=2)

        # ── Header ───────────────────────────────────────────────
        header = ctk.CTkFrame(self.container, fg_color=HUD_PANEL, height=44, corner_radius=14)
        header.pack(fill="x", padx=6, pady=(6, 4))
        header.pack_propagate(False)

        # Drag handle / title
        title_label = ctk.CTkLabel(
            header,
            text="⟨ J.A.R.V.I.S. HUD ⟩",
            font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
            text_color=ACCENT
        )
        title_label.pack(side="left", padx=(12, 4), pady=8)

        # Allow dragging the HUD by clicking and dragging header
        header.bind("<ButtonPress-1>", self._start_drag)
        header.bind("<B1-Motion>", self._on_drag)
        title_label.bind("<ButtonPress-1>", self._start_drag)
        title_label.bind("<B1-Motion>", self._on_drag)

        # Header action buttons (right side)
        close_btn = ctk.CTkButton(
            header,
            text="✕",
            font=ctk.CTkFont(size=12, weight="bold"),
            width=28,
            height=28,
            fg_color="transparent",
            hover_color=ERROR_COLOR,
            text_color=TEXT_MUTED,
            corner_radius=6,
            command=self.hide_hud
        )
        close_btn.pack(side="right", padx=(2, 6), pady=6)

        full_btn = ctk.CTkButton(
            header,
            text="⛶ Full",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=50,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_MAIN,
            corner_radius=6,
            command=self.controller.restore_full_gui
        )
        full_btn.pack(side="right", padx=3, pady=6)

        screen_btn = ctk.CTkButton(
            header,
            text="📸 Screen",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=65,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color=ACCENT,
            corner_radius=6,
            command=self._on_screen_click
        )
        screen_btn.pack(side="right", padx=2, pady=6)

        code_btn = ctk.CTkButton(
            header,
            text="💻 Code",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=58,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color="#64b5f6",
            corner_radius=6,
            command=lambda: self.controller.execute_command("inspect my code on screen and find bugs or errors", from_voice=False)
        )
        code_btn.pack(side="right", padx=2, pady=6)

        files_btn = ctk.CTkButton(
            header,
            text="📂 Files",
            font=ctk.CTkFont(family="Consolas", size=10),
            width=55,
            height=26,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color=TEXT_MAIN,
            corner_radius=6,
            command=lambda: self.controller.execute_command("list files in documents", from_voice=False)
        )
        files_btn.pack(side="right", padx=2, pady=6)

        # ── Chat Area ─────────────────────────────────────────────
        self.chat_display = ctk.CTkTextbox(
            self.container,
            fg_color=HUD_PANEL,
            text_color=TEXT_MAIN,
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=10,
            border_width=1,
            border_color="#1f2233",
            wrap="word",
            state="disabled",
            cursor="arrow"
        )
        self.chat_display.pack(fill="both", expand=True, padx=8, pady=4)

        # Tags
        self.chat_display.tag_config("user_tag", foreground="#64b5f6")
        self.chat_display.tag_config("jarvis_tag", foreground=ACCENT)
        self.chat_display.tag_config("time_tag", foreground=TEXT_MUTED)
        self.chat_display.tag_config("vision_tag", foreground=SUCCESS_COLOR)

        # ── Input Bar ─────────────────────────────────────────────
        input_frame = ctk.CTkFrame(self.container, fg_color="transparent", height=48)
        input_frame.pack(fill="x", padx=8, pady=(4, 8))

        self.input_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="Ask Jarvis or ask about screen...",
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color=HUD_INPUT,
            text_color=TEXT_MAIN,
            border_color=ACCENT_DIM,
            corner_radius=10,
            height=36
        )
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.input_entry.bind("<Return>", lambda e: self._on_send())

        self.mic_btn = ctk.CTkButton(
            input_frame,
            text="🎤",
            font=ctk.CTkFont(size=14),
            width=40,
            height=36,
            fg_color=HUD_INPUT,
            hover_color=ACCENT_DIM,
            text_color="white",
            corner_radius=10,
            command=self._on_mic_click
        )
        self.mic_btn.pack(side="left", padx=(0, 6))

        send_btn = ctk.CTkButton(
            input_frame,
            text="➤",
            font=ctk.CTkFont(size=13, weight="bold"),
            width=40,
            height=36,
            fg_color=ACCENT,
            hover_color=ACCENT_GLOW,
            text_color="#000",
            corner_radius=10,
            command=self._on_send
        )
        send_btn.pack(side="right")

    def _start_drag(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_drag(self, event):
        x = self.winfo_x() + (event.x - self._drag_x)
        y = self.winfo_y() + (event.y - self._drag_y)
        self.geometry(f"+{x}+{y}")

    def show_hud(self):
        """Position HUD smartly next to the floating symbol and show it."""
        sym_x = self.parent_widget.x
        sym_y = self.parent_widget.y
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()

        # Calculate best position (prefer right of symbol, else left)
        if sym_x + 75 + self.width < screen_w - 20:
            target_x = sym_x + 75
        else:
            target_x = sym_x - self.width - 15

        # Align vertically
        target_y = min(max(20, sym_y - 20), screen_h - self.height - 40)

        self.geometry(f"{self.width}x{self.height}+{target_x}+{target_y}")
        self.deiconify()
        self.lift()
        self.input_entry.focus_set()

    def hide_hud(self):
        self.withdraw()

    def toggle_hud(self):
        if self.winfo_viewable():
            self.hide_hud()
        else:
            self.show_hud()

    def _on_send(self):
        text = self.input_entry.get().strip()
        if text:
            self.input_entry.delete(0, "end")
            self.controller.execute_command(text, from_voice=False)

    def _on_mic_click(self):
        self.controller.trigger_mic_from_hud()

    def _on_screen_click(self):
        # Temporarily hide HUD for 150ms so screenshot sees unobstructed app/browser
        self.withdraw()
        self.after(160, self._capture_screen_action)

    def _capture_screen_action(self):
        self.controller.execute_command("what's on my screen", from_voice=False)
        self.after(200, self.show_hud)

    def add_message(self, sender: str, text: str):
        timestamp = datetime.datetime.now().strftime("%H:%M")
        self.chat_display.configure(state="normal")
        self.chat_display.insert("end", f"\n [{timestamp}] ", "time_tag")
        if sender.lower() == "you":
            self.chat_display.insert("end", "You: ", "user_tag")
        else:
            self.chat_display.insert("end", "JARVIS: ", "jarvis_tag")
        self.chat_display.insert("end", f"{text}\n")
        self.chat_display.configure(state="disabled")
        self.chat_display.see("end")


class JarvisFloatingSymbol:
    """
    Transparent, draggable glowing Jarvis symbol (Arc Reactor / Orb).
    Uses native Windows -transparentcolor keying so the square window is 100% invisible.
    """

    def __init__(self, controller):
        self.controller = controller
        self.size = 72

        # Create borderless topmost window
        self.root = tk.Toplevel()
        self.root.title("Jarvis Floating Symbol")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)

        # Transparency keying
        self.root.config(bg=TRANSPARENT_KEY)
        try:
            self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
        except Exception:
            pass

        # Position near top-right of screen by default
        screen_w = self.root.winfo_screenwidth()
        self.x = screen_w - 110
        self.y = 120
        self.root.geometry(f"{self.size}x{self.size}+{self.x}+{self.y}")

        # Canvas for animated glowing symbol
        self.canvas = tk.Canvas(
            self.root,
            width=self.size,
            height=self.size,
            bg=TRANSPARENT_KEY,
            highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

        # State & Animation
        self.angle = 0
        self.pulse = 0
        self.state = "idle"  # "idle", "listening", "speaking"

        # Drag & Click detection
        self._mouse_press_x = 0
        self._mouse_press_y = 0
        self._drag_distance = 0

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", self._on_right_click)

        # Floating Hover Chat HUD
        self.hud = JarvisHoverHUD(self, controller)

        # Start render loop
        self._animate()

    def _on_press(self, event):
        self._mouse_press_x = event.x
        self._mouse_press_y = event.y
        self._drag_distance = 0

    def _on_drag(self, event):
        dx = event.x - self._mouse_press_x
        dy = event.y - self._mouse_press_y
        self._drag_distance += abs(dx) + abs(dy)

        self.x += dx
        self.y += dy
        self.root.geometry(f"{self.size}x{self.size}+{self.x}+{self.y}")

    def _on_release(self, event):
        # If total drag distance is less than 6px, treat as single click!
        if self._drag_distance < 6:
            self._on_single_click()

    def _on_single_click(self):
        """Single click toggles the floating hover chat HUD."""
        self.hud.toggle_hud()

    def _on_right_click(self, event):
        """Right click acts as instant direct voice activation."""
        self.controller.trigger_mic_from_hud()

    def set_state(self, state: str):
        """Update animation state ('idle', 'listening', 'speaking')."""
        self.state = state

    def _animate(self):
        self.canvas.delete("all")
        cx, cy = self.size // 2, self.size // 2
        self.angle = (self.angle + 2.5) % 360
        self.pulse = (self.pulse + 0.08) % (2 * math.pi)

        # State color selection
        if self.state == "listening":
            glow_color = ERROR_COLOR
            core_color = "#ff1744"
            pulse_amp = 4.5
        elif self.state == "speaking":
            glow_color = SUCCESS_COLOR
            core_color = "#00e676"
            pulse_amp = 3.5
        else:
            glow_color = ACCENT
            core_color = ACCENT_GLOW
            pulse_amp = 2.0

        r_base = 28 + pulse_amp * math.sin(self.pulse)

        # Outer glowing ring
        self.canvas.create_oval(
            cx - r_base, cy - r_base, cx + r_base, cy + r_base,
            outline=glow_color, width=2.0
        )

        # Middle segmented ring
        r_mid = r_base - 7
        if r_mid > 0:
            self.canvas.create_oval(
                cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid,
                outline=ACCENT_DIM, width=1.5
            )

        # Rotating orbital dots (Arc Reactor style)
        for i in range(3):
            theta = self.angle + i * 120
            dot_r = r_base - 3.5
            px = cx + dot_r * math.cos(math.radians(theta))
            py = cy + dot_r * math.sin(math.radians(theta))
            self.canvas.create_oval(
                px - 2.5, py - 2.5, px + 2.5, py + 2.5,
                fill=glow_color, outline=""
            )

        # Core reactor
        r_core = 11 + math.sin(self.pulse * 2) * 1.5
        self.canvas.create_oval(
            cx - r_core, cy - r_core, cx + r_core, cy + r_core,
            fill=core_color, outline=""
        )

        # Subtle inner center
        self.canvas.create_oval(
            cx - 4, cy - 4, cx + 4, cy + 4,
            fill="#ffffff", outline=""
        )

        self.root.after(40, self._animate)

    def show(self):
        self.root.deiconify()
        self.root.lift()

    def hide(self):
        self.hud.hide_hud()
        self.root.withdraw()

    def destroy(self):
        self.hud.destroy()
        self.root.destroy()
