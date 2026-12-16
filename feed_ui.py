from tkinter import ttk
import logging
import threading

class MonitorUI:
    def __init__(self, root, panel, series_ticker, dada):
        self.panel = panel
        self.root = root
        self.series_ticker = series_ticker
        self.dada = dada
        self.refresh_ui_thread = threading.Event()
        self.refresh_ui_running = False
        self.build_ui()
        self.start_refresh_ui(1)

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
        self.current_value.config(text=f'{dada.current_spot_str}')
        self.current_avg_60s.config(text=f'{dada.avg_60s_data_str}')
        self.yes_bid_dollars.config(text=f'{dada.yes_bid_dollars_str}')
        self.yes_ask_dollars.config(text=f'{dada.yes_ask_dollars_str}')
        self.market_ticker.config(text=f'{dada.current_market_ticker}')
        self.close_time.config(text=f'{dada.close_time_str}')
        self.strike.config(text=f'{dada.strike_str}')
        self.benchmark_60s.config(text=f'{dada.benchmark_60s_str}')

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