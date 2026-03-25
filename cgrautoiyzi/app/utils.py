"""Shared utilities: threading, logging, Luhn generator, card formatter."""
import threading, random, io, sys, os, time
from tkinter import filedialog
import customtkinter as ctk

# -- design system --
RED = "#cc0000"
RED_HOVER = "#aa0000"
RED_DARK = "#550000"
RED_GLOW = "#ff1a1a"
BG_DARK = "#0a0a0a"
BG_CARD = "#121212"
BG_SIDEBAR = "#0f0f0f"
BG_PANEL = "#0e0e0e"
BG_INPUT = "#161616"
BG_HOVER = "#1c1c1c"
BORDER = "#222222"
BORDER_LIGHT = "#2a2a2a"
FG_WHITE = "#e8e8e8"
FG_DIM = "#5a5a5a"
FG_MUTED = "#444444"
FG_GREEN = "#22c55e"
FG_RED = "#ef4444"
FG_YELLOW = "#eab308"
FG_CYAN = "#06b6d4"

# fonts — clear hierarchy
FONT = ("Segoe UI", 13)
FONT_MEDIUM = ("Segoe UI", 13, "bold")
FONT_SMALL = ("Segoe UI", 11)
FONT_TINY = ("Segoe UI", 10)
FONT_MONO = ("Consolas", 12)
FONT_MONO_SMALL = ("Consolas", 11)
FONT_TITLE = ("Segoe UI", 20, "bold")
FONT_SUBTITLE = ("Segoe UI", 15, "bold")
FONT_SECTION = ("Segoe UI", 13, "bold")

# spacing
PAD_X = 14
PAD_Y = 8
CARD_RADIUS = 10
BTN_RADIUS = 8
BTN_HEIGHT = 36
BTN_WIDTH = 120


class ThreadedTask:
    """Run a function in a daemon thread with a stop flag and on_done callback."""
    def __init__(self, target, on_done=None, *args, **kwargs):
        self.stop_flag = threading.Event()
        self._target = target
        self._args = args
        self._kwargs = kwargs
        self._thread = None
        self._on_done = on_done  # called when thread finishes (from thread)
        self._stopped = False

    def start(self):
        self._stopped = False
        self.stop_flag.clear()
        self._kwargs['stop_flag'] = self.stop_flag
        self._thread = threading.Thread(target=self._wrapper, daemon=True)
        self._thread.start()

    def _wrapper(self):
        try:
            self._target(*self._args, **self._kwargs)
        except Exception:
            pass
        finally:
            if self._on_done:
                try: self._on_done()
                except Exception: pass

    def stop(self):
        self.stop_flag.set()
        self._stopped = True

    @property
    def running(self):
        if self._stopped: return False
        return self._thread and self._thread.is_alive()


