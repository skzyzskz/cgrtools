"""Moneris Dorker Tool — mirrors Iyzico DorkerTool: TaskController, pipeline, pause/resume."""
import os, sys, random, gc, queue as _queue_mod, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import customtkinter as ctk

_BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _BASE not in sys.path: sys.path.insert(0, _BASE)

from app.utils import (RED, RED_HOVER, BG_DARK, BG_CARD, BORDER, FG_WHITE, FG_DIM, FG_GREEN,
                        FONT, FONT_SMALL, FONT_MONO, FONT_TITLE, FONT_SECTION,
                        make_red_button, make_button, make_entry, make_label, make_card, make_results_box,
                        TaskController, ProxyToggle, load_file_dialog)


class MonerisDorkerTool(ctk.CTkFrame):
    def __init__(self, master, log_panel):
        super().__init__(master, fg_color='#0d0d0d')
        self.log = log_panel
        self._controller = TaskController()
        self._controller.set_callbacks(
            on_done=self._on_task_done,
            on_state_change=self._on_state_change
        )

        self._dork_threads = 10
        self._verify_threads = 8

        make_label(self, text="🍁  Moneris Dorker", font=FONT_TITLE).pack(anchor='w', pady=(0, 12))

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

        shared_row = ctk.CTkFrame(self, fg_color='transparent')
        shared_row.pack(fill='x', pady=(0, 6))
        make_label(shared_row, text="Dork Count:").pack(side='left', padx=(0, 5))
        self.dork_count_entry = make_entry(shared_row, placeholder="0 = all", width=60)
        self.dork_count_entry.insert(0, "0")
        self.dork_count_entry.pack(side='left', padx=(0, 10))
        make_label(shared_row, text="(0 = all)", font=FONT_SMALL, text_color=FG_DIM).pack(side='left')

        # "Dork + Check" settings frame (hidden by default)
        self._check_frame = ctk.CTkFrame(self, fg_color='transparent')

        file_row = ctk.CTkFrame(self._check_frame, fg_color='transparent')
        file_row.pack(fill='x', pady=(0, 6))
        self.file_btn = make_button(file_row, "Load Dorks .txt", command=self._load_dork_file, width=140)
        self.file_btn.pack(side='left', padx=(0, 8))
        self.file_lbl = ctk.CTkLabel(file_row, text="No file (will use built-in dorks)", font=FONT_SMALL, text_color=FG_DIM)
        self.file_lbl.pack(side='left')

        # Dork settings row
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
        self.rpd_entry = make_entry(dork_settings_row, placeholder="50", width=50)
        self.rpd_entry.insert(0, "50")
        self.rpd_entry.pack(side='left')

        # Verify settings row
        verify_settings_row = ctk.CTkFrame(self._check_frame, fg_color='transparent')
        verify_settings_row.pack(fill='x', pady=(4, 6))
        make_label(verify_settings_row, text="Verify:", font=FONT_SMALL, text_color="#4ecdc4").pack(side='left', padx=(0, 5))
        make_label(verify_settings_row, text="Threads:").pack(side='left', padx=(0, 3))
        self.verify_thread_slider = ctk.CTkSlider(verify_settings_row, from_=1, to=15, number_of_steps=14, width=100,
                                                   progress_color="#4ecdc4", fg_color='#1a1a1a')
        self.verify_thread_slider.set(8)
        self.verify_thread_slider.pack(side='left', padx=(0, 3))
        self.verify_thread_lbl = ctk.CTkLabel(verify_settings_row, text="8", font=FONT_SMALL, text_color=FG_DIM, width=25)
        self.verify_thread_lbl.pack(side='left', padx=(0, 10))
        self.verify_thread_slider.configure(command=self._on_verify_thread_change)

        self.verify_proxy_toggle = ProxyToggle(verify_settings_row)
        self.verify_proxy_toggle.pack(side='left', padx=(5, 0))

        # Buttons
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
        self.status_lbl = ctk.CTkLabel(btn_row, text="● Idle", font=FONT_SMALL, text_color=FG_DIM)
        self.status_lbl.pack(side='left', padx=(15, 0))

        self.progress = ctk.CTkProgressBar(self, progress_color=RED, fg_color='#1a1a1a',
                                            corner_radius=4, height=6)
        self.progress.set(0)
        self.progress.pack(fill='x', pady=(4, 4))
        self.counter_lbl = make_label(self, text="Ready", font=FONT_SMALL, text_color=FG_DIM)
        self.counter_lbl.pack(anchor='w')

        self.results = make_results_box(self)
        self.results.pack(fill='both', expand=True, pady=(6, 0))

        self._dork_file_lines = []
        self._ui_queue = _queue_mod.Queue()
        self._polling = False
        self._on_mode_change(self.mode_var.get())

    # ── UI helpers ─────────────────────────────────────────────────────────
    def _on_mode_change(self, mode):
        if mode == "Dork + Check":
            self._check_frame.pack(fill='x', pady=(0, 6), after=self.mode_seg)
        else:
            self._check_frame.pack_forget()

    def _on_dork_thread_change(self, value):
        threads = int(value)
        self.dork_thread_lbl.configure(text=str(threads))
        self._dork_threads = threads
        if hasattr(self, '_current_phase') and self._current_phase == 'dork':
            self._controller.threads = threads

    def _on_verify_thread_change(self, value):
        threads = int(value)
        self.verify_thread_lbl.configure(text=str(threads))
        self._verify_threads = threads
        if hasattr(self, '_current_phase') and self._current_phase == 'verify':
            self._controller.threads = threads

    def _load_dork_file(self):
        lines = load_file_dialog("Select dorks .txt")
        if lines:
            self._dork_file_lines = lines
            self.file_lbl.configure(text=f"{len(lines)} dorks loaded")
            self.log.log(f"Loaded {len(lines)} Moneris dorks from file")

    def _write(self, text):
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
            elif state == TaskController.STATE_STOPPING:
                self.start_btn.configure(state='disabled')
                self.pause_btn.configure(state='disabled')
                self.stop_btn.configure(state='disabled')
        except: pass

    _poll_cycle = 0

    def _poll_ui(self):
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
                if typ == 'write': lines.append(data)
                elif typ == 'counter': last_counter = data
                elif typ == 'progress': last_progress = data
                elif typ == 'state': last_state = data
                elif typ == 'log': self.log.log(data)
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
        self._ui_queue.put(('state', state))

    def _on_task_done(self):
        self._current_phase = None
        self._polling = False

    # ── Actions ────────────────────────────────────────────────────────────
    def _start(self):
        if not self._controller.is_idle:
            return
        self.log.clear()
        mode = self.mode_var.get()
        self.progress.set(0)
        self._current_phase = None

        self.results.configure(state='normal')
        self.results.delete('1.0', 'end')
        self.results.configure(state='disabled')

        dork_count = int(self.dork_count_entry.get() or '0')
        self._dork_threads = int(self.dork_thread_slider.get())
        self._verify_threads = int(self.verify_thread_slider.get())

        self._start_poll_timer()

        if mode == "Dork Normally":
            self._controller.threads = self._dork_threads
            self._controller.start(self._run_generate, dork_count=dork_count)
        else:
            rpd = int(self.rpd_entry.get() or '50')
            use_dork_proxy = self.dork_proxy_toggle.is_on()
            use_verify_proxy = self.verify_proxy_toggle.is_on()
            self._controller.start(
                self._run_check,
                rpd=rpd,
                use_dork_proxy=use_dork_proxy,
                use_verify_proxy=use_verify_proxy,
                dork_count=dork_count
            )

    def _pause(self):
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
        try:
            from moneris_dorker import build_all_dorks
        except ImportError:
            from cgrautoiyzi.moneris_dorker import build_all_dorks
        return build_all_dorks()

    # ── MODE 1: Dork Normally ──────────────────────────────────────────────
    def _run_generate(self, controller, dork_count=0):
        if self._dork_file_lines:
            dorks = [(line, 50) for line in self._dork_file_lines]
        else:
            dorks = self._build_dorks()

        if dork_count > 0:
            dorks = dorks[:dork_count]
        total = len(dorks)
        self._update_counter(f"Generating {total} dorks...")
        self._ui_queue.put(('log', f"Generating {total} Moneris dork queries..."))

        outpath = os.path.join(_BASE, 'cgr_moneris_dorknormal.txt')
        with open(outpath, 'w', encoding='utf-8') as f:
            for i, (query, num) in enumerate(dorks):
                if controller.should_stop(): break
                if not controller.wait_if_paused(): break
                f.write(query + '\n')
                self._write(query)
                if (i + 1) % 50 == 0:
                    self._update_progress((i + 1) / total)
                    self._update_counter(f"Generated [{i+1}/{total}]")

        self._update_progress(1.0)
        self._write(f"\nSaved {total} dorks to cgr_moneris_dorknormal.txt")
        self._update_counter(f"Done. {total} dorks saved")
        self._ui_queue.put(('log', f"Done. {total} Moneris dorks saved."))

    # ── MODE 2: Dork + Check (pipeline) ───────────────────────────────────
    # Mirrors Iyzico: Dork -> Verify -> Platform Filter -> Prove Works -> API
    def _run_check(self, controller, rpd, use_dork_proxy, use_verify_proxy, dork_count=0):
        import time as _time
        import queue as _queue
        from app.settings import get_proxy_formatted, get_proxy_dict
        from app.database import add_api, get_apis_by_gateway

        try:
            from moneris_dorker import dorking, verify_moneris_site, load_existing, save_sites
        except ImportError:
            sys.path.insert(0, _BASE)
            from moneris_dorker import dorking, verify_moneris_site, load_existing, save_sites

        try:
            from moneris import prove_moneris_works, moneris_get_session, moneris_check_card
        except ImportError:
            from cgrautoiyzi.moneris import prove_moneris_works, moneris_get_session, moneris_check_card

        dork_proxy = get_proxy_formatted() if use_dork_proxy else ''
        verify_proxy = get_proxy_formatted() if use_verify_proxy else ''

        if dork_proxy:
            try:
                import moneris_dorker as _md
                _md.PROXY = dork_proxy
                _md.PROXIES = {'http': dork_proxy, 'https': dork_proxy}
            except Exception: pass

        if self._dork_file_lines:
            all_dorks = [(line, rpd) for line in self._dork_file_lines]
            self._write(f"Using {len(all_dorks)} dorks from file")
        else:
            all_dorks = self._build_dorks()
            self._write(f"Using {len(all_dorks)} built-in dorks")

        if dork_count > 0:
            all_dorks = all_dorks[:dork_count]

        existing = load_existing()
        existing_apis = {a['site'].lower() for a in get_apis_by_gateway('moneris')}
        total_dorks = len(all_dorks)
        found = set()

        dp_status = "ON" if use_dork_proxy else "OFF"
        vp_status = "ON" if use_verify_proxy else "OFF"
        self._write(f"Starting... {total_dorks} dorks | {len(existing)} existing | {len(existing_apis)} APIs")
        self._write(f"Dork: {self._dork_threads} threads, Proxy {dp_status}")
        self._write(f"Verify: {self._verify_threads} threads, Proxy {vp_status}\n")

        # ── Pipeline: Dork -> Verify -> Prove -> API ──
        _USABLE_TYPES = ('mco', 'ht', 'wc_direct', 'wc_paypage', 'unknown')

        prove_queue = _queue.Queue()
        verified = set()
        verified_list = []
        proven = []
        prove_failed = []
        apis_created = [0]
        consumer_done = [False]
        verify_lock = threading.Lock()

        self._current_phase = 'dork'
        controller.threads = self._dork_threads

        queued_domains = set()
        verify_pool = ThreadPoolExecutor(max_workers=10)
        verify_futures = []

        # --- STEP 2: Verify (detect Moneris + platform + integration type) ---
        def _verify_one(domain):
            if controller.should_stop(): return
            try:
                has_m, platform, int_type, ident = verify_moneris_site(domain, proxy_str=verify_proxy or None)
            except Exception:
                has_m, platform, int_type, ident = False, 'unknown', 'unknown', None

            if not has_m:
                return

            if int_type not in _USABLE_TYPES:
                self._write(f"  skip: {domain} (type={int_type})")
                return

            with verify_lock:
                verified.add(domain)
                verified_list.append((domain, platform, int_type, ident))

            plat_str = f" [{platform}]" if platform != 'unknown' else ""
            type_str = f" [{int_type}]"
            ident_str = f" id={ident[:20]}" if ident else ""
            self._write(f"  \u2714 VERIFIED: {domain}{plat_str}{type_str}{ident_str}")

            prove_queue.put((domain, platform, int_type, ident))

        # --- STEP 3: Prove it works + create API (like Iyzico's token_consumer) ---
        def prove_consumer():
            while True:
                try:
                    domain, platform, int_type, ident = prove_queue.get(timeout=2)
                except _queue.Empty:
                    if consumer_done[0]:
                        break
                    continue

                if controller.should_stop(): break
                if domain.lower() in existing_apis: continue

                try:
                    works, reason = prove_moneris_works(domain, platform, int_type, ident, proxy_str=verify_proxy or None)
                except Exception as e:
                    works, reason = False, str(e)[:60]

                if not works:
                    prove_failed.append((domain, reason))
                    self._write(f"  no-proof: {domain} ({reason})")
                    continue

                # Update integration type from prove result
                stored_type = int_type
                if 'session_wc_hpp' in reason:
                    stored_type = 'wc_hpp'
                elif 'session_wc_mco' in reason:
                    stored_type = 'wc_mco'
                elif 'session_wc_direct' in reason:
                    stored_type = 'wc_direct'
                elif 'session_mco_ticket' in reason:
                    stored_type = 'mco'
                elif 'session_oc_ready' in reason:
                    stored_type = 'oc'

                proven.append((domain, stored_type, ident))
                self._write(f"  PROVEN: {domain} -> {reason} [{stored_type}]")

                row_id = add_api(site=domain, token=ident or reason, price='0',
                                 three_ds='N/A', platform=platform,
                                 gateway='moneris', profile_id=ident,
                                 integration_type=stored_type)
                if row_id:
                    apis_created[0] += 1
                    existing_apis.add(domain.lower())
                    self._write(f"  API #{row_id}: {domain} [{int_type}] [{platform}]")
                    self._ui_queue.put(('log', f"API: {domain} [{int_type}]"))

        # Start prove consumer threads
        consumer_threads = min(self._verify_threads, 6)
        consumer_pool = ThreadPoolExecutor(max_workers=consumer_threads)
        consumer_futs = [consumer_pool.submit(prove_consumer) for _ in range(consumer_threads)]

        # --- STEP 1: Dork (producer) ---
        def dork_worker(item):
            q, n = item
            target = (n if isinstance(n, int) else rpd) * 2
            return dorking(q, max(target, 50), proxy_str=dork_proxy or None)

        def on_dork_result(item, result, idx, total):
            q, _ = item
            if result:
                new = result - existing
                found.update(new)
                existing.update(new)
                if new:
                    self._write(f"  [{idx}/{total}] +{len(new):3d} = {len(found):5d} | {q[:60]}")
                    for d in new:
                        if d not in queued_domains:
                            queued_domains.add(d)
                            verify_futures.append(verify_pool.submit(_verify_one, d))

        def on_dork_progress(done_count, total):
            controller.threads = self._dork_threads
            prog = done_count / total * 0.5
            if done_count % 3 == 0 or done_count == total:
                self._update_progress(prog)
                self._update_counter(
                    f"Dorking [{done_count}/{total}] found {len(found)} | "
                    f"verified {len(verified)} | proven {len(proven)} | APIs {apis_created[0]}"
                )

        controller.process_batch(
            all_dorks,
            dork_worker,
            on_result=on_dork_result,
            on_progress=on_dork_progress
        )

        # Wait for all verification tasks
        self._write(f"\nDorking done. Waiting for {len(verify_futures)} verifications...")
        for f in verify_futures:
            try: f.result()
            except: pass
        verify_pool.shutdown(wait=True)

        # Signal prove consumers done
        consumer_done[0] = True
        for f in consumer_futs:
            f.result()
        consumer_pool.shutdown(wait=True)

        save_sites(found)
        save_sites(verified)

        outpath = os.path.join(_BASE, 'cgr_moneris_verified.txt')
        with open(outpath, 'w') as f:
            for d, p, it, ident in verified_list:
                f.write(f'{d} | {p} | {it} | {ident or ""}\n')

        self._update_progress(1.0)
        self._write(
            f"\nDone. {len(found)} domains | {len(verified)} verified | "
            f"{len(proven)} proven | {len(prove_failed)} failed | {apis_created[0]} APIs"
        )
        self._update_counter(f"Done. {apis_created[0]} APIs | {len(proven)} proven | {len(verified)} verified")
        self._ui_queue.put(('log', f"Moneris: {apis_created[0]} APIs, {len(proven)} proven, {len(verified)} verified."))

        gc.collect()
