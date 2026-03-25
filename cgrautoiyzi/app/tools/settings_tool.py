"""Settings Tool — proxy, 3DS/CVC2 status, API management with gateway filter."""
import os, sys, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import customtkinter as ctk

_BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _BASE not in sys.path: sys.path.insert(0, _BASE)

from app.utils import (RED, RED_HOVER, BG_DARK, BG_CARD, BORDER, FG_WHITE, FG_DIM, FG_GREEN, FG_RED,
                        FONT, FONT_SMALL, FONT_MONO, FONT_TITLE, FONT_TINY,
                        make_red_button, make_button, make_entry, make_label, make_card,
                        ThreadedTask)
from app.database import get_apis, get_active_apis, delete_api, delete_apis, enable_api, disable_api
from app.settings import get_proxy, set_proxy, get_proxy_formatted


class SettingsTool(ctk.CTkFrame):
    def __init__(self, master, log_panel):
        super().__init__(master, fg_color='#0d0d0d')
        self.log = log_panel
        self._task = None

        make_label(self, text="Settings", font=FONT_TITLE).pack(anchor='w', pady=(0, 10))

        # proxy section
        proxy_card = make_card(self)
        proxy_card.pack(fill='x', pady=(0, 8))
        make_label(proxy_card, text="Proxy Configuration", font=("Segoe UI", 13, "bold")).pack(anchor='w', padx=12, pady=(8, 4))
        proxy_row = ctk.CTkFrame(proxy_card, fg_color='transparent')
        proxy_row.pack(fill='x', padx=12, pady=(0, 8))
        self.proxy_entry = make_entry(proxy_row, placeholder="user:pass@host:port", width=400)
        self.proxy_entry.pack(side='left', padx=(0, 8))
        saved = get_proxy()
        if saved: self.proxy_entry.insert(0, saved)
        ctk.CTkButton(proxy_row, text="Save", font=FONT, fg_color=RED, hover_color=RED_HOVER,
                       width=80, command=self._save_proxy).pack(side='left')
        self.proxy_status = ctk.CTkLabel(proxy_row, text="", font=FONT_SMALL, text_color=FG_GREEN)
        self.proxy_status.pack(side='left', padx=(8, 0))

        # status check section
        status_card = make_card(self)
        status_card.pack(fill='x', pady=(0, 8))
        make_label(status_card, text="API Status Checks", font=("Segoe UI", 13, "bold")).pack(anchor='w', padx=12, pady=(8, 4))

        gw_row = ctk.CTkFrame(status_card, fg_color='transparent')
        gw_row.pack(fill='x', padx=12, pady=(0, 4))
        make_label(gw_row, text="Gateway:", font=FONT_SMALL).pack(side='left', padx=(0, 5))
        self.gw_filter = ctk.CTkComboBox(gw_row, values=["All", "Iyzico", "Moneris"],
                                          font=FONT_SMALL, width=100, fg_color='#1a1a1a',
                                          border_color='#333', dropdown_fg_color='#1a1a1a')
        self.gw_filter.set("All")
        self.gw_filter.pack(side='left')

        btn_row = ctk.CTkFrame(status_card, fg_color='transparent')
        btn_row.pack(fill='x', padx=12, pady=(0, 8))
        self.ds_btn = make_red_button(btn_row, "3DS Status", command=self._check_3ds)
        self.ds_btn.pack(side='left', padx=(0, 6))
        self.cvc_btn = make_red_button(btn_row, "CVC2 Status", command=self._check_cvc)
        self.cvc_btn.pack(side='left', padx=(0, 6))
        self.stop_btn = ctk.CTkButton(btn_row, text="Stop", font=FONT, fg_color='#333',
                                       hover_color='#444', command=self._stop_check, state='disabled')
        self.stop_btn.pack(side='left')

        self.status_results = ctk.CTkTextbox(status_card, font=FONT_MONO, fg_color='#0e0e0e',
                                              text_color=FG_WHITE, state='disabled', height=150)
        self.status_results.pack(fill='x', padx=12, pady=(0, 8))

        # API list section
        api_card = make_card(self)
        api_card.pack(fill='both', expand=True, pady=(0, 0))
        api_hdr = ctk.CTkFrame(api_card, fg_color='transparent')
        api_hdr.pack(fill='x', padx=12, pady=(8, 4))
        make_label(api_hdr, text="API List", font=("Segoe UI", 13, "bold")).pack(side='left')
        ctk.CTkButton(api_hdr, text="Refresh", font=FONT_SMALL, fg_color='#333',
                       hover_color='#444', width=70, command=self._refresh_list).pack(side='right', padx=(6, 0))
        ctk.CTkButton(api_hdr, text="Delete Selected", font=FONT_SMALL, fg_color='#660000',
                       hover_color='#880000', width=110, command=self._delete_selected).pack(side='right')

        self.api_list = ctk.CTkTextbox(api_card, font=FONT_MONO, fg_color='#0e0e0e',
                                        text_color=FG_WHITE, state='disabled', height=100)
        self.api_list.pack(fill='both', expand=True, padx=12, pady=(0, 8))

        self._refresh_list()

    def _save_proxy(self):
        p = self.proxy_entry.get().strip()
        set_proxy(p)
        self.proxy_status.configure(text="Saved!" if p else "Cleared")
        self.log.log(f"Proxy {'saved' if p else 'cleared'}")

    def _get_filtered_apis(self):
        gw = self.gw_filter.get()
        if gw == "Iyzico": return get_apis(gateway_filter='iyzico')
        if gw == "Moneris": return get_apis(gateway_filter='moneris')
        return get_apis()

    def _refresh_list(self):
        apis = self._get_filtered_apis()
        self.api_list.configure(state='normal')
        self.api_list.delete('1.0', 'end')
        for a in apis:
            gw = a.get('gateway', 'iyzico')
            plat = (a.get('platform') or '?').upper()
            if plat == 'WOOCOMMERCE': plat = 'WOO'
            elif plat == 'OPENCART': plat = 'OC'
            status = a.get('status', 'active')
            st_tag = '' if status == 'active' else f' [{status.upper()}]'

            if gw == 'moneris':
                itype = (a.get('integration_type') or '?').upper()
                pid = (a.get('profile_id') or '')[:30]
                line = f"#{a['id']} [MON:{itype}] {a['site']} [{plat}] {pid}{st_tag}"
            else:
                ds = a.get('three_ds', '')
                tag = 'NON-3DS' if 'CLOSED' in ds or 'NON' in ds else '3DS'
                price = a.get('price', '')
                p_str = f" {price}TL" if price else ""
                line = f"#{a['id']} [IYZ] {a['site']} ({tag}){p_str} [{plat}]{st_tag}"
            self.api_list.insert('end', line + '\n')
        self.api_list.configure(state='disabled')
        self.log.log(f"API list: {len(apis)} entries")

    def _delete_selected(self):
        pass

    # --- 3DS Status Check ---
    def _check_3ds(self):
        if self._task and self._task.running: return
        apis = [a for a in self._get_filtered_apis() if a.get('gateway') != 'moneris' and a.get('status') == 'active']
        if not apis:
            self.log.log("No Iyzico APIs to check.")
            return
        self.ds_btn.configure(state='disabled')
        self.cvc_btn.configure(state='disabled')
        self.stop_btn.configure(state='normal')
        self._task = ThreadedTask(self._run_3ds_check, on_done=self._check_done, apis=apis)
        self._task.start()

    def _check_cvc(self):
        if self._task and self._task.running: return
        apis = [a for a in self._get_filtered_apis() if a.get('gateway') != 'moneris' and a.get('status') == 'active']
        if not apis:
            self.log.log("No Iyzico APIs to check.")
            return
        self.ds_btn.configure(state='disabled')
        self.cvc_btn.configure(state='disabled')
        self.stop_btn.configure(state='normal')
        self._task = ThreadedTask(self._run_cvc_check, on_done=self._check_done, apis=apis)
        self._task.start()

    def _stop_check(self):
        if self._task: self._task.stop()

    def _check_done(self):
        try:
            self.after(0, lambda: self.ds_btn.configure(state='normal'))
            self.after(0, lambda: self.cvc_btn.configure(state='normal'))
            self.after(0, lambda: self.stop_btn.configure(state='disabled'))
        except: pass

    def _status_write(self, text):
        try:
            self.after(0, lambda t=text: self._status_insert(t))
        except: pass

    def _status_insert(self, text):
        try:
            self.status_results.configure(state='normal')
            self.status_results.insert('end', text + '\n')
            self.status_results.see('end')
            self.status_results.configure(state='disabled')
        except: pass

    def _run_3ds_check(self, apis, stop_flag=None):
        try:
            from iyzico import get_token, check_3ds
        except ImportError:
            from cgrautoiyzi.iyzico import get_token, check_3ds

        total = len(apis)
        self._status_write(f"Checking 3DS status for {total} APIs...")

        def _check_one(api):
            site = api['site']
            try:
                tok, _ = get_token(f'https://{site}')
                if not tok: tok = api['token']
                ds, _ = check_3ds(tok)
                return api, ds, None
            except Exception as e:
                return api, None, str(e)[:40]

        with ThreadPoolExecutor(max_workers=5) as ex:
            futs = {ex.submit(_check_one, a): a for a in apis}
            for i, fut in enumerate(as_completed(futs), 1):
                if stop_flag and stop_flag.is_set(): break
                api, ds, err = fut.result()
                site = api['site']
                if err:
                    self._status_write(f"  [{i}/{total}] {site} | 3DS : FAIL({err})")
                elif ds:
                    if 'CLOSED ALL' in ds or 'NON' in ds:
                        self._status_write(f"  [{i}/{total}] {site} | 3DS : OFF")
                    else:
                        self._status_write(f"  [{i}/{total}] {site} | 3DS : ON ({ds})")
                        disable_api(api['id'], reason="3DS detected")
                else:
                    self._status_write(f"  [{i}/{total}] {site} | 3DS : UNKNOWN")

        self._status_write(f"\n3DS check complete.")

    def _run_cvc_check(self, apis, stop_flag=None):
        try:
            from iyzico import get_token, _fetch_installment_details
        except ImportError:
            try:
                from cgrautoiyzi.iyzico import get_token, _fetch_installment_details
            except ImportError:
                self._status_write("CVC check not available (missing _fetch_installment_details)")
                return

        total = len(apis)
        self._status_write(f"Checking CVC2 status for {total} APIs...")

        def _check_one(api):
            site = api['site']
            try:
                tok, _ = get_token(f'https://{site}')
                if not tok: tok = api['token']
                details = _fetch_installment_details(tok)
                if details and isinstance(details, dict):
                    force_cvc = details.get('forceCvc', None)
                    if force_cvc is not None:
                        return api, int(force_cvc), None
                    for key in ['force_cvc', 'forceCVC', 'cvcRequired']:
                        if key in details:
                            return api, int(details[key]), None
                return api, -1, 'field_not_found'
            except Exception as e:
                return api, -1, str(e)[:40]

        with ThreadPoolExecutor(max_workers=5) as ex:
            futs = {ex.submit(_check_one, a): a for a in apis}
            for i, fut in enumerate(as_completed(futs), 1):
                if stop_flag and stop_flag.is_set(): break
                api, val, err = fut.result()
                site = api['site']
                if err:
                    self._status_write(f"  [{i}/{total}] {site} | CVC : FAIL({err})")
                elif val == 1:
                    self._status_write(f"  [{i}/{total}] {site} | CVC : ON")
                elif val == 0:
                    self._status_write(f"  [{i}/{total}] {site} | CVC : OFF")
                else:
                    self._status_write(f"  [{i}/{total}] {site} | CVC : UNKNOWN")

        self._status_write(f"\nCVC2 check complete.")
