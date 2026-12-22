from tkinter import ttk
import tkinter as tk
import datetime as dt
import threading

MAX_LINES = 200  # or 300-500 depending on how much history you want

class GamblingPuppyUI:
    def __init__(self, root, panel, series_ticker, dada):
        self.panel = panel
        self.root = root
        self.series_ticker = series_ticker
        self.dada = dada
        self.refresh_ui_thread = threading.Event()
        self.refresh_ui_running = False
        self._yes_chance = None
        self._side = None
        self._count = None
        self._limit = None
        self._vol_1m = None
        self._drift = None
        self._win_rate = None
        self.build_ui()
        self._text_lock = threading.Lock()

    def build_ui(self):
        self.build_estimator_ui()
        self.build_last_order_view_ui()
        self.build_machine_text_box_ui()

    def build_machine_text_box_ui(self):
        frame = ttk.LabelFrame(self.panel, text='Machine', padding=10)
        frame.pack(fill='both', pady=7)
        row = ttk.Frame(frame); row.pack(fill='both')
        self.app_text = tk.Text(row, height=12)
        self.app_text.pack(fill='both', expand=True)

    def build_last_order_view_ui(self):
        frame = ttk.LabelFrame(self.panel, text='Position', padding=10)
        frame.pack(fill='x', pady=5)

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Side: ').pack(side='left')
        self.side = ttk.Label(row, text='None')
        self.side.pack(side='left')

        ttk.Label(row, text='|').pack(side='left')

        ttk.Label(row, text='Count: ').pack(side='left')
        self.count = ttk.Label(row, text='None')
        self.count.pack(side='left')

        ttk.Label(row, text='|').pack(side='left')

        ttk.Label(row, text='Limit: ').pack(side='left')
        self.limit = ttk.Label(row, text='None')
        self.limit.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Win rate: ').pack(side='left')
        self.win_rate = ttk.Label(row, text='None')
        self.win_rate.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        self.force_sell_button = ttk.Button(row, text='Attempt sell all', command=self.dada.force_sell)
        self.force_sell_button.pack(side='right')
        self.force_sell_button.configure(state='disabled')

    def build_estimator_ui(self):
        frame = ttk.LabelFrame(self.panel, text='Estimator', padding=10)
        frame.pack(fill='x', pady=5)

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Estimated yes chance: ').pack(side='left')
        self.yes_chance = ttk.Label(row, text='None')
        self.yes_chance.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Vol (last hr; 1m samps): ').pack(side='left')
        self.vol_1m = ttk.Label(row, text='None')
        self.vol_1m.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Drift (last 24hr; 1m samps): ').pack(side='left')
        self.drift = ttk.Label(row, text='None')
        self.drift.pack(side='left')

    def write_to_machine(self, text):
        line = f'[{dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")}] {text}\n'

        def _update():
            self.app_text.configure(state='normal')
            self.app_text.insert('1.0', line)

            line_count = int(self.app_text.index('end-1c').split('.')[0])
            if line_count > MAX_LINES:
                self.app_text.delete(f'{MAX_LINES + 1}.0', 'end')

            self.app_text.configure(state='disabled')

        with self._text_lock:
            self.root.after(0,lambda:_update())

        