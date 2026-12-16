from tkinter import ttk

class MachineUI:
    def __init__(self, root, panel, series_ticker, parent_app):
        self.panel = panel
        self.root = root
        self.series_ticker = series_ticker
        self.parent_app = parent_app
        self.build_ui()

    def build_ui(self):
        self.build_market_metrics()

    def build_market_metrics(self):
        frame = ttk.LabelFrame(self.panel, text=f'{self.series_ticker} Socket Data', padding=10)
        frame.pack(fill='x', pady=5)

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Current spot: ').pack(side='left')
        self.current_value = ttk.Label(row, text='')
        self.current_value.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Avg 60s: ').pack(side='left')
        self.current_avg_60s = ttk.Label(row, text='')
        self.current_avg_60s.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Yes bid: ').pack(side='left')
        self.yes_bid_dollars = ttk.Label(row, text='')
        self.yes_bid_dollars.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Yes ask: ').pack(side='left')
        self.yes_ask_dollars = ttk.Label(row, text='')
        self.yes_ask_dollars.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Current market ticker: ').pack(side='left')
        self.market_ticker = ttk.Label(row, text='')
        self.market_ticker.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Close time: ').pack(side='left')
        self.close_time = ttk.Label(row, text='')
        self.close_time.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Strike: ').pack(side='left')
        self.strike = ttk.Label(row, text='')
        self.strike.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Benchmark 60s: ').pack(side='left')
        self.benchmark_60s = ttk.Label(row, text='')
        self.benchmark_60s.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='Yes chance: ').pack(side='left')
        self.yes_chance = ttk.Label(row, text='')
        self.yes_chance.pack(side='left')

        row = ttk.Frame(frame); row.pack(fill='x', pady=(6, 2))
        ttk.Label(row, text='1M vol: ').pack(side='left')
        self.vol_1m = ttk.Label(row, text='')
        self.vol_1m.pack(side='left')