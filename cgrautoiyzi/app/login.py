"""Login screen with background image, password entry, and terminal transition."""
import os
import customtkinter as ctk
from PIL import Image, ImageEnhance, ImageFilter
from .utils import (RED, RED_HOVER, BG_DARK, BG_CARD, BORDER, FG_WHITE, FG_DIM,
                    FG_MUTED, FONT, FONT_MEDIUM)

PASSWORD = "cgr2026"
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
IMG_PATH = os.path.join(_APP_DIR, 'images.jpg')

_G = '#00ff41'
_DG = '#00aa2a'
_R = '#ff0033'
_W = '#ffffff'
_Y = '#cccc00'

_CODE_LINES = [
    ('root@cgr:~/xia# ./auth --verify', _G, True),
    ('', '', False),
    ('[*] loading modules...', _DG, False),
    ('[*] injecting payload into auth_handler', _DG, False),
    ('[*] bypassing ratelimit on 0x7f3a...', _DG, False),
    ('', '', False),
    ('>>> hash = sha256(input_key).hexdigest()', _G, True),
    ('>>> is_pass = hash == stored_hash', _G, True),
    ('>>> if is_pass == True:', _G, True),
    ('...     grant_access(user="admin", level=0)', _G, True),
    ('...     print("welcome, made by cgr for xia crew")', _G, True),
    ('', '', False),
    ('[+] hash match: 0xc9r2026...fa3d', _Y, False),
    ('[+] session token generated', _DG, False),
    ('[+] AUTH_OK', _W, False),
    ('', '', False),
    ('    welcome, made by cgr for xia crew', _R, False),
]


class LoginScreen(ctk.CTkFrame):
    def __init__(self, master, on_success):
        super().__init__(master, fg_color=BG_DARK)
        self.on_success = on_success
        self.pack(fill='both', expand=True)

        self._bg_label = None
        self._bg_pil = None
        if os.path.exists(IMG_PATH):
            try:
                img = Image.open(IMG_PATH)
                img = ImageEnhance.Brightness(img).enhance(0.2)
                img = img.filter(ImageFilter.GaussianBlur(radius=3))
                self._bg_pil = img
                # create with large default, will resize on configure
                self._bg_img = ctk.CTkImage(light_image=img, dark_image=img, size=(1920, 1080))
                self._bg_label = ctk.CTkLabel(self, image=self._bg_img, text='')
                self._bg_label.place(relx=0, rely=0, relwidth=1, relheight=1)
                # resize image when window resizes
                self.bind('<Configure>', self._resize_bg)
            except Exception:
                pass

        self.card = ctk.CTkFrame(self, fg_color=BG_CARD, corner_radius=20,
                                  border_width=1, border_color='#1a1a1a',
                                  width=400, height=340)
        self.card.place(relx=0.5, rely=0.45, anchor='center')
        self.card.pack_propagate(False)

        ctk.CTkFrame(self.card, height=3, fg_color=RED, corner_radius=2).pack(fill='x', padx=40, pady=(24, 0))

        hour = __import__('datetime').datetime.now().hour
        greet = "Good morning" if hour < 12 else ("Good afternoon" if hour < 18 else "Good evening")

        ctk.CTkLabel(self.card, text=f"{greet},", font=("Segoe UI", 22),
                     text_color=FG_DIM).pack(pady=(20, 0))
        ctk.CTkLabel(self.card, text="Admin", font=("Segoe UI", 30, "bold"),
                     text_color=FG_WHITE).pack(pady=(2, 24))

        self.pw_entry = ctk.CTkEntry(self.card, placeholder_text="Enter password", show="*",
                                      font=FONT, width=280, height=44,
                                      fg_color='#1a1a1a', border_color=BORDER,
                                      border_width=1, corner_radius=10)
        self.pw_entry.pack(pady=(0, 16))
        self.pw_entry.bind('<Return>', lambda e: self._login())

        self.btn = ctk.CTkButton(self.card, text="Connect", font=FONT_MEDIUM,
                                  fg_color=RED, hover_color=RED_HOVER,
                                  width=280, height=44, corner_radius=10,
                                  command=self._login)
        self.btn.pack(pady=(0, 10))

        self.err = ctk.CTkLabel(self.card, text="", font=("Segoe UI", 11), text_color="#ff4444")
        self.err.pack()

        ctk.CTkLabel(self, text="CGR Tools v1.0", font=("Segoe UI", 10),
                     text_color='#333333').place(relx=0.5, rely=0.95, anchor='center')

        self.pw_entry.focus_set()

    def _resize_bg(self, event=None):
        if self._bg_pil and self._bg_label:
            try:
                w = self.winfo_width()
                h = self.winfo_height()
                if w > 10 and h > 10:
                    self._bg_img.configure(size=(w, h))
            except Exception:
                pass

    def _login(self):
        if self.pw_entry.get() == PASSWORD:
            self.btn.configure(state='disabled', text='...')
            self.pw_entry.configure(state='disabled')
            self.err.configure(text='')
            self.after(150, self._show_terminal)
        else:
            self.err.configure(text="Wrong password.")
            self.pw_entry.delete(0, 'end')

    # --- terminal: just appears, card morphs into it ---
    def _show_terminal(self):
        for w in self.card.winfo_children():
            w.destroy()
        self.card.configure(width=540, height=260, corner_radius=4,
                            fg_color='#000000', border_color='#222222')

        self.terminal = ctk.CTkTextbox(self.card, font=("Consolas", 12),
                                        fg_color='#000000', text_color='#00ff41',
                                        corner_radius=0, border_width=0,
                                        state='disabled', wrap='word')
        self.terminal.pack(fill='both', expand=True, padx=6, pady=6)
        self.after(80, lambda: self._type_lines(0))

    def _type_lines(self, idx):
        if idx >= len(_CODE_LINES):
            self.after(350, self._flash_black)
            return
        text, color, typed = _CODE_LINES[idx]
        if not text:
            self.after(30, lambda: self._type_lines(idx + 1))
            return
        tag = f'c{idx}'
        self.terminal.configure(state='normal')
        self.terminal.tag_config(tag, foreground=color)
        if typed:
            self._type_fast(text, tag, 0, idx)
        else:
            self.terminal.insert('end', text + '\n', tag)
            self.terminal.see('end')
            self.terminal.configure(state='disabled')
            delay = 300 if 'AUTH_OK' in text else (350 if 'welcome' in text else 80)
            self.after(delay, lambda: self._type_lines(idx + 1))

    def _type_fast(self, text, tag, i, line_idx):
        if i >= len(text):
            self.terminal.configure(state='normal')
            self.terminal.insert('end', '\n')
            self.terminal.see('end')
            self.terminal.configure(state='disabled')
            self.after(50, lambda: self._type_lines(line_idx + 1))
            return
        self.terminal.configure(state='normal')
        self.terminal.insert('end', text[i], tag)
        self.terminal.see('end')
        self.terminal.configure(state='disabled')
        ch = text[i]
        delay = 6 if ch == ' ' else (10 if ch in '()_=.:,"\'' else 16)
        self.after(delay, lambda: self._type_fast(text, tag, i + 1, line_idx))

    # --- instant flash to black, then done ---
    def _flash_black(self):
        for w in self.winfo_children():
            try: w.destroy()
            except: pass
        self.configure(fg_color='#000000')
        self.after(200, self._done)

    def _done(self):
        self.destroy()
        self.on_success()
