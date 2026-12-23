import threading
from tkinter import messagebox
import logging
import time
import datetime as dt
from datetime import datetime, timezone
from feed_ui import (MonitorUI)
from coinbase_socket import (CoinbaseSocket)
from kalshi_socket import (KalshiSocket)

CBS_INTERVAL = 0.1
KS_INTERVAL = 0.1
API_INTERVAL = 2
UI_INTERVAL = 0.2
WIN_RATE_INTERVAL = 10
MAX_LINES = 200

class Feed:
    def __init__(self, root, panel, series_ticker, login_details, dada):
        self.panel = panel
        self.series_ticker = series_ticker
        self.root = root
        self.dada = dada

        self.ui = MonitorUI(root,panel,series_ticker,self)

        try:
            self.kalshi_api = dada.kalshi_api
            self.portfolio = None

            markets = self.kalshi_api.markets(self.series_ticker)['markets']
            market_data = markets[0]
            market_ticker = market_data['ticker']
            self.current_market_ticker = market_ticker

            self.kalshi_socket = KalshiSocket(series_ticker,login_details,self.current_market_ticker)
            self.coinbase_socket = CoinbaseSocket(series_ticker)
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)

        self.refresh_cbs_data_thread = threading.Event()
        self.refresh_cbs_data_running = False
        self.refresh_ks_data_thread = threading.Event()
        self.refresh_ks_data_running = False

        self.refresh_api_data_thread = threading.Event()
        self.refresh_api_data_running = False

        self.refresh_estimations_thread = threading.Event()
        self.refresh_estimations_running = False

        self.refresh_ui_thread = threading.Event()
        self.refresh_ui_running = False

        self.refresh_win_rate_thread = threading.Event()
        self.refresh_win_rate_running = False

        self.current_spot_str = None
        self.avg_60s_data_str = None
        self.yes_bid_dollars_str = None
        self.yes_ask_dollars_str = None
        self.benchmark_60s_str = None
        self.minutes_remaining_dec = None
        self.benchmark_data = None
        self.win_awaiting_update = True

        self.win_rate = None
   
        self._cbs_lock = threading.Lock()
        self._kbs_lock = threading.Lock()
        self._api_lock = threading.Lock()
        self._ui_lock = threading.Lock()
        self._text_lock = threading.Lock()

        self.yes_estimate_float = None

        self.close_time_str = None
        self.strike_str = None
        self.market_obi_str = None

        self.current_market = None

        self.start_refresh_cbs_data()
        self.start_refresh_ks_data()
        self.start_refresh_api_data()
        self.start_refresh_ui()
        self.start_refresh_win_rate()

    def start_refresh_cbs_data(self, interval=CBS_INTERVAL):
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
        with self._cbs_lock:
            if not self.coinbase_socket:
                return
            data = self.coinbase_socket.market_ticker
            if not data:
                return

            spot = data['price']

            if spot:
                self.current_spot_str = spot

    def start_refresh_ks_data(self, interval=KS_INTERVAL):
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
        with self._kbs_lock:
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
            except Exception as exc: 
                self.avg_60s_data_str = None
                logging.warning('%s metadata: %s', 'Idk', exc)

            try:
                last_60s_windowed_average_15min = data["last_60s_windowed_average_15min"]['value']

                if last_60s_windowed_average_15min:
                    self.benchmark_60s_str = last_60s_windowed_average_15min
            except Exception as exc:
                self.benchmark_60s_str = None

            data = self.kalshi_socket.market_ticker

            if data is not None:
                try:
                    if self.current_market_ticker != data["market_ticker"]:
                        print(self.current_market_ticker)
                        print(data["market_ticker"])
                        raise Exception("Market error")
                    yes_ask_dollars = data.get("yes_ask_dollars", None)
                    self.yes_ask_dollars_str = yes_ask_dollars
                    yes_bid_dollars = data.get("yes_bid_dollars", None)
                    self.yes_bid_dollars_str = yes_bid_dollars
                except Exception as exc:
                    self.yes_ask_dollars_str = None
                    self.yes_bid_dollars_str = None
                    print(str(exc))

    def start_refresh_api_data(self, interval=API_INTERVAL):
        self.refresh_api_data_running = True

        def worker():
            try:
                self.refresh_api_data_loop(interval)
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)
                messagebox.showinfo('Error:', str(exc))          
            finally:
                self.refresh_api_data_thread.set()
                self.refresh_api_data_running = False

        threading.Thread(target=worker, daemon=True).start()

    def refresh_api_data_loop(self, interval):
        kalshi_api = self.dada.kalshi_api

        try:
            self.refresh_api_data(kalshi_api)
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)

        while not self.refresh_api_data_thread.wait(interval):
            try:
                self.refresh_api_data(kalshi_api)
            except Exception:
                continue
            continue
        
    def refresh_api_data(self, kalshi_api):
        with self._api_lock:
            if not kalshi_api:
                print("No kalshi api")
                return

            estimator = self.dada.gambling_puppy.estimator
            try:
                estimator.refresh_volatility()
                estimator.refresh_drift(self.minutes_remaining_dec,self.strike_str,self.current_spot_str)
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)
            
            if self.current_market is None:
                try:
                    markets = kalshi_api.markets(self.series_ticker)['markets']
                    market_data = markets[0]
                    market_ticker = market_data['ticker']
                    close_time_str = market_data.get("close_time", None)
                    close_time = datetime.fromisoformat(
                        close_time_str.replace('Z', '+00:00')
                    )

                    strike_str = market_data.get("floor_strike", None)

                    if market_ticker is None or close_time_str is None or strike_str is None:
                        raise Exception("Market data incomplete.")

                    t = threading.Thread(target=self.kalshi_socket.add_market,
                        args=(market_ticker,),
                        daemon=True,
                    )
                    t.start()

                    self.current_market_ticker = market_ticker
                    self.close_time_str = close_time_str
                    self.strike_str = strike_str
                    self.current_market = {"ticker": market_ticker, "close_time": close_time, "strike": strike_str}
                    self.win_awaiting_update = True
                except Exception as exc:
                    self.current_market_ticker = None
                    self.close_time_str = None
                    self.strike_str = None
                    print(str(exc))
            else:
                close_time = self.current_market["close_time"]
                current_time = datetime.now(timezone.utc)
                minutes_remaining = max(
                    0, (close_time - current_time).total_seconds() / 60
                )
                self.minutes_remaining_dec = minutes_remaining
                if minutes_remaining <= 0:
                    t = threading.Thread(target=self.kalshi_socket.delete_market,
                        args=(self.current_market["ticker"],),
                        daemon=True,
                    )
                    t.start()
                    self.current_market = None

    def refresh_ui_loop(self, interval):
        try:
            self.refresh_ui()
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)
        
        while not self.refresh_ui_thread.wait(interval):
            try:
                self.root.after(
                    0,
                    lambda: self.refresh_ui()
                )
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)
                continue
            continue
    
    def refresh_ui(self):
        with self._ui_lock:
            if self.ui._spot != self.current_spot_str:
                self.ui._spot = self.current_spot_str
                self.ui.current_value.config(text=f'{self.current_spot_str}')
                
            if self.ui._avg_60s_data != self.avg_60s_data_str:
                self.ui._avg_60s_data = self.avg_60s_data_str
                self.ui.current_avg_60s.config(text=f'{self.avg_60s_data_str}')

            if self.ui._last_60s_windowed_average_15min != self.benchmark_60s_str:
                self.ui._last_60s_windowed_average_15min = self.benchmark_60s_str
                self.ui.benchmark_60s.config(text=f'{self.benchmark_60s_str}')

            if self.ui._market_ticker != self.current_market_ticker:
                self.ui._market_ticker = self.current_market_ticker
                self.ui.market_ticker.config(text=f'{self.current_market_ticker}')

            if self.ui._strike != self.strike_str:
                self.ui._strike = self.strike_str
                self.ui.strike.config(text=f'{self.strike_str}')

            if self.ui._close_time != self.close_time_str:
                self.ui._close_time = self.close_time_str
                self.ui.close_time.config(text=f'{self.close_time_str}')

            if self.ui._yes_ask != self.yes_ask_dollars_str:
                self.ui._yes_ask = self.yes_ask_dollars_str
                self.ui.yes_ask_dollars.config(text=f'{self.yes_ask_dollars_str}')

            if self.ui._yes_bid != self.yes_bid_dollars_str:
                self.ui._yes_bid = self.yes_bid_dollars_str
                self.ui.yes_bid_dollars.config(text=f'{self.yes_bid_dollars_str}')

            if self.ui._yes_chance != self.dada.gambling_puppy.yes_estimate:
                self.ui._yes_chance = self.dada.gambling_puppy.yes_estimate
                self.ui.yes_chance.config(text=f'{self.dada.gambling_puppy.yes_estimate}')

            if self.dada.gambling_puppy.last_order is not None:
                last_order = self.dada.gambling_puppy.last_order
                side = last_order["side"]
                if self.ui._side != side:
                    self.ui._side = side
                    self.ui.side.config(text=f'{side}')
                limit = last_order["limit"]
                if self.ui._limit != limit:
                    self.ui._limit = limit
                    self.ui.limit.config(text=f'{limit}')
                count = last_order["count"]
                if self.ui._count != count:
                    self.ui._count = count
                    self.ui.count.config(text=f'{count}')
            else:
                if self.ui._side != None:
                    self.ui._side = None
                    self.ui.side.config(text=f'{None}')
                if self.ui._limit != None:
                    self.ui._limit = None
                    self.ui.limit.config(text=f'{None}')
                if self.ui._count != None:
                    self.ui._count = None
                    self.ui.count.config(text=f'{None}')

            if self.ui._vol_1m != self.dada.gambling_puppy.estimator.vol_1m:
                self.ui._vol_1m = self.dada.gambling_puppy.estimator.vol_1m
                self.ui.vol_1m.config(text=f'{self.dada.gambling_puppy.estimator.vol_1m}')

            if self.ui._drift != self.dada.gambling_puppy.estimator.drift:
                self.ui._drift = self.dada.gambling_puppy.estimator.drift
                self.ui.drift.config(text=f'{self.dada.gambling_puppy.estimator.drift}')

            if self.ui._win_rate != self.win_rate:
                self.ui._win_rate = self.win_rate
                self.ui.win_rate.config(text=f'{self.win_rate}')

    def start_refresh_ui(self, interval=UI_INTERVAL):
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

    def refresh_win_rate(self):
        if self.win_awaiting_update == False:
            return
        
        self.win_awaiting_update = False
        
        try:
            orders = self.dada.gambling_puppy.machine_memory.get_file_data(True)
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)  

        if len(orders) <= 1:
            self._win_rate_refreshed_at = time.monotonic()
            return

        order_count = 0
        win_count = 0

        for order in orders:
            try:
                outcome = order.get("outcome",None)
                if outcome is None:
                    result = self.dada.kalshi_api.market(order['market_ticker']).get("result")
                    if (result == "yes" or result == "no"):
                        order_count += 1
                        order.update({"outcome": str(result)})
                        if order['side'] == result:
                            win_count += 1
                        self.dada.gambling_puppy.machine_memory.save_to_file(orders)
                    else:
                        if order['market_ticker'] != self.current_market_ticker:
                            self.win_awaiting_update = True
                            print("Jcd")
                else:
                    order_count += 1
                    if order['side'] == outcome:
                        win_count += 1
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)  
                return
            
            #result = self.dada.kalshi_api.market(order['market_ticker']).get("result")
            #if (result == "yes" or result == "no"):
             #   order_count += 1
            #    if order['side'] == result:
             #       win_count += 1

        win_rate = win_count/order_count
        self.win_rate = win_rate

    def start_refresh_win_rate(self, interval=WIN_RATE_INTERVAL):
        self.refresh_win_rate_running = True

        def worker():
            try:
                self.refresh_win_rate_loop(interval)
            except Exception as exc: 
                logging.warning('%s metadata: %s', 'Idk', exc)     
            finally:
                self.refresh_win_rate_thread.set()
                self.refresh_win_rate_running = False

        threading.Thread(target=worker, daemon=True).start()

    def refresh_win_rate_loop(self, interval):
        try:
            self.refresh_win_rate()
        except Exception as exc:
            logging.warning('%s metadata: %s', 'Idk', exc)

        while not self.refresh_win_rate_thread.wait(interval):
            try:
                self.refresh_win_rate()
            except Exception as exc:
                logging.warning('%s metadata: %s', 'Idk', exc)
                continue
            continue

    def write_to_machine(self, text):
        line = f'[{dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")}] {text}\n'

        def _update():
            self.ui.app_text.configure(state='normal')
            self.ui.app_text.insert('1.0', line)

            #self.ui.last_log.config(text=f'{text}')

            line_count = int(self.ui.app_text.index('end-1c').split('.')[0])
            if line_count > MAX_LINES:
                self.ui.app_text.delete(f'{MAX_LINES + 1}.0', 'end')

            self.ui.app_text.configure(state='disabled')

        with self._text_lock:
            self.root.after(0,lambda:_update())