class TaskController:
    """Advanced task controller with pause/resume and dynamic thread adjustment.
    
    Features:
    - Pause/Resume: Pause the task and continue from where it left off
    - Dynamic threads: Change thread count while task is running
    - Sync execution: Wait for current batch to finish before applying changes
    """
    
    STATE_IDLE = 'idle'
    STATE_RUNNING = 'running'
    STATE_PAUSED = 'paused'
    STATE_STOPPING = 'stopping'
    
    def __init__(self):
        self._state = self.STATE_IDLE
        self._lock = threading.Lock()
        self._pause_event = threading.Event()  # Set when NOT paused
        self._stop_event = threading.Event()
        self._thread = None
        self._on_done = None
        self._on_state_change = None
        
        # Dynamic thread control
        self._current_threads = 1
        self._thread_lock = threading.Lock()
        
        # Progress tracking for resume
        self._progress_data = {}
        
        self._pause_event.set()  # Start unpaused
    
    @property
    def state(self):
        with self._lock:
            return self._state
    
    @state.setter
    def state(self, value):
        with self._lock:
            self._state = value
        if self._on_state_change:
            try: self._on_state_change(value)
            except: pass
    
    @property
    def is_running(self):
        return self.state == self.STATE_RUNNING
    
    @property
    def is_paused(self):
        return self.state == self.STATE_PAUSED
    
    @property
    def is_idle(self):
        return self.state == self.STATE_IDLE
    
    @property
    def threads(self):
        with self._thread_lock:
            return self._current_threads
    
    @threads.setter
    def threads(self, value):
        with self._thread_lock:
            self._current_threads = max(1, min(50, int(value)))
    
    def set_callbacks(self, on_done=None, on_state_change=None):
        """Set callback functions."""
        self._on_done = on_done
        self._on_state_change = on_state_change
    
    def start(self, target, **kwargs):
        """Start a new task."""
        if self.state != self.STATE_IDLE:
            return False
        
        self._stop_event.clear()
        self._pause_event.set()
        self._progress_data = {}
        
        self._thread = threading.Thread(
            target=self._run_wrapper,
            args=(target,),
            kwargs=kwargs,
            daemon=True
        )
        self.state = self.STATE_RUNNING
        self._thread.start()
        return True
    
    def _run_wrapper(self, target, **kwargs):
        """Wrapper that handles the task execution."""
        try:
            kwargs['controller'] = self
            target(**kwargs)
        except Exception as e:
            pass
        finally:
            self.state = self.STATE_IDLE
            if self._on_done:
                try: self._on_done()
                except: pass
    
    def pause(self):
        """Pause the task."""
        if self.state != self.STATE_RUNNING:
            return False
        self._pause_event.clear()
        self.state = self.STATE_PAUSED
        return True
    
    def resume(self):
        """Resume the paused task."""
        if self.state != self.STATE_PAUSED:
            return False
        self.state = self.STATE_RUNNING
        self._pause_event.set()
        return True
    
    def stop(self):
        """Stop the task completely."""
        if self.state == self.STATE_IDLE:
            return False
        self.state = self.STATE_STOPPING
        self._stop_event.set()
        self._pause_event.set()  # Unblock if paused
        return True
    
    def should_stop(self):
        """Check if task should stop."""
        return self._stop_event.is_set()
    
    def wait_if_paused(self, timeout=0.5):
        """Wait if paused. Returns True if should continue, False if should stop."""
        while not self._pause_event.is_set():
            if self._stop_event.is_set():
                return False
            self._pause_event.wait(timeout)
        return not self._stop_event.is_set()
    
    def save_progress(self, key, value):
        """Save progress data for resume capability."""
        self._progress_data[key] = value
    
    def get_progress(self, key, default=None):
        """Get saved progress data."""
        return self._progress_data.get(key, default)
    
    def process_batch(self, items, worker_func, on_result=None, on_progress=None):
        """Process items with a persistent thread pool and dynamic thread control."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        import gc

        results = []
        total = len(items)
        done = 0
        max_workers = max(self.threads, 10)

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            pending_items = list(items)
            active_futures = {}

            # Submit initial batch
            batch_size = min(self.threads, len(pending_items))
            for item in pending_items[:batch_size]:
                f = executor.submit(worker_func, item)
                active_futures[f] = item
            pending_items = pending_items[batch_size:]

            while active_futures and not self.should_stop():
                if not self.wait_if_paused():
                    break

                completed = {f for f in active_futures if f.done()}
                if not completed:
                    import time
                    time.sleep(0.02)
                    continue

                for future in completed:
                    item = active_futures.pop(future)
                    done += 1
                    try:
                        result = future.result()
                        results.append((item, result))
                        if on_result:
                            on_result(item, result, done, total)
                    except Exception:
                        if on_result:
                            on_result(item, None, done, total)

                    if on_progress:
                        on_progress(done, total)

                    if done % 50 == 0:
                        gc.collect()

                # Refill: submit more items to keep pool busy
                while pending_items and len(active_futures) < self.threads:
                    if self.should_stop(): break
                    item = pending_items.pop(0)
                    f = executor.submit(worker_func, item)
                    active_futures[f] = item

        return results


class LogPanel(ctk.CTkTextbox):
    """Thread-safe log panel. Workers push to queue, persistent timer drains.
    Zero self.after() from worker threads -- no Tcl lock contention."""
    def __init__(self, master, **kw):
        kw.setdefault('height', 120)
        kw.setdefault('font', FONT_MONO)
        kw.setdefault('fg_color', '#0a0a0a')
        kw.setdefault('text_color', FG_WHITE)
        kw.setdefault('state', 'disabled')
        kw.setdefault('wrap', 'word')
        super().__init__(master, **kw)
        import queue as _q
        self._q = _q.Queue()
        self._poll()

    _lp_cycle = 0

    def _poll(self):
        """Persistent timer on main thread. Minimal work per cycle."""
        self._lp_cycle += 1
        lines = []
        try:
            for _ in range(10):
                lines.append(self._q.get_nowait())
        except Exception:
            pass
        if lines:
            try:
                self.configure(state='normal')
                self.insert('end', '\n'.join(lines) + '\n')
                if self._lp_cycle % 4 == 0:
                    self.see('end')
                self.configure(state='disabled')
            except Exception:
                pass
        try:
            self.after(1000, self._poll)
        except Exception:
            pass

    def log(self, text, color=None):
        """Thread-safe. Just pushes to queue. No Tcl access."""
        self._q.put(str(text))

    def clear(self):
        """Must be called from main thread only (button click etc)."""
        try:
            self.configure(state='normal')
            self.delete('1.0', 'end')
            self.configure(state='disabled')
        except Exception:
            pass


class LogRedirector(io.TextIOBase):
    """Redirect print() to a LogPanel. Thread-safe via LogPanel's queue."""
    def __init__(self, log_panel):
        self.log = log_panel
    def write(self, text):
        if text.strip():
            self.log.log(text.rstrip())
        return len(text)
    def flush(self):
        pass


