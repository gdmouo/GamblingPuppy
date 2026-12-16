from tkinter import ttk
import tkinter as tk
import datetime as dt
import logging
import threading

class GamblingPuppyUI:
    def __init__(self, root, panel, series_ticker, dada):
        self.panel = panel
        self.root = root
        self.series_ticker = series_ticker
        self.dada = dada
        self.refresh_ui_thread = threading.Event()
        self.refresh_ui_running = False
        self.build_ui()

        self.start_refresh_ui(2.5)

    def build_ui(self):
        self.build_last_order_view_ui()
        self.build_machine_text_box_ui()

    def build_machine_text_box_ui(self):
        
        frame = ttk.LabelFrame(self.panel, text='Machine', padding=10)
        frame.pack(fill='x', pady=7)
        row = ttk.Frame(frame); row.pack(fill='x')
        self.app_text = tk.Text(row, height=70)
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

    def clear_program_order_display(self):
        self.side.config(text="")
        self.count.config(text="")
        self.limit.config(text="")
        self.force_sell_button.configure(state='disabled')

    def write_to_machine(self, text):
        self.app_text.configure(state='normal')
        self.app_text.insert(1.0, f'[{dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")}] {text}\n')
        self.app_text.configure(state='disabled')

    def refresh_ui_loop(self, interval):
        try:
            self.refresh_ui()
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)

        while not self.refresh_ui_thread.wait(interval):
            try:
                self.refresh_ui()
            except Exception:
                continue
            continue
        
    def refresh_ui(self):
        dada = self.dada
        if not dada:
            raise Exception()
        
        self.yes_chance.config(text=f'{dada.yes_estimate}')
        self.vol_1m.config(text=f'{dada.vol_1m}')

        if dada.last_order is not None:
            last_order = dada.last_order
            self.side.config(text=f'{last_order['side']}')
            self.limit.config(text=f'{last_order['limit']}')
            self.count.config(text=f'{last_order['count']}')
            current_state = self.force_sell_button['state'] 
            if current_state == 'disabled':
                self.force_sell_button.configure(state='normal')
        else:
            if current_state == 'normal':
                self.force_sell_button.configure(state='disabled')
        
    def start_refresh_ui(self, interval):
        self.refresh_ui_running = True

        def worker():
            try:
                self.refresh_ui_loop(interval)
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)        
            finally:
                self.refresh_ui_thread.set()
                self.refresh_ui_running = False

        threading.Thread(target=worker, daemon=True).start()