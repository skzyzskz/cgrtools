"""Tool 1: CGR Iyzico Dorker — generate dorks or search+check them.

Features:
- Pause/Resume: Pause the task and continue from where it left off
- Separate thread controls for Dorking and Token phases
- Separate proxy toggles for Dorking and Token phases
- Real-time thread sync: Changes apply immediately to new batches
- Batched UI updates via queue to prevent UI freezing
"""
import os, sys, random, gc, queue as _queue_mod, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import customtkinter as ctk

_BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _BASE not in sys.path: sys.path.insert(0, _BASE)

from app.utils import (RED, RED_HOVER, BG_DARK, BG_CARD, BORDER, FG_WHITE, FG_DIM, FG_GREEN,
                        FONT, FONT_SMALL, FONT_MONO, FONT_TITLE, FONT_SECTION,
                        make_red_button, make_button, make_entry, make_label, make_card, make_results_box,
                        TaskController, ProxyToggle, load_file_dialog)
from app import mongo_logger as mlog


class DorkerTool(ctk.CTkFrame):
    def __init__(self, master, log_panel):
        super().__init__(master, fg_color='#0d0d0d')
        self.log = log_panel
        self._controller = TaskController()
        self._controller.set_callbacks(
            on_done=self._on_task_done,
            on_state_change=self._on_state_change
        )
        
        # Separate thread counts for different phases
        self._dork_threads = 10
        self._token_threads = 8

        make_label(self, text="🔍  Iyzico Dorker", font=FONT_TITLE).pack(anchor='w', pady=(0, 12))

        # mode selector
        self.mode_var = ctk.StringVar(value="Dork Normally")
        self.mode_seg = ctk.CTkSegmentedButton(self, values=["Dork Normally", "Dork + Check"],
                                                variable=self.mode_var, font=FONT,
                                                fg_color='#1a1a1a', selected_color=RED,
                                                selected_hover_color=RED_HOVER,
                                                unselected_color='#1a1a1a',
                                                unselected_hover_color='#252525',
                                                corner_radius=8,
                                                command=self._on_mode_change)
        self.mode_seg.pack(fill='x', pady=(0, 10))

        # --- shared settings (visible in both modes) ---
        shared_row = ctk.CTkFrame(self, fg_color='transparent')
        shared_row.pack(fill='x', pady=(0, 6))
        make_label(shared_row, text="Dork Count:").pack(side='left', padx=(0, 5))
        self.dork_count_entry = make_entry(shared_row, placeholder="0 = all", width=60)
        self.dork_count_entry.insert(0, "0")
        self.dork_count_entry.pack(side='left', padx=(0, 10))
        make_label(shared_row, text="(0 = all)", font=FONT_SMALL, text_color=FG_DIM).pack(side='left')

        # --- "Dork + Check" frame (hidden by default) ---
        self._check_frame = ctk.CTkFrame(self, fg_color='transparent')

        # File row
        file_row = ctk.CTkFrame(self._check_frame, fg_color='transparent')
        file_row.pack(fill='x', pady=(0, 6))
        self.file_btn = make_button(file_row, "Load Dorks .txt", command=self._load_dork_file, width=140)
        self.file_btn.pack(side='left', padx=(0, 8))
        self.file_lbl = ctk.CTkLabel(file_row, text="No file (will use generated dorks)", font=FONT_SMALL, text_color=FG_DIM)
        self.file_lbl.pack(side='left')

        # ===== DORK SETTINGS ROW =====
        dork_settings_row = ctk.CTkFrame(self._check_frame, fg_color='transparent')
        dork_settings_row.pack(fill='x', pady=(0, 4))
        
        make_label(dork_settings_row, text="Dork:", font=FONT_SMALL, text_color="#ff6b6b").pack(side='left', padx=(0, 5))
        
        make_label(dork_settings_row, text="Threads:").pack(side='left', padx=(0, 3))
        self.dork_thread_slider = ctk.CTkSlider(dork_settings_row, from_=1, to=30, number_of_steps=29, width=100,
                                                 progress_color=RED, fg_color='#1a1a1a')
        self.dork_thread_slider.set(10)
        self.dork_thread_slider.pack(side='left', padx=(0, 3))
        self.dork_thread_lbl = ctk.CTkLabel(dork_settings_row, text="10", font=FONT_SMALL, text_color=FG_DIM, width=25)
        self.dork_thread_lbl.pack(side='left', padx=(0, 10))
        self.dork_thread_slider.configure(command=self._on_dork_thread_change)

        self.dork_proxy_toggle = ProxyToggle(dork_settings_row)
        self.dork_proxy_toggle.pack(side='left', padx=(5, 0))

        make_label(dork_settings_row, text="Res/Dork:").pack(side='left', padx=(15, 5))
        self.rpd_entry = make_entry(dork_settings_row, placeholder="30", width=50)
        self.rpd_entry.insert(0, "30")
        self.rpd_entry.pack(side='left')

        # ===== TOKEN SETTINGS ROW =====
        token_settings_row = ctk.CTkFrame(self._check_frame, fg_color='transparent')
        token_settings_row.pack(fill='x', pady=(4, 6))
        
        make_label(token_settings_row, text="Token:", font=FONT_SMALL, text_color="#4ecdc4").pack(side='left', padx=(0, 5))
        
        make_label(token_settings_row, text="Threads:").pack(side='left', padx=(0, 3))
        self.token_thread_slider = ctk.CTkSlider(token_settings_row, from_=1, to=15, number_of_steps=14, width=100,
                                                  progress_color="#4ecdc4", fg_color='#1a1a1a')
        self.token_thread_slider.set(8)
        self.token_thread_slider.pack(side='left', padx=(0, 3))
        self.token_thread_lbl = ctk.CTkLabel(token_settings_row, text="8", font=FONT_SMALL, text_color=FG_DIM, width=25)
        self.token_thread_lbl.pack(side='left', padx=(0, 10))
        self.token_thread_slider.configure(command=self._on_token_thread_change)

        self.token_proxy_toggle = ProxyToggle(token_settings_row)
        self.token_proxy_toggle.pack(side='left', padx=(5, 0))
        # Token proxy OFF by default
        if hasattr(self.token_proxy_toggle, '_var'):
            self.token_proxy_toggle._var.set(False)

        # --- buttons ---
        btn_row = ctk.CTkFrame(self, fg_color='transparent')
        btn_row.pack(fill='x', pady=(0, 8))
        
        self.start_btn = make_red_button(btn_row, "Start", command=self._start)
        self.start_btn.pack(side='left', padx=(0, 10))
        
        self.pause_btn = make_button(btn_row, "Pause", command=self._pause, width=90)
        self.pause_btn.configure(state='disabled')
        self.pause_btn.pack(side='left', padx=(0, 10))
        
        self.stop_btn = make_button(btn_row, "Stop", command=self._stop, width=90)
        self.stop_btn.configure(state='disabled')
        self.stop_btn.pack(side='left')
        
        # Status indicator
        self.status_lbl = ctk.CTkLabel(btn_row, text="● Idle", font=FONT_SMALL, text_color=FG_DIM)
        self.status_lbl.pack(side='left', padx=(15, 0))

        # progress
        self.progress = ctk.CTkProgressBar(self, progress_color=RED, fg_color='#1a1a1a',
                                            corner_radius=4, height=6)
        self.progress.set(0)
        self.progress.pack(fill='x', pady=(4, 4))
        self.counter_lbl = make_label(self, text="Ready", font=FONT_SMALL, text_color=FG_DIM)
        self.counter_lbl.pack(anchor='w')

        # results
        self.results = make_results_box(self)
        self.results.pack(fill='both', expand=True, pady=(6, 0))

        self._dork_file_lines = []
        self._ui_queue = _queue_mod.Queue()
        self._polling = False
        self._on_mode_change(self.mode_var.get())

    def _on_mode_change(self, mode):
        if mode == "Dork + Check":
            self._check_frame.pack(fill='x', pady=(0, 6), after=self.mode_seg)
        else:
            self._check_frame.pack_forget()

    def _on_dork_thread_change(self, value):
        """Called when dork thread slider changes."""
        threads = int(value)
        self.dork_thread_lbl.configure(text=str(threads))
        self._dork_threads = threads
        # Update controller if in dorking phase
        if hasattr(self, '_current_phase') and self._current_phase == 'dork':
            self._controller.threads = threads

    def _on_token_thread_change(self, value):
        """Called when token thread slider changes."""
        threads = int(value)
        self.token_thread_lbl.configure(text=str(threads))
        self._token_threads = threads
        # Update controller if in token phase
        if hasattr(self, '_current_phase') and self._current_phase == 'token':
            self._controller.threads = threads

    def _load_dork_file(self):
        lines = load_file_dialog("Select dorks .txt")
        if lines:
            self._dork_file_lines = lines
            self.file_lbl.configure(text=f"{len(lines)} dorks loaded")
            self.log.log(f"Loaded {len(lines)} dorks from file")

    def _write(self, text):
        """Thread-safe: just push to queue. Persistent timer drains it."""
        self._ui_queue.put(('write', text))

    def _update_counter(self, text):
        self._ui_queue.put(('counter', text))

    def _update_progress(self, val):
        self._ui_queue.put(('progress', val))

    def _start_poll_timer(self):
        self._polling = True
        try: self.after(100, self._poll_ui)
        except: self._polling = False

    def _stop_poll_timer(self):
        self._polling = False

    def _apply_state(self, state):
        """Apply status + button changes. Only called from main thread via _poll_ui."""
        status_map = {
            TaskController.STATE_IDLE: ("● Idle", FG_DIM),
            TaskController.STATE_RUNNING: ("● Running", FG_GREEN),
            TaskController.STATE_PAUSED: ("● Paused", "#eab308"),
            TaskController.STATE_STOPPING: ("● Stopping...", "#ef4444"),
        }
        text, color = status_map.get(state, ("● Unknown", FG_DIM))
        try: self.status_lbl.configure(text=text, text_color=color)
        except: pass
        try:
            if state == TaskController.STATE_IDLE:
                self.start_btn.configure(state='normal', text="Start")
                self.pause_btn.configure(state='disabled', text="Pause")
                self.stop_btn.configure(state='disabled')
                self.mode_seg.configure(state='normal')
                self.file_btn.configure(state='normal')
            elif state == TaskController.STATE_RUNNING:
                self.start_btn.configure(state='disabled')
                self.pause_btn.configure(state='normal', text="Pause")
                self.stop_btn.configure(state='normal')
                self.mode_seg.configure(state='disabled')
                self.file_btn.configure(state='disabled')
            elif state == TaskController.STATE_PAUSED:
                self.start_btn.configure(state='disabled')
                self.pause_btn.configure(state='normal', text="Resume")
                self.stop_btn.configure(state='normal')
                self.mode_seg.configure(state='disabled')
                self.file_btn.configure(state='disabled')
            elif state == TaskController.STATE_STOPPING:
                self.start_btn.configure(state='disabled')
                self.pause_btn.configure(state='disabled')
                self.stop_btn.configure(state='disabled')
                self.mode_seg.configure(state='disabled')
                self.file_btn.configure(state='disabled')
        except: pass

    _poll_cycle = 0

    def _poll_ui(self):
        """Main thread timer. Minimal widget work per cycle to prevent lag."""
        if not self._polling:
            return
        self._poll_cycle += 1

        lines = []
        last_counter = None
        last_progress = None
        last_state = None
        try:
            for _ in range(10):
                typ, data = self._ui_queue.get_nowait()
                if typ == 'write':
                    lines.append(data)
                elif typ == 'counter':
                    last_counter = data
                elif typ == 'progress':
                    last_progress = data
                elif typ == 'state':
                    last_state = data
                elif typ == 'log':
                    self.log.log(data)
        except _queue_mod.Empty:
            pass

        if lines:
            try:
                self.results.configure(state='normal')
                self.results.insert('end', '\n'.join(lines) + '\n')
                if self._poll_cycle % 4 == 0:
                    self.results.see('end')
                self.results.configure(state='disabled')
            except: pass
        if last_counter is not None:
            try: self.counter_lbl.configure(text=last_counter)
            except: pass
        if last_progress is not None:
            try: self.progress.set(min(last_progress, 1.0))
            except: pass
        if last_state is not None:
            self._apply_state(last_state)

        try: self.after(1000, self._poll_ui)
        except: self._polling = False

    def _on_state_change(self, state):
        """Called from worker thread. Routes through queue -- no self.after() from workers."""
        self._ui_queue.put(('state', state))

    def _on_task_done(self):
        """Called from worker thread when task completes."""
        self._current_phase = None
        self._polling = False

    def _start(self):
        if not self._controller.is_idle:
            return
        
        self.log.clear()
        mode = self.mode_var.get()
        self.progress.set(0)
        self._current_phase = None
        
        # Clear results
        self.results.configure(state='normal')
        self.results.delete('1.0', 'end')
        self.results.configure(state='disabled')

        dork_count = int(self.dork_count_entry.get() or '0')
        
        # Get thread counts
        self._dork_threads = int(self.dork_thread_slider.get())
        self._token_threads = int(self.token_thread_slider.get())

        self._start_poll_timer()

        if mode == "Dork Normally":
            self._controller.threads = self._dork_threads
            self._controller.start(self._run_generate, dork_count=dork_count)
        else:
            rpd = int(self.rpd_entry.get() or '30')
            use_dork_proxy = self.dork_proxy_toggle.is_on()
            use_token_proxy = self.token_proxy_toggle.is_on()
            self._controller.start(
                self._run_check,
                rpd=rpd,
                use_dork_proxy=use_dork_proxy,
                use_token_proxy=use_token_proxy,
                dork_count=dork_count
            )

    def _pause(self):
        """Toggle pause/resume."""
        if self._controller.is_running:
            self._controller.pause()
            self._write("\n⏸️ Paused - Click Resume to continue")
        elif self._controller.is_paused:
            self._controller.resume()
            self._write("▶️ Resumed\n")

    def _stop(self):
        self._controller.stop()
        self._update_counter("Stopping...")

    def _build_dorks(self):
        """Generate all dork query strings."""
        try:
            sys.path.insert(0, _BASE)
            from _mass_dork import build_dorks
            raw = build_dorks()
            random.shuffle(raw)
            return raw
        except Exception:
            pass

        try:
            from dorker import DORK_GROUPS
        except ImportError:
            from cgrautoiyzi.dorker import DORK_GROUPS
        all_d = []
        for group_dorks in DORK_GROUPS.values():
            all_d.extend([(d, 30) for d in group_dorks])
        random.shuffle(all_d)
        return all_d

    def _generate_dorks(self, count):
        """Universal dork generator."""
        keywords = [
            'kozmetik', 'parfüm', 'giyim', 'ayakkabı', 'çanta', 'saat', 'takı',
            'bijuteri', 'gözlük', 'kemer', 'cüzdan', 'deri', 'pijama',
            'elbise', 'mont', 'ceket', 'pantolon', 'tişört', 'şal',
            'elektronik', 'telefon', 'tablet', 'bilgisayar', 'laptop', 'kulaklık',
            'kamera', 'hoparlör', 'powerbank', 'drone', 'yazıcı',
            'ev', 'mobilya', 'dekorasyon', 'mutfak', 'banyo', 'yatak', 'halı',
            'perde', 'avize', 'masa', 'sandalye', 'koltuk',
            'kahve', 'çay', 'baharat', 'gıda', 'organik', 'bal', 'zeytinyağı',
            'çikolata', 'kuruyemiş', 'protein',
            'oyuncak', 'bebek', 'çocuk', 'mama',
            'vitamin', 'medikal', 'makyaj', 'cilt bakım',
            'spor', 'fitness', 'bisiklet', 'kamp', 'yoga',
            'kedi', 'köpek', 'pet', 'akvaryum',
            'bahçe', 'tohum', 'çiçek', 'fide',
            'oto', 'motosiklet', 'yedek parça', 'aksesuar', 'lastik',
            'müzik', 'gitar', 'hobi', 'puzzle',
            'kırtasiye', 'kalem', 'ofis',
            'hırdavat', 'boya', 'inşaat', 'ambalaj',
            'altın', 'gümüş', 'pırlanta', 'kuyumcu',
            'tekstil', 'kumaş', 'iplik', 'havlu',
            'düğün', 'davetiye', 'hediye', 'hediyelik',
            'klima', 'süpürge', 'buzdolabı',
            'deterjan', 'temizlik',
            'kitap', 'roman', 'eğitim',
        ]

        templates = [
            '"iyzico" "sepete ekle" {kw} site:.com.tr',
            '"iyzico" "{kw}" site:.com.tr',
            '"sepete ekle" "iyzico" {kw} site:.com.tr',
            '"iyzico" "{kw}" "TL" site:.com.tr',
            '"iyzico" "{kw}" "stokta" site:.com.tr',
            '"iyzico" "{kw}" "kargo" site:.com.tr',
            '"iyzico ile öde" {kw} site:.com.tr',
            '"iyzico" "sepete ekle" {kw} site:.com',
            '"iyzipay" "{kw}" site:.com.tr',
            '"iyzico" {kw} "fiyat" site:.com.tr',
        ]

        seen = set()
        dorks = []

        def _add(q):
            q = q.strip()
            if q not in seen:
                seen.add(q)
                dorks.append(q)

        for f in [
            '"iyzico" "sepete ekle" site:.com.tr',
            '"iyzico ile öde" site:.com.tr',
            '"iyzico" "stokta" "sepete ekle" site:.com.tr',
            '"iyzico" inurl:checkout site:.com.tr',
            '"iyzico" inurl:odeme site:.com.tr',
            '"iyzico" inurl:sepet site:.com.tr',
        ]:
            _add(f)

        random.shuffle(keywords)
        for kw in keywords:
            for tmpl in templates:
                _add(tmpl.replace('{kw}', kw))
                if len(dorks) >= count:
                    break
            if len(dorks) >= count:
                break

        random.shuffle(dorks)
        return dorks[:count]

    # ---- MODE 1: Dork Normally ----
    def _run_generate(self, controller, dork_count=0):
        if dork_count > 0:
            dorks_raw = self._generate_dorks(dork_count)
            dorks = [(q, 30) for q in dorks_raw]
        else:
            dorks = self._build_dorks()
        total = len(dorks)
        self._update_counter(f"Generating {total} dorks...")
        self._ui_queue.put(('log', f"Generating {total} dork queries..."))

        outpath = os.path.join(_BASE, 'cgrdorknormal.txt')
        with open(outpath, 'w', encoding='utf-8') as f:
            for i, (query, num) in enumerate(dorks):
                if controller.should_stop():
                    break
                if not controller.wait_if_paused():
                    break
                f.write(query + '\n')
                self._write(query)
                if (i + 1) % 50 == 0:
                    self._update_progress((i + 1) / total)
                    self._update_counter(f"Generated [{i+1}/{total}]")

        self._update_progress(1.0)
        self._write(f"\nSaved {total} dorks to cgrdorknormal.txt")
        self._update_counter(f"Done. {total} dorks saved to cgrdorknormal.txt")
        self._ui_queue.put(('log', f"Done. {total} dorks saved to cgrdorknormal.txt"))

    # ---- MODE 2: Dork + Check ----
    def _run_check(self, controller, rpd, use_dork_proxy, use_token_proxy, dork_count=0):
        import time as _time
        from app.settings import get_proxy_formatted, get_proxy_dict

        try:
            from dorker import dorking, verify_iyzico, load_existing, save_sites
        except ImportError:
            sys.path.insert(0, _BASE)
            from dorker import dorking, verify_iyzico, load_existing, save_sites

        # Proxy settings
        dork_proxy_str = get_proxy_formatted() if use_dork_proxy else ''
        dork_proxy_dict = get_proxy_dict() if use_dork_proxy else {}
        token_proxy_str = get_proxy_formatted() if use_token_proxy else ''
        token_proxy_dict = get_proxy_dict() if use_token_proxy else {}

        if dork_proxy_str:
            try:
                import dorker as _dm
                _dm.PROXY = dork_proxy_str
                _dm.PROXIES = dork_proxy_dict
            except Exception:
                pass

        # Get dork list
        if self._dork_file_lines:
            all_dorks = [(line, rpd) for line in self._dork_file_lines]
            self._write(f"Using {len(all_dorks)} dorks from file")
        else:
            all_dorks = self._build_dorks()
            self._write(f"Using {len(all_dorks)} generated dorks")
        
        if dork_count > 0:
            all_dorks = all_dorks[:dork_count]

        existing = load_existing()
        total_dorks = len(all_dorks)
        found = set()
        
        dork_proxy_status = "ON" if use_dork_proxy else "OFF"
        token_proxy_status = "ON" if use_token_proxy else "OFF"
        self._write(f"Starting... {total_dorks} dorks | {len(existing)} existing")
        self._write(f"Dork: {self._dork_threads} threads, Proxy {dork_proxy_status}")
        self._write(f"Token: {self._token_threads} threads, Proxy {token_proxy_status}\n")

        # MongoDB session logging
        session_id = mlog.log_session_start("dork_check", {
            "total_dorks": total_dorks,
            "existing_sites": len(existing),
            "dork_threads": self._dork_threads,
            "token_threads": self._token_threads,
            "dork_proxy": use_dork_proxy,
            "token_proxy": use_token_proxy
        })

        # ========== SINGLE PIPELINE: Dork -> Verify -> Token -> 3DS -> API ==========
        import queue as _queue

        try:
            from iyzico import get_token, check_3ds
        except ImportError:
            from cgrautoiyzi.iyzico import get_token, check_3ds
        from app.database import add_api

        try:
            import iyzico as _im
            if use_token_proxy:
                _im.proxy = token_proxy_str
                _im.proxies = token_proxy_dict
            else:
                _im.proxy = None
                _im.proxies = {}
        except Exception: pass

        token_queue = _queue.Queue()
        verified = set()
        verified_list = []
        checked = []
        token_failed = []
        apis_created = [0]
        consumer_done = [False]
        verify_lock = threading.Lock()

        # --- DORK PHASE (producer) ---
        self._current_phase = 'dork'
        controller.threads = self._dork_threads

        def dork_worker(item):
            q, n = item
            target = (n if isinstance(n, int) else rpd) * 2
            return dorking(q, max(target, 50), dork_proxy_str)

        queued_domains = set()

        # --- VERIFY: runs in parallel per-dork-batch, feeds token_queue ---
        from concurrent.futures import ThreadPoolExecutor as _TPE
        verify_pool = _TPE(max_workers=10)
        verify_futures = []

        def _verify_one(domain):
            if controller.should_stop(): return
            try:
                result = verify_iyzico(domain)
                if isinstance(result, tuple):
                    has_iyzico, platform = result
                else:
                    has_iyzico, platform = result, None
            except Exception:
                has_iyzico, platform = False, None

            mlog.log_site_verified(domain, has_iyzico, platform)

            if not has_iyzico:
                return

            if platform not in ('woocommerce', 'woo', 'opencart'):
                self._write(f"  skip-platform: {domain} [{platform}]")
                return

            with verify_lock:
                verified.add(domain)
                verified_list.append((domain, platform))
            platform_str = f" [{platform}]" if platform and platform != 'unknown' else ""
            self._write(f"  VERIFIED: {domain}{platform_str}")
            token_queue.put((domain, platform))

        def on_dork_result(item, result, idx, total):
            q, _ = item
            if result:
                new = result - existing
                found.update(new)
                existing.update(new)
                if new:
                    self._write(f"  [{idx}/{total}] +{len(new):3d} = {len(found):5d} | {q[:60]}")
                    mlog.log_dork_result(q, list(result), list(new), session_id)
                    mlog.log_sites_batch(list(new), source="dork")
                    for d in new:
                        if d not in queued_domains:
                            queued_domains.add(d)
                            verify_futures.append(verify_pool.submit(_verify_one, d))

        def on_dork_progress(done_count, total):
            controller.threads = self._dork_threads
            prog = done_count / total * 0.5
            if done_count % 3 == 0 or done_count == total:
                self._update_progress(prog)
                self._update_counter(f"Dorking [{done_count}/{total}] found {len(found)} | verified {len(verified)} | APIs {apis_created[0]}")

        # --- TOKEN CONSUMER: get_token -> 3ds -> api (runs in parallel) ---
        def token_consumer():
            while True:
                try:
                    domain, platform = token_queue.get(timeout=2)
                except _queue.Empty:
                    if consumer_done[0]:
                        break
                    continue

                if controller.should_stop(): break

                fp = 'woo' if platform == 'woocommerce' else platform
                detected_platform = None
                try:
                    token, price_or_reason, detected_platform = get_token(f'https://{domain}', return_platform=True, force_platform=fp)
                except Exception:
                    token, price_or_reason, detected_platform = None, 'error', None

                if not token:
                    token_failed.append((domain, price_or_reason))
                    self._write(f"  no-token: {domain} ({price_or_reason})")
                    mlog.log_token_result(domain, None, status="fail", error=str(price_or_reason))
                    continue

                checked.append((domain, token))
                self._write(f"  TOKEN: {domain} -> {token[:30]}...")
                mlog.log_token_result(domain, token, status="success")

                try:
                    ds, inst_price = check_3ds(token)
                except Exception:
                    ds, inst_price = 'CHECK_FAILED', None

                is_non_3ds = 'CLOSED ALL' in ds
                api_platform = detected_platform or platform or 'unknown'

                if is_non_3ds:
                    price = inst_price or price_or_reason or ''
                    try: price = f'{float(price):.2f}'
                    except: price = str(price) if price else ''
                    add_api(domain, token, price=price, three_ds='NON-3DS', platform=api_platform)
                    apis_created[0] += 1
                    self._write(f"  API CREATED: {domain} (NON-3DS, {price}TL) [{api_platform}]")
                    self._ui_queue.put(('log', f"API: {domain} (NON-3DS) [{api_platform}]"))
                else:
                    tag = 'NON-3DS' if 'CLOSED' in ds else '3DS'
                    self._write(f"  3DS: {domain} -> {tag} [{api_platform}]")

        # Start token consumer threads (capped)
        consumer_threads = min(self._token_threads, 8)
        consumer_pool = _TPE(max_workers=consumer_threads)
        consumer_futs = [consumer_pool.submit(token_consumer) for _ in range(consumer_threads)]

        # Run dork phase (this blocks until all dorks are processed)
        controller.process_batch(
            all_dorks,
            dork_worker,
            on_result=on_dork_result,
            on_progress=on_dork_progress
        )

        # Wait for all verification tasks to finish
        for f in verify_futures:
            try: f.result()
            except: pass
        verify_pool.shutdown(wait=True)

        # Signal token consumers that no more verified domains will come
        consumer_done[0] = True

        # Wait for all token consumers to finish
        for f in consumer_futs:
            f.result()
        consumer_pool.shutdown(wait=True)

        # Save token results
        outpath = os.path.join(_BASE, 'cgrdorkchecked.txt')
        with open(outpath, 'w') as f:
            for d, tok in checked:
                f.write(f'{d}\n')

        # Save ALL verified sites (including those where get_token failed)
        verified_path = os.path.join(_BASE, 'cgrdorkverified.txt')
        with open(verified_path, 'w') as f:
            for d, p in verified_list:
                f.write(f'{d} | {p or "unknown"}\n')

        save_sites(found)
        save_sites(verified)
        self._update_progress(1.0)
        self._write(f"\nDone. {len(verified)} verified | {len(checked)} tokens | {len(token_failed)} token-failed | {apis_created[0]} APIs")
        self._update_counter(f"Done. {apis_created[0]} APIs | {len(checked)} tokens | {len(verified)} verified")
        self._ui_queue.put(('log', f"Done. {apis_created[0]} APIs, {len(checked)} tokens, {len(verified)} verified, {len(token_failed)} token-failed."))

        mlog.log_session_end(session_id, {
            "total_dorks_processed": total_dorks,
            "total_domains_found": len(found),
            "verified_sites": len(verified),
            "tokens_extracted": len(checked),
            "token_failed": len(token_failed),
            "apis_created": apis_created[0],
            "token_rate": f"{len(checked)/max(len(verified),1)*100:.1f}%",
            "api_rate": f"{apis_created[0]/max(len(checked),1)*100:.1f}%"
        })

        gc.collect()