class ThrottledWriter:
    """Batches UI writes via a single polling timer. No per-write after() calls.
    Mix into tool frames. Call _tw_init() after widgets are created.
    
    Optimized for performance:
    - 500ms poll interval (reduced UI updates)
    - Max 50 lines per flush (prevents UI freeze)
    - Truncates old buffer if too large
    """

    def _tw_init(self, results_widget, counter_widget, progress_widget):
        self._tw_results = results_widget
        self._tw_counter_w = counter_widget
        self._tw_progress_w = progress_widget
        self._tw_buf = []
        self._tw_lock = threading.Lock()
        self._tw_counter_text = ''
        self._tw_progress_val = 0.0
        self._tw_alive = True
        self._tw_max_lines = 50  # max lines per flush
        self._tw_max_buffer = 500  # max buffer size before truncation
        # single poll timer — runs every 500ms, no per-write scheduling
        self._tw_poll()

    def _tw_poll(self):
        """Single persistent timer that drains the buffer."""
        if not self._tw_alive:
            return
        self._tw_flush_now()
        try:
            self.after(500, self._tw_poll)
        except Exception:
            self._tw_alive = False

    def _tw_flush_now(self):
        with self._tw_lock:
            # Limit lines per flush to prevent UI freeze
            if len(self._tw_buf) > self._tw_max_lines:
                lines = self._tw_buf[-self._tw_max_lines:]  # take last N lines
                self._tw_buf.clear()
            else:
                lines = self._tw_buf[:]
                self._tw_buf.clear()
            counter = self._tw_counter_text
            progress = self._tw_progress_val
        try:
            if lines:
                self._tw_results.configure(state='normal')
                # Limit total textbox content to prevent memory issues
                current_lines = int(self._tw_results.index('end-1c').split('.')[0])
                if current_lines > 2000:
                    # Delete first 500 lines to keep memory low
                    self._tw_results.delete('1.0', '500.0')
                self._tw_results.insert('end', '\n'.join(lines) + '\n')
                self._tw_results.see('end')
                self._tw_results.configure(state='disabled')
            if counter:
                self._tw_counter_w.configure(text=counter)
            self._tw_progress_w.set(progress)
        except Exception:
            pass

    def _tw_write(self, text):
        with self._tw_lock:
            # Truncate buffer if too large to prevent memory issues
            if len(self._tw_buf) > self._tw_max_buffer:
                self._tw_buf = self._tw_buf[-100:]  # keep last 100
            self._tw_buf.append(text)

    def _tw_set_counter(self, text):
        with self._tw_lock:
            self._tw_counter_text = text

    def _tw_set_progress(self, val):
        with self._tw_lock:
            self._tw_progress_val = min(val, 1.0)

    def _tw_stop(self):
        self._tw_alive = False


class ProxyToggle(ctk.CTkFrame):
    """ON/OFF proxy toggle that reads from global settings."""
    def __init__(self, master, **kw):
        super().__init__(master, fg_color='transparent', **kw)
        from app.settings import get_proxy
        self._proxy_on = False
        self.label = ctk.CTkLabel(self, text="Proxy:", font=FONT_SMALL, text_color=FG_DIM)
        self.label.pack(side='left', padx=(0, 4))
        self.switch = ctk.CTkSwitch(self, text="", width=40, onvalue=1, offvalue=0,
                                     command=self._toggle,
                                     progress_color=RED, fg_color='#333')
        self.switch.pack(side='left', padx=(0, 4))
        self.status = ctk.CTkLabel(self, text="OFF", font=FONT_SMALL, text_color=FG_DIM, width=30)
        self.status.pack(side='left')
        # disable if no proxy saved
        if not get_proxy():
            self.switch.configure(state='disabled')
            self.status.configure(text="N/A", text_color='#444')

    def _toggle(self):
        from app.settings import get_proxy
        if self.switch.get() == 1 and get_proxy():
            self._proxy_on = True
            self.status.configure(text="ON", text_color=FG_GREEN)
        else:
            self._proxy_on = False
            self.switch.deselect()
            self.status.configure(text="OFF", text_color=FG_DIM)

    def is_on(self):
        return self._proxy_on

    def refresh(self):
        """Re-check if proxy is saved."""
        from app.settings import get_proxy
        if get_proxy():
            self.switch.configure(state='normal')
        else:
            self.switch.configure(state='disabled')
            self.switch.deselect()
            self._proxy_on = False
            self.status.configure(text="N/A", text_color='#444')


