from tkinter import ttk
import tkinter as tk
import datetime as dt
import logging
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
        self._vol_1m = None
        self._side = None
        self._count = None
        self._limit = None
        self.build_ui()

    def build_ui(self):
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
        ttk.Label(row, text='Estimated yes chance: ').pack(side='left')
        self.yes_chance = ttk.Label(row, text='')
        self.yes_chance.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=5)
        self.last_updated_label = ttk.Label(row, text='Last updated: -')
        self.last_updated_label.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='1M vol: ').pack(side='left')
        self.vol_1m = ttk.Label(row, text='')
        self.vol_1m.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Side: ').pack(side='left')
        self.side = ttk.Label(row, text='')
        self.side.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Count: ').pack(side='left')
        self.count = ttk.Label(row, text='')
        self.count.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Limit: ').pack(side='left')
        self.limit = ttk.Label(row, text='')
        self.limit.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        self.force_sell_button = ttk.Button(row, text='Attempt sell all', command=self.dada.force_sell)
        self.force_sell_button.pack(side='right')
        self.force_sell_button.configure(state='disabled')

    def write_to_machine(self, text):
        line = f'[{dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")}] {text}\n'

        def _update():
            self.app_text.configure(state='normal')
            self.app_text.insert('1.0', line)

            line_count = int(self.app_text.index('end-1c').split('.')[0])
            if line_count > MAX_LINES:
                self.app_text.delete(f'{MAX_LINES + 1}.0', 'end')

            self.app_text.configure(state='disabled')

        self.root.after(0,lambda:_update())

        