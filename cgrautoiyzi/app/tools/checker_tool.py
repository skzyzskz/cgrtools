"""Tool 2: CGR Auto-Iyzi Checker — get tokens, create APIs, validate 3DS.

Features:
- Pause/Resume: Pause the task and continue from where it left off
- Dynamic threads: Change thread count while task is running
- Real-time thread sync: Changes apply immediately to new batches
"""
import os, sys, gc
from concurrent.futures import ThreadPoolExecutor, as_completed
import customtkinter as ctk

_BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _BASE not in sys.path: sys.path.insert(0, _BASE)

from app.utils import (RED, RED_HOVER, BG_DARK, BG_CARD, BORDER, FG_WHITE, FG_DIM, FG_GREEN,
                        FONT, FONT_SMALL, FONT_MONO, FONT_TITLE,
                        make_red_button, make_button, make_entry, make_label, make_card, make_results_box,
                        TaskController, ThrottledWriter, ProxyToggle, load_file_dialog)
from app.database import add_api
from app import mongo_logger as mlog


class CheckerTool(ctk.CTkFrame, ThrottledWriter):
    def __init__(self, master, log_panel):
        super().__init__(master, fg_color='#0d0d0d')
        self.log = log_panel
        self._controller = TaskController()
        self._controller.set_callbacks(
            on_done=self._on_task_done,
            on_state_change=self._on_state_change
        )
        self._sites = []

        make_label(self, text="⚡  Auto-Iyzi Checker", font=FONT_TITLE).pack(anchor='w', pady=(0, 10))

        # file input
        file_row = ctk.CTkFrame(self, fg_color='transparent')
        file_row.pack(fill='x', pady=(0, 6))
        self.file_btn = make_button(file_row, "Select .txt", command=self._load_file, width=110)
        self.file_btn.pack(side='left', padx=(0, 8))
        self.file_lbl = ctk.CTkLabel(file_row, text="No file loaded", font=FONT_SMALL, text_color=FG_DIM)
        self.file_lbl.pack(side='left')

        # action tabs
        self.action_var = ctk.StringVar(value="Get Tokens")
        self.action_seg = ctk.CTkSegmentedButton(self, values=["Get Tokens", "Create API", "Validate 3DS"],
                                                  variable=self.action_var, font=FONT,
                                                  fg_color='#1a1a1a', selected_color=RED,
                                                  selected_hover_color=RED_HOVER,
                                                  unselected_color='#1a1a1a',
                                                  unselected_hover_color='#252525',
                                                  corner_radius=8)
        self.action_seg.pack(fill='x', pady=(0, 8))

        # settings
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(fill='x', pady=(0, 6))

        make_label(row, text="Threads:").pack(side='left', padx=(0, 5))
        self.thread_slider = ctk.CTkSlider(row, from_=1, to=30, number_of_steps=29, width=140,
                                            progress_color=RED, fg_color='#1a1a1a', button_color='#444',
                                            button_hover_color='#555')
        self.thread_slider.set(10)
        self.thread_slider.pack(side='left', padx=(0, 5))
        self.thread_lbl = ctk.CTkLabel(row, text="10", font=FONT_SMALL, text_color=FG_DIM, width=30)
        self.thread_lbl.pack(side='left', padx=(0, 15))
        self.thread_slider.configure(command=self._on_thread_change)

        self.proxy_toggle = ProxyToggle(row)
        self.proxy_toggle.pack(side='left', padx=(10, 0))

        # buttons
        btn_row = ctk.CTkFrame(self, fg_color='transparent')
        btn_row.pack(fill='x', pady=(0, 6))
        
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
        self.results.pack(fill='both', expand=True, pady=(4, 0))

        # throttled writer — batches UI updates to prevent lag
        self._tw_init(self.results, self.counter_lbl, self.progress)

    def _on_thread_change(self, value):
        """Called when thread slider changes - updates both label and controller."""
        threads = int(value)
        self.thread_lbl.configure(text=str(threads))
        self._controller.threads = threads

    def _write(self, text):
        self._tw_write(text)

    def _update_counter(self, text):
        self._tw_set_counter(text)

    def _update_progress(self, val):
        self._tw_set_progress(val)

    def _update_status(self, state):
        """Update status indicator based on state."""
        status_map = {
            TaskController.STATE_IDLE: ("● Idle", FG_DIM),
            TaskController.STATE_RUNNING: ("● Running", FG_GREEN),
            TaskController.STATE_PAUSED: ("● Paused", "#eab308"),
            TaskController.STATE_STOPPING: ("● Stopping...", "#ef4444"),
        }
        text, color = status_map.get(state, ("● Unknown", FG_DIM))
        try: self.after(0, lambda: self.status_lbl.configure(text=text, text_color=color))
        except: pass

    def _update_buttons(self, state):
        """Update button states based on task state."""
        def _update():
            if state == TaskController.STATE_IDLE:
                self.start_btn.configure(state='normal', text="Start")
                self.pause_btn.configure(state='disabled', text="Pause")
                self.stop_btn.configure(state='disabled')
                self.action_seg.configure(state='normal')
                self.file_btn.configure(state='normal')
            elif state == TaskController.STATE_RUNNING:
                self.start_btn.configure(state='disabled')
                self.pause_btn.configure(state='normal', text="Pause")
                self.stop_btn.configure(state='normal')
                self.action_seg.configure(state='disabled')
                self.file_btn.configure(state='disabled')
            elif state == TaskController.STATE_PAUSED:
                self.start_btn.configure(state='disabled')
                self.pause_btn.configure(state='normal', text="Resume")
                self.stop_btn.configure(state='normal')
                self.action_seg.configure(state='disabled')
                self.file_btn.configure(state='disabled')
            elif state == TaskController.STATE_STOPPING:
                self.start_btn.configure(state='disabled')
                self.pause_btn.configure(state='disabled')
                self.stop_btn.configure(state='disabled')
                self.action_seg.configure(state='disabled')
                self.file_btn.configure(state='disabled')
        try: self.after(0, _update)
        except: pass

    def _on_state_change(self, state):
        """Called when task state changes."""
        self._update_status(state)
        self._update_buttons(state)

    def _on_task_done(self):
        """Called when task completes."""
        self._update_status(TaskController.STATE_IDLE)
        self._update_buttons(TaskController.STATE_IDLE)

    def _load_file(self):
        lines = load_file_dialog("Select sites .txt")
        if lines:
            sites = []
            for l in lines:
                s = l.strip().replace('https://', '').replace('http://', '').strip('/')
                if s: sites.append(s)
            self._sites = sites
            self.file_lbl.configure(text=f"{len(sites)} sites loaded")
            self.log.log(f"Loaded {len(sites)} sites")

    def _start(self):
        if not self._controller.is_idle:
            return
        if not self._sites:
            self.log.log("No sites loaded. Select a .txt file first.")
            return
        
        self.log.clear()
        action = self.action_var.get()
        use_proxy = self.proxy_toggle.is_on()
        self.progress.set(0)
        
        # Set initial thread count
        self._controller.threads = int(self.thread_slider.get())

        self._controller.start(
            self._run,
            action=action,
            use_proxy=use_proxy,
            sites=list(self._sites)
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

    def _run(self, controller, action, use_proxy, sites):
        from app.settings import get_proxy_formatted, get_proxy_dict

        try:
            from iyzico import get_token, check_3ds
        except ImportError:
            from cgrautoiyzi.iyzico import get_token, check_3ds

        try:
            import iyzico as _im
            if use_proxy:
                _im.proxy = get_proxy_formatted()
                _im.proxies = get_proxy_dict()
            else:
                _im.proxy = None
                _im.proxies = {}
        except: pass

        total = len(sites)
        self.log.log(f"{action} on {total} sites, {controller.threads} threads")

        if action == "Get Tokens":
            self._run_get_tokens(controller, get_token, sites, total)
        elif action == "Create API":
            self._run_create_api(controller, get_token, check_3ds, sites, total)
        elif action == "Validate 3DS":
            self._run_validate_3ds(controller, get_token, check_3ds, sites, total)

    def _run_get_tokens(self, controller, get_token, sites, total):
        tokens = []
        session_id = mlog.log_session_start("token_extract", {"total_sites": total})
        
        def token_worker(site):
            return get_token(f'https://{site}')
        
        def on_result(site, result, idx, total):
            if result:
                token = result[0]
                price_or_reason = result[1] if len(result) > 1 else None
                if token:
                    p_str = f" | {price_or_reason}TL" if price_or_reason else ""
                    tokens.append((site, token, price_or_reason))
                    self._write(f"  [{idx}/{total}] {site} -> TOKEN{p_str}")
                    # MongoDB: Log token success
                    mlog.log_token_result(site, token, status="success")
                else:
                    self._write(f"  [{idx}/{total}] {site} -> skip ({price_or_reason})")
                    # MongoDB: Log token fail
                    mlog.log_token_result(site, None, status="fail", error=str(price_or_reason))
            else:
                self._write(f"  [{idx}/{total}] {site} -> error")
                mlog.log_token_result(site, None, status="error")
        
        def on_progress(done, total):
            self._update_progress(done / total)
            self._update_counter(f"[{done}/{total}] tokens: {len(tokens)} | threads: {controller.threads}")

        self._write(f"Getting tokens from {total} sites...\n")
        
        controller.process_batch(
            sites,
            token_worker,
            on_result=on_result,
            on_progress=on_progress
        )

        # Save results
        outpath = os.path.join(_BASE, 'cgrvalidtokens.txt')
        with open(outpath, 'w') as f:
            for s, t, p in tokens:
                p_str = f" | {p}TL" if p else ""
                f.write(f'{s} | {t}{p_str}\n')
        
        self._write(f"\nDone. {len(tokens)} tokens saved to cgrvalidtokens.txt")
        self._update_counter(f"Done. {len(tokens)}/{total} tokens.")
        
        # MongoDB: Log session end
        mlog.log_session_end(session_id, {
            "total_processed": total,
            "tokens_found": len(tokens),
            "success_rate": f"{len(tokens)/max(total,1)*100:.1f}%"
        })
        gc.collect()

    def _run_create_api(self, controller, get_token, check_3ds, sites, total):
        """Single-pass: get token + check 3DS + store if OFF."""
        created = [0]
        tokens_found = [0]
        session_id = mlog.log_session_start("create_api", {"total_sites": total})

        def _fmt_price(raw):
            if not raw: return ''
            try:
                p = float(str(raw).replace(',', '.'))
                if p > 0: return f'{p:.2f}'
            except (ValueError, TypeError): pass
            return ''

        def detect_platform(site):
            """Quick platform detection from site"""
            try:
                import requests
                r = requests.get(f'https://{site}', timeout=5, verify=False, 
                                headers={'User-Agent': 'Mozilla/5.0'})
                h = r.text.lower()
                if 'woocommerce' in h or 'wc-ajax' in h:
                    return 'woocommerce'
                elif 'cdn.shopify.com' in h or 'shopify' in h:
                    return 'shopify'
                elif 'opencart' in h or 'route=product' in h:
                    return 'opencart'
                elif 'parastorage.com' in h or 'wix' in h:
                    return 'wix'
                elif 'ideasoft' in h:
                    return 'ideasoft'
                elif 'tsoft' in h:
                    return 'tsoft'
            except:
                pass
            return 'unknown'

        def api_worker(site):
            result = get_token(f'https://{site}')
            tok = result[0]
            price_or_reason = result[1] if len(result) > 1 else None
            if not tok:
                return (site, None, None, None, price_or_reason, None)
            cart_price = _fmt_price(price_or_reason)
            ds, inst_price = check_3ds(tok)
            platform = detect_platform(site)
            if 'TOKEN_INVALID' in ds:
                return (site, tok, ds, None, 'token_invalid', platform)
            price = f'{inst_price:.2f}' if inst_price else cart_price
            if 'CLOSED ALL BANKS' in ds:
                add_api(site, tok, price=price, three_ds='NON-3DS', platform=platform)
                return (site, tok, ds, price, 'API_CREATED', platform)
            return (site, tok, ds, price, None, platform)

        def on_result(site, result, idx, total):
            if result:
                s, tok, ds, price, flag, platform = result
                if tok and ds:
                    tokens_found[0] += 1
                    price_str = f" {price}TL" if price else ""
                    platform_str = f" [{platform}]" if platform and platform != 'unknown' else ""
                    # MongoDB: Log 3DS check
                    mlog.log_3ds_check(s, tok, ds, price_used=float(price) if price else None)
                    if flag == 'API_CREATED':
                        created[0] += 1
                        self._write(f"  [{idx}/{total}] API CREATED: {s} (NON-3DS){price_str}{platform_str}")
                        self.log.log(f"API CREATED: {s}{price_str}{platform_str}")
                        # MongoDB: Log API creation with platform
                        mlog.log_api_created(s, tok, float(price) if price else 0, is_3ds=False, platform=platform)
                    else:
                        # Log 3DS ON sites
                        if '3DS : 1' in ds:
                            mlog.log_api_created(s, tok, float(price) if price else 0, is_3ds=True, platform=platform, status="3ds_required")
                        self._write(f"  [{idx}/{total}] {s} | {ds}{platform_str} (skipped)")
                else:
                    self._write(f"  [{idx}/{total}] {s} -> skip ({flag})")
                    mlog.log_token_result(s, None, status="fail", error=str(flag))

        def on_progress(done, total):
            self._update_progress(done / total)
            self._update_counter(f"[{done}/{total}] T:{tokens_found[0]} APIs:{created[0]} | threads: {controller.threads}")

        self._write(f"Creating APIs from {total} sites...\n")
        
        controller.process_batch(
            sites,
            api_worker,
            on_result=on_result,
            on_progress=on_progress
        )

        self._write(f"\nDone. {created[0]} APIs created from {tokens_found[0]} tokens / {total} sites.")
        self._update_counter(f"Done. {created[0]} APIs created.")
        
        # MongoDB: Log session end
        mlog.log_session_end(session_id, {
            "total_processed": total,
            "tokens_found": tokens_found[0],
            "apis_created": created[0]
        })
        gc.collect()

    def _run_validate_3ds(self, controller, get_token, check_3ds, sites, total):
        """Single-pass: get token + check 3DS immediately per site."""
        on_all = [0]
        off_all = [0]
        mixed = [0]
        tokens_found = [0]

        def _fmt_price(raw):
            if not raw: return ''
            try:
                p = float(str(raw).replace(',', '.'))
                if p > 0: return f'{p:.2f}'
            except (ValueError, TypeError): pass
            return ''

        def validate_worker(site):
            result = get_token(f'https://{site}')
            tok = result[0]
            price_or_reason = result[1] if len(result) > 1 else None
            if not tok:
                return (site, None, None, None, price_or_reason)
            cart_price = _fmt_price(price_or_reason)
            ds, inst_price = check_3ds(tok)
            price = f'{inst_price:.2f}' if inst_price else cart_price
            return (site, tok, ds, price, None)

        def on_result(site, result, idx, total):
            if result:
                s, tok, ds, price, skip_reason = result
                if tok and ds:
                    tokens_found[0] += 1
                    tag = 'NON-3DS' if 'CLOSED ALL' in ds else '3DS'
                    p_str = f" {price}TL" if price else ""
                    self._write(f"  [{idx}/{total}] {s} : TOKEN - {tok[:30]}... - {tag}{p_str}")
                    if 'ON ALL' in ds: on_all[0] += 1
                    elif 'CLOSED ALL' in ds: off_all[0] += 1
                    else: mixed[0] += 1
                else:
                    self._write(f"  [{idx}/{total}] {s} -> skip ({skip_reason})")

        def on_progress(done, total):
            self._update_progress(done / total)
            self._update_counter(f"[{done}/{total}] T:{tokens_found[0]} ON:{on_all[0]} OFF:{off_all[0]} MIX:{mixed[0]} | threads: {controller.threads}")

        self._write(f"Validating 3DS for {total} sites...\n")
        
        controller.process_batch(
            sites,
            validate_worker,
            on_result=on_result,
            on_progress=on_progress
        )

        self._write(f"\n3DS Summary: {tokens_found[0]} tokens | ON ALL={on_all[0]}, CLOSED ALL={off_all[0]}, MIXED={mixed[0]}")
        self._update_counter(f"Done. T:{tokens_found[0]} ON:{on_all[0]} OFF:{off_all[0]} MIX:{mixed[0]}")
        gc.collect()
