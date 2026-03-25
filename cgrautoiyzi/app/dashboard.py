"""Main dashboard with sidebar, tool content area, and log panel."""
import os
import customtkinter as ctk
from PIL import Image
from .utils import (RED, RED_HOVER, RED_DARK, BG_DARK, BG_SIDEBAR, BG_CARD, BORDER,
                    FG_WHITE, FG_DIM, FG_MUTED, FONT, FONT_SMALL, FONT_TINY, FONT_MONO,
                    FONT_MONO_SMALL, LogPanel, LogRedirector)
import sys

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_IMG_PATH = os.path.join(_APP_DIR, 'images.jpg')

# sidebar tool icons
TOOL_ICONS = {
    "Dorker":          "🔍",
    "Auto-Iyzi":       "⚡",
    "Card Checker":    "💳",
    "Moneris Dorker":  "🍁",
    "Moneris Card":    "🔵",
    "Generator":       "🎲",
    "Settings":        "⚙️",
}


class SidebarButton(ctk.CTkFrame):
    """Sidebar nav button with icon, label, and status dot."""
    def __init__(self, master, text, icon="", command=None, **kw):
        super().__init__(master, fg_color='transparent', corner_radius=8,
                         height=44, cursor='hand2')
        self.pack_propagate(False)
        self._command = command
        self._active = False

        # icon
        self.icon_lbl = ctk.CTkLabel(self, text=icon, font=("Segoe UI", 16),
                                      text_color=FG_DIM, width=28)
        self.icon_lbl.pack(side='left', padx=(10, 4))

        # label
        self.text_lbl = ctk.CTkLabel(self, text=text, font=("Segoe UI", 13),
                                      text_color=FG_DIM, anchor='w')
        self.text_lbl.pack(side='left', fill='x', expand=True)

        # status dot (hidden by default)
        self.dot = ctk.CTkFrame(self, width=8, height=8, fg_color='transparent', corner_radius=4)
        self.dot.pack(side='right', padx=(0, 10))
        self.dot.pack_propagate(False)

        # click binding on all children
        for w in [self, self.icon_lbl, self.text_lbl, self.dot]:
            w.bind('<Button-1>', lambda e: self._on_click())
            w.bind('<Enter>', lambda e: self._on_enter())
            w.bind('<Leave>', lambda e: self._on_leave())

    def _on_click(self):
        if self._command:
            self._command()

    def _on_enter(self):
        if not self._active:
            self.configure(fg_color='#1a1a1a')

    def _on_leave(self):
        if not self._active:
            self.configure(fg_color='transparent')

    def set_active(self, active):
        self._active = active
        if active:
            self.configure(fg_color=RED_DARK)
            self.text_lbl.configure(text_color=FG_WHITE, font=("Segoe UI", 13, "bold"))
            self.icon_lbl.configure(text_color=FG_WHITE)
        else:
            self.configure(fg_color='transparent')
            self.text_lbl.configure(text_color=FG_DIM, font=("Segoe UI", 13))
            self.icon_lbl.configure(text_color=FG_DIM)

    def set_running(self, running):
        """Show/hide green dot."""
        self.dot.configure(fg_color='#22c55e' if running else 'transparent')


