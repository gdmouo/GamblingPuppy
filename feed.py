import threading
from tkinter import messagebox
import logging
from feed_ui import (MonitorUI)
from coinbase_socket import (CoinbaseSocket)
from kalshi_socket import (KalshiSocket)

class Feed:
    def __init__(self, root, panel, series_ticker, login_details, dada):
        self.panel = panel
        self.series_ticker = series_ticker
        self.root = root
        self.ui = MonitorUI(root,panel,series_ticker,self)

        self.kalshi_socket = KalshiSocket(series_ticker,login_details)
        self.coinbase_socket = CoinbaseSocket(series_ticker)
        self.refresh_cbs_data_thread = threading.Event()
        self.refresh_cbs_data_running = False
        self.refresh_ks_data_thread = threading.Event()
        self.refresh_ks_data_running = False

        self.refresh_api_data_thread = threading.Event()
        self.refresh_api_data_running = False

        self.refresh_estimations_thread = threading.Event()
        self.refresh_estimations_running = False

        self.current_spot_str = None
        self.avg_60s_data_str = None
        self.yes_bid_dollars_str = None
        self.yes_ask_dollars_str = None
        self.current_market_ticker = None
        self.benchmark_60s_str = None
        self.minutes_remaining_dec = None
        self.benchmark_data = None

        self.yes_estimate_float = None

        self.close_time_str = None
        self.strike_str = None
        self.market_obi_str = None

        self.dada = dada
        self.kalshi_api = dada.dada.kalshi_api
        self.portfolio = None

        self.start_refresh_cbs_data()
        self.start_refresh_ks_data()
        self.start_refresh_api_data()

    def refresh_cbs_data_loop(self, interval):
        try:
            self.refresh_cbs_data()
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)

        while not self.refresh_cbs_data_thread.wait(interval):
            try:
                self.refresh_cbs_data()
            except Exception:
                continue
            continue

    def refresh_cbs_data(self):
        if not self.coinbase_socket:
            return
        data = self.coinbase_socket.market_ticker
        if not data:
            return

        spot = data['price']

        if spot:
            self.current_spot_str = spot
            if self.ui.current_value.cget("text") != spot:
                self.root.after(
                    0,
                    lambda s=spot: (
                        self.ui.current_value.config(text=f'{s}')
                    ),
                )
   
    def start_refresh_cbs_data(self, interval=0.1):
        self.refresh_cbs_data_running = True

        def worker():
            try:
                self.refresh_cbs_data_loop(interval)
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)        
            finally:
                self.refresh_cbs_data_thread.set()
                self.refresh_cbs_data_running = False

        threading.Thread(target=worker, daemon=True).start()

    def refresh_ks_data_loop(self, interval):
        try:
            self.refresh_ks_data()
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)
        
        while not self.refresh_ks_data_thread.wait(interval):
            try:
                self.refresh_ks_data()
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)
                continue
            continue
    
    def refresh_ks_data(self):
        if not self.kalshi_socket:
            return
        data = self.kalshi_socket.crypto_benchmark
        if not data:
            return

        self.benchmark_data = data

        try:
            avg_60s_data = data["avg_60s_data"]['value']

            if avg_60s_data:
                self.avg_60s_data_str = avg_60s_data
                if self.ui._avg_60s_data != avg_60s_data:
                    self.ui._avg_60s_data = avg_60s_data
                    self.root.after(
                        0,
                        lambda s=avg_60s_data: (
                            self.ui.current_avg_60s.config(text=f'{s}')
                        ),
                    )
        except Exception as exc: 
            self.avg_60s_data_str = None
            logging.warning('%s metadata: %s', 'Idk', exc)

        try:
            last_60s_windowed_average_15min = data["last_60s_windowed_average_15min"]['value']

            if last_60s_windowed_average_15min:
                self.benchmark_60s_str = last_60s_windowed_average_15min
                if self.ui._last_60s_windowed_average_15min != last_60s_windowed_average_15min:
                    self.ui._last_60s_windowed_average_15min = last_60s_windowed_average_15min
                    self.root.after(
                        0,
                        lambda s=last_60s_windowed_average_15min: (
                            self.ui.benchmark_60s.config(text=f'{s}')
                        ),
                    )
        except Exception as exc:
            self.benchmark_60s_str = None

        data = self.kalshi_socket.market_ticker

    def start_refresh_ks_data(self, interval=0.1):
        self.refresh_socket_data_running = True

        def worker():
            try:
                self.refresh_ks_data_loop(interval)
            except Exception as exc: 
                logging.warning('%s metadata: %s', 'Idk', exc)        
            finally:
                self.refresh_ks_data_thread.set()
                self.refresh_ks_data_running = False

        threading.Thread(target=worker, daemon=True).start()

    def refresh_api_data_loop(self, interval):
        kalshi_api = self.dada.dada.kalshi_api

        try:
            self.refresh_api_data(kalshi_api)
        except Exception as exc:
            print(str(exc))

        while not self.refresh_api_data_thread.wait(interval):
            try:
                self.refresh_api_data(kalshi_api)
            except Exception:
                continue
            continue
        
    def refresh_api_data(self, kalshi_api):
        if not kalshi_api:
            return

        try:
            markets = kalshi_api.markets(self.series_ticker)['markets']
            market_data = markets[0]
            market_ticker = market_data['ticker']
            self.current_market_ticker = market_ticker
            if self.ui._market_ticker != market_ticker:
                self.ui._market_ticker = market_ticker
                self.root.after(
                    0,
                    lambda s=market_ticker: (
                        self.ui.market_ticker.config(text=f'{s}')
                    ),
                )
        except Exception as exc:
            print(str(exc))
            self.current_market_ticker = None

        if market_data:
            try:
                strike_str = market_data.get("floor_strike", None)
                self.strike_str = strike_str
                if self.ui._strike != strike_str:
                    self.ui._strike = strike_str
                    self.root.after(
                        0,
                        lambda s=strike_str: (
                            self.ui.strike.config(text=f'{s}')
                        ),
                    )
            except Exception as exc:
                print(str(exc))
            try:
                close_time_str = market_data.get("close_time", None)
                self.close_time_str = close_time_str
                if self.ui._close_time != close_time_str:
                    self.ui._close_time = close_time_str
                    self.root.after(
                        0,
                        lambda s=close_time_str: (
                            self.ui.close_time.config(text=f'{s}')
                        ),
                    )
            except Exception as exc:
                print(str(exc))
            try:
                yes_ask_dollars = market_data.get("yes_ask_dollars", None)
                self.yes_ask_dollars_str = yes_ask_dollars
                if self.ui._yes_ask != yes_ask_dollars:
                    self.ui._yes_ask = yes_ask_dollars
                    self.root.after(
                        0,
                        lambda s=yes_ask_dollars: (
                            self.ui.yes_ask_dollars.config(text=f'{s}')
                        ),
                    )
                yes_bid_dollars = market_data.get("yes_bid_dollars", None)
                self.yes_bid_dollars_str = yes_bid_dollars
                if self.ui._yes_bid != yes_bid_dollars:
                    self.ui._yes_bid = yes_bid_dollars
                    self.root.after(
                        0,
                        lambda s=yes_bid_dollars: (
                            self.ui.yes_bid_dollars.config(text=f'{s}')
                        ),
                    )
            except Exception as exc:
                print(str(exc))
        
    def start_refresh_api_data(self, interval=2):
        self.refresh_api_data_running = True

        def worker():
            try:
                self.refresh_api_data_loop(interval)
            except Exception as exc:
                messagebox.showinfo('Error:', str(exc))          
            finally:
                self.refresh_api_data_thread.set()
                self.refresh_api_data_running = False

        threading.Thread(target=worker, daemon=True).start()
