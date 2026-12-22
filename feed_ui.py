from tkinter import ttk
import threading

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
        self.build_ui()

    def build_ui(self):
        self.build_market_metrics()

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