class Dashboard(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=BG_DARK)
        self.pack(fill='both', expand=True)
        self._tools = {}       # name -> class
        self._instances = {}   # name -> created widget (cached)
        self._buttons = {}
        self._active = None
        self._current_tool = None

        # --- Sidebar ---
        self.sidebar = ctk.CTkFrame(self, width=210, fg_color=BG_SIDEBAR,
                                     corner_radius=0, border_width=0)
        self.sidebar.pack(side='left', fill='y')
        self.sidebar.pack_propagate(False)

        # logo area
        logo_frame = ctk.CTkFrame(self.sidebar, fg_color='transparent')
        logo_frame.pack(fill='x', pady=(20, 0), padx=16)
        ctk.CTkLabel(logo_frame, text="CGR", font=("Segoe UI", 26, "bold"),
                     text_color=RED).pack(side='left')
        ctk.CTkLabel(logo_frame, text="Tools", font=("Segoe UI", 26),
                     text_color=FG_WHITE).pack(side='left', padx=(4, 0))

        ctk.CTkLabel(self.sidebar, text="v1.0", font=FONT_TINY,
                     text_color=FG_MUTED).pack(anchor='w', padx=18, pady=(2, 16))

        # separator
        ctk.CTkFrame(self.sidebar, height=1, fg_color=BORDER).pack(fill='x', padx=14, pady=(0, 12))

        # nav section label
        ctk.CTkLabel(self.sidebar, text="TOOLS", font=("Segoe UI", 10, "bold"),
                     text_color=FG_MUTED).pack(anchor='w', padx=18, pady=(0, 6))

        # nav buttons
        self._nav_frame = ctk.CTkFrame(self.sidebar, fg_color='transparent')
        self._nav_frame.pack(fill='x', padx=8)

        # bottom separator + spacer for settings
        self._nav_bottom = ctk.CTkFrame(self.sidebar, fg_color='transparent')
        self._nav_bottom.pack(side='bottom', fill='x', padx=8, pady=(0, 16))

        # sidebar right border
        ctk.CTkFrame(self, width=1, fg_color=BORDER, corner_radius=0).pack(side='left', fill='y')

        # --- Right side ---
        right = ctk.CTkFrame(self, fg_color=BG_DARK, corner_radius=0)
        right.pack(side='left', fill='both', expand=True)
        self._right = right

        # background image (full, clear, no blur)
        self._bg_label = None
        self._bg_pil = None
        if os.path.exists(_IMG_PATH):
            try:
                img = Image.open(_IMG_PATH)
                self._bg_pil = img
                self._bg_ctk = ctk.CTkImage(light_image=img, dark_image=img, size=(1920, 1080))
                self._bg_label = ctk.CTkLabel(right, image=self._bg_ctk, text='')
                self._bg_label.place(relx=0, rely=0, relwidth=1, relheight=1)
                right.bind('<Configure>', self._resize_bg)
            except Exception:
                pass

        # --- Log panel (pack at bottom first, with margins so image peeks through) ---
        log_wrapper = ctk.CTkFrame(right, fg_color='#080808', corner_radius=10,
                                    height=120, border_width=1, border_color='#1a1a1a')
        log_wrapper.pack(fill='x', side='bottom', padx=10, pady=(5, 10))
        log_wrapper.pack_propagate(False)
        self.log_panel = LogPanel(log_wrapper, height=120, font=FONT_MONO_SMALL,
                                   fg_color='#080808', border_width=0, corner_radius=8)
        self.log_panel.pack(fill='both', expand=True, padx=4, pady=4)

        # --- Content panel (fills remaining space, margins expose image) ---
        self.content = ctk.CTkFrame(right, fg_color='#0d0d0d', corner_radius=10,
                                     border_width=1, border_color='#1a1a1a')
        self.content.pack(fill='both', expand=True, padx=10, pady=(10, 5))

        # redirect stdout to log panel
        self._orig_stdout = sys.stdout
        sys.stdout = LogRedirector(self.log_panel)

    def register_tool(self, name, tool_class):
        icon = TOOL_ICONS.get(name, "📦")

        # settings goes to bottom
        if name == "Settings":
            ctk.CTkFrame(self._nav_bottom, height=1, fg_color=BORDER).pack(fill='x', padx=6, pady=(0, 8))
            btn = SidebarButton(self._nav_bottom, text=name, icon=icon,
                                command=lambda n=name: self.switch_tool(n))
            btn.pack(fill='x', pady=1)
        else:
            btn = SidebarButton(self._nav_frame, text=name, icon=icon,
                                command=lambda n=name: self.switch_tool(n))
            btn.pack(fill='x', pady=1)

        self._buttons[name] = btn
        self._tools[name] = tool_class

    def switch_tool(self, name):
        if self._active == name:
            return
        # deactivate old button
        if self._active and self._active in self._buttons:
            self._buttons[self._active].set_active(False)
        # hide current tool (don't destroy — keep cached)
        if self._active and self._active in self._instances:
            self._instances[self._active].pack_forget()
        # activate new
        self._active = name
        self._buttons[name].set_active(True)
        # create once, then just show/hide
        if name not in self._instances:
            try:
                tool = self._tools[name](self.content, self.log_panel)
                self._instances[name] = tool
            except Exception as e:
                import traceback; traceback.print_exc()
                return
        self._current_tool = self._instances[name]
        self._current_tool.pack(fill='both', expand=True, padx=12, pady=10)

    def _resize_bg(self, event=None):
        if self._bg_pil and self._bg_label:
            try:
                w = self._right.winfo_width()
                h = self._right.winfo_height()
                if w > 10 and h > 10:
                    self._bg_ctk.configure(size=(w, h))
            except Exception:
                pass

    def destroy(self):
        sys.stdout = self._orig_stdout
        super().destroy()
