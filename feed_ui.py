from tkinter import ttk, messagebox
import tkinter as tk
import datetime as dt
import threading

MAX_LINES = 200

class MonitorUI:
    def __init__(self, root, panel, series_ticker, dada):
        self.panel = panel
        self.root = root
        self.series_ticker = series_ticker
        self.dada = dada
        self.refresh_ui_thread = threading.Event()
        self.refresh_ui_running = False
        self._avg_60s_data = None
        self._last_60s_windowed_average_15min = None
        self._market_ticker = None
        self._strike = None
        self._close_time = None
        self._yes_ask = None
        self._yes_bid = None
        self._spot = None
        self.tab_a = None
        self.tab_b = None

        self._yes_chance = None
        self._side = None
        self._count = None
        self._limit = None
        self._vol_1m = None
        self._drift = None
        self._win_rate = None

        self._text_lock = threading.Lock()
        self.build_ui()

    def build_ui(self):
       # self.build_layout()
        self.build_market_metrics()
        self.build_estimator_ui()
        self.build_last_order_view_ui()
        self.build_machine_text_box_ui()

    #def build_layout(self):
    #    notebook = ttk.Notebook(self.panel)
    #    notebook.pack(fill="both", expand=True)
    #    self.tab_a = ttk.Frame(notebook, padding=10)
    #    self.tab_b= ttk.Frame(notebook, padding=10)
    #    notebook.add(self.tab_a, text="Monitor")
    #    notebook.add(self.tab_b, text="Log")

    def build_market_metrics(self):
        frame = ttk.LabelFrame(self.panel, text=f'{self.series_ticker} Socket Data', padding=10)
        frame.pack(fill='x', pady=5)

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Current spot: ').pack(side='left')
        self.current_value = ttk.Label(row, text='None')
        self.current_value.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Benchmark 60s: ').pack(side='left')
        self.benchmark_60s = ttk.Label(row, text='None')
        self.benchmark_60s.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Strike: ').pack(side='left')
        self.strike = ttk.Label(row, text='None')
        self.strike.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Avg 60s: ').pack(side='left')
        self.current_avg_60s = ttk.Label(row, text='None')
        self.current_avg_60s.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Yes bid: ').pack(side='left')
        self.yes_bid_dollars = ttk.Label(row, text='None')
        self.yes_bid_dollars.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Yes ask: ').pack(side='left')
        self.yes_ask_dollars = ttk.Label(row, text='None')
        self.yes_ask_dollars.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Close time: ').pack(side='left')
        self.close_time = ttk.Label(row, text='None')
        self.close_time.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Current market ticker: ').pack(side='left')
        self.market_ticker = ttk.Label(row, text='None')
        self.market_ticker.pack(side='left')
    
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

        #row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        #ttk.Label(row, text='Last log: ').pack(side='left')
        #self.last_log = ttk.Label(row, text='')
        #self.last_log.pack(side='left')

        row = ttk.Frame(self.panel); row.pack(fill='x', pady=(6, 2))
        
        self.force_sell_button = ttk.Button(row, text='Attempt sell all', command=self.force_sell)
        self.force_sell_button.pack(side='left')
        self.force_sell_button.configure(state='disabled')

    def force_sell(self):
        try:
            self.dada.dada.gambling_puppy.force_sell
        except Exception as exc:
            messagebox.showinfo('Error:', str(exc)) 

    def build_machine_text_box_ui(self):
        frame = ttk.LabelFrame(self.panel, text='Machine', padding=10)
        frame.pack(fill='both', pady=7)
        row = ttk.Frame(frame); row.pack(fill='both')
        self.app_text = tk.Text(row, height=12)
        self.app_text.pack(fill='both', expand=True)

    def write_to_machine(self, text):
        line = f'[{dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")}] {text}\n'

        def _update():
            #self.app_text.configure(state='normal')
            self.app_text.insert('1.0', line)

            line_count = int(self.app_text.index('end-1c').split('.')[0])
            if line_count > MAX_LINES:
                self.app_text.delete(f'{MAX_LINES + 1}.0', 'end')

            #self.app_text.configure(state='disabled')

        with self._text_lock:
            self.root.after(0,lambda:_update())

        