def format_card(line):
    """Normalize cc|mm|yy|cvv — handle yyyy, spaces, etc."""
    parts = line.strip().replace(' ', '').split('|')
    if len(parts) < 4: return None
    cc, mm, yy, cvv = parts[0], parts[1], parts[2], parts[3]
    if len(mm) == 1: mm = '0' + mm
    if len(yy) == 4: yy = yy[2:]
    return cc, mm, yy, cvv


def parse_card_loose(line):
    """Parse card with flexible format: cc only, cc|mm|yy, or cc|mm|yy|cvv."""
    parts = line.strip().replace(' ', '').split('|')
    cc = parts[0] if len(parts) >= 1 else ''
    mm = parts[1] if len(parts) >= 2 else ''
    yy = parts[2] if len(parts) >= 3 else ''
    cvv = parts[3] if len(parts) >= 4 else ''
    if len(mm) == 1: mm = '0' + mm
    if len(yy) == 4: yy = yy[2:]
    return cc, mm, yy, cvv


def luhn_checksum(partial):
    """Compute Luhn check digit for a partial card number (missing last digit)."""
    digits = [int(d) for d in partial]
    # double every second digit from right (since last digit is missing, start from rightmost)
    for i in range(len(digits) - 1, -1, -2):
        digits[i] *= 2
        if digits[i] > 9: digits[i] -= 9
    s = sum(digits)
    return (10 - (s % 10)) % 10


def luhn_generate(bin_prefix, length=16):
    """Generate a valid card number from a BIN prefix using Luhn algorithm."""
    prefix = bin_prefix.replace(' ', '')
    # pad to length-1 with random digits
    while len(prefix) < length - 1:
        prefix += str(random.randint(0, 9))
    prefix = prefix[:length - 1]
    check = luhn_checksum(prefix)
    return prefix + str(check)


def generate_cards(bin_prefix, mm='', yy='', cvv='', quantity=10):
    """Generate multiple cards. Empty mm/yy/cvv = random."""
    cards = []
    for _ in range(quantity):
        cc = luhn_generate(bin_prefix)
        m = mm if mm else f'{random.randint(1,12):02d}'
        y = yy if yy else f'{random.randint(26,35):02d}'
        c = cvv if cvv else f'{random.randint(0,999):03d}'
        cards.append(f'{cc}|{m}|{y}|{c}')
    return cards


def load_file_dialog(title="Select file", filetypes=(("Text files", "*.txt"), ("All files", "*.*"))):
    """Open file picker, return list of stripped lines."""
    path = filedialog.askopenfilename(title=title, filetypes=filetypes)
    if not path: return []
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        return [l.strip() for l in f if l.strip()]


def make_red_button(master, text, command=None, **kw):
    kw.setdefault('width', BTN_WIDTH)
    kw.setdefault('height', BTN_HEIGHT)
    return ctk.CTkButton(master, text=text, command=command,
                         fg_color=RED, hover_color=RED_HOVER,
                         font=FONT_MEDIUM, corner_radius=BTN_RADIUS, **kw)


def make_button(master, text, command=None, **kw):
    """Secondary/gray button."""
    kw.setdefault('width', BTN_WIDTH)
    kw.setdefault('height', BTN_HEIGHT)
    return ctk.CTkButton(master, text=text, command=command,
                         fg_color='#1e1e1e', hover_color=BG_HOVER,
                         border_width=1, border_color=BORDER,
                         font=FONT, corner_radius=BTN_RADIUS, **kw)


def make_entry(master, placeholder='', **kw):
    kw.setdefault('height', 36)
    return ctk.CTkEntry(master, placeholder_text=placeholder, font=FONT,
                        fg_color=BG_INPUT, border_color=BORDER, border_width=1,
                        corner_radius=6, **kw)


def make_label(master, text, **kw):
    kw.setdefault('font', FONT)
    kw.setdefault('text_color', FG_WHITE)
    return ctk.CTkLabel(master, text=text, **kw)


def make_card(master, **kw):
    """A section card with subtle border and rounded corners."""
    kw.setdefault('fg_color', BG_CARD)
    kw.setdefault('corner_radius', CARD_RADIUS)
    kw.setdefault('border_width', 1)
    kw.setdefault('border_color', BORDER)
    return ctk.CTkFrame(master, **kw)


def make_results_box(master, **kw):
    """Styled results textbox."""
    kw.setdefault('font', FONT_MONO)
    kw.setdefault('fg_color', '#080808')
    kw.setdefault('text_color', FG_WHITE)
    kw.setdefault('state', 'disabled')
    kw.setdefault('corner_radius', 8)
    kw.setdefault('border_width', 1)
    kw.setdefault('border_color', BORDER)
    return ctk.CTkTextbox(master, **kw)
