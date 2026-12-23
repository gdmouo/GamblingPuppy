import json
import time
from decimal import Decimal
import numpy as np
import threading
from collections import deque
from coinbase_api import (CoinbaseAPI)

SECONDS_IN_DAY = 86400
SECONDS_IN_HOUR = 3600
HOURS_IN_YEAR = 8760
DEFAULT_MC_SIMS = 25_000
VOL_REFRESH_SECONDS = 60
DRIFT_REFRESH_SECONDS = 60
EWMA_DECAY_FACTOR = 0.94
DRIFT_MAX_CLOSES = 1440

class WinEstimator:
    def __init__(self, series):
        self.series = series
        self.coinbase_api = CoinbaseAPI(series)
        self._volatility_lock = threading.Lock()
        self._volatility_refreshed_at = float("-inf")
        self._drift_refreshed_at = float("-inf")
        self.closes = None
        self.log_returns = None
        self._closes_24 = deque()
        self._closes = deque()
        self.vol_1m = None
        self.drift = None

        self._estimate_lock = threading.Lock()
        self._drift_lock = threading.Lock()

    def refresh_volatility(self):
        with self._volatility_lock:
            if time.monotonic() - self._volatility_refreshed_at < VOL_REFRESH_SECONDS:
                return

            if len(self._closes) <= 0:
                closes = np.asarray(
                    self.coinbase_api.get_raw_candles(lookback_hours=1),
                    dtype=float,
                )
                for close in closes:
                    self._closes.append(close)
            else:
                closes = np.asarray(
                    self.coinbase_api.get_raw_candle(),
                    dtype=float,
                )
                for close in closes:
                    self._closes.popleft()
                    self._closes.append(close)

            closes = np.array(self._closes)

            if closes.ndim != 1 or closes.size < 2:
                raise RuntimeError("Not enough historical candles")
            if not np.all(np.isfinite(closes) & (closes > 0)):
                raise RuntimeError("Invalid candle prices")

            returns = np.diff(np.log(closes))
            weights = EWMA_DECAY_FACTOR ** np.arange(returns.size - 1, -1, -1)
            volatility = np.sqrt(np.average(returns**2, weights=weights))
            if not np.isfinite(volatility) or volatility <= 0:
                raise RuntimeError("Invalid volatility")

            self.closes = closes
            self.log_returns = returns
            self.vol_1m = volatility
            self._volatility_refreshed_at = time.monotonic()

    def refresh_drift(self, minutes_to_close, strike, current_price):
        minute_float = float(minutes_to_close)
        strike_float = float(strike)
        price_float = float(current_price)

        if minute_float <= 0:
            raise RuntimeError("Market has closed")
        if price_float <= 0 or strike_float <= 0:
            raise ValueError("Price and strike must be positive")

        with self._drift_lock:
            if time.monotonic() - self._drift_refreshed_at < DRIFT_REFRESH_SECONDS:
                return

            vol_1m = float(getattr(self, "vol_1m", 0.0) or 0.0)
            if not np.isfinite(vol_1m) or vol_1m <= 0:
                raise RuntimeError("Invalid vol_1m")

            if len(self._closes_24) == 0:
                raw = np.asarray(self.coinbase_api.get_raw_candles(lookback_hours=24), dtype=float).ravel()
                if raw.size < 2 or not np.all(np.isfinite(raw) & (raw > 0)):
                    raise RuntimeError("Invalid initial historical candles")
                self._closes_24.clear()
                self._closes_24.extend(raw.tolist())
            else:
                raw = np.asarray(self.coinbase_api.get_raw_candle(), dtype=float).ravel()
                if raw.size == 0 or not np.all(np.isfinite(raw) & (raw > 0)):
                    raise RuntimeError("Invalid candle price")
                for close in raw.tolist():
                    if len(self._closes_24) >= DRIFT_MAX_CLOSES:  # cap if needed, or keep maxlen on deque
                        self._closes_24.popleft()
                    self._closes_24.append(close)

            closes = np.fromiter(self._closes_24, dtype=float, count=len(self._closes_24))
            if closes.size < 2:
                raise RuntimeError("Not enough historical candles")

            returns = np.diff(np.log(closes))
            returns = returns[np.isfinite(returns)]
            self.log_returns = returns

            raw_mu = float(np.mean(returns)) if returns.size >= 10 else 0.0
            shrink = 0.25
            max_mu_1m = 0.25 * vol_1m
            self.drift = float(np.clip(shrink * raw_mu, -max_mu_1m, max_mu_1m))
            self._drift_refreshed_at = time.monotonic()


    def prob_historical(self, minutes_to_close, strike, benchmark):
        with self._estimate_lock:
            frame = json.loads(benchmark["data"])
            price = Decimal(frame["value"])

            end = int(time.time()) // 60 * 60
            start = end - HOURS_IN_YEAR/12 * SECONDS_IN_HOUR
            start = (start // SECONDS_IN_DAY) * SECONDS_IN_DAY

            start_key = str(start)
            coinbase_api = self.coinbase_api
            result = coinbase_api.daily_candles.get(start_key)

            if result is None:
                entries = coinbase_api.get_candles_lookahead(start,SECONDS_IN_DAY,HOURS_IN_YEAR/12)
                dict_update = {item["time"]: item for item in entries}
                coinbase_api.daily_candles = coinbase_api.daily_candles | dict_update
                coinbase_api.save_candles(coinbase_api.daily_candles, coinbase_api.daily_candle_memory)

            daily_candles_month_to_now = {k: v for k, v in coinbase_api.daily_candles.items() if Decimal(v['low']) <= price <= Decimal(v['high'])}
            minutes_with_price = {}

            for day in daily_candles_month_to_now.values(): 
                start = int(day['time'])
                start_key = str(start)
                result = coinbase_api.hourly_candles.get(start_key)
                
                if result is None:
                    entries = coinbase_api.get_candles_lookahead(start,SECONDS_IN_HOUR,24)
                    dict_update = {item["time"]: item for item in entries}
                    coinbase_api.hourly_candles = coinbase_api.hourly_candles | dict_update
                    coinbase_api.save_candles(coinbase_api.hourly_candles, coinbase_api.hourly_candles_memory)

                hourly_candles_in_day = {k: v for k, v in coinbase_api.hourly_candles.items() if Decimal(v['low']) <= price <= Decimal(v['high'])}

                for hour in hourly_candles_in_day.values():
                    start = int(hour['time'])
                    start_key = str(start)

                    result = coinbase_api.minute_candles.get(start_key)

                    if result is None:
                        entries = coinbase_api.get_candles_lookahead(start,60,1)
                        dict_update = {item["time"]: item for item in entries}
                        coinbase_api.minute_candles = coinbase_api.minute_candles | dict_update
                        coinbase_api.save_candles(coinbase_api.minute_candles, coinbase_api.minute_candle_memory)

                    minute_candles_in_hour = {k: v for k, v in coinbase_api.minute_candles.items() if Decimal(v['low']) <= price <= Decimal(v['high'])}
                    minutes_with_price = minutes_with_price | minute_candles_in_hour

            count = 0
            win_count = 0

            lookahead = int(minutes_to_close) * 60

            for minute in minutes_with_price.values():
                count+=1
                try:
                    key = str(int(int(minute['time']) + lookahead))
                    result = coinbase_api.minute_candles.get(key)
                    if result is None:
                        result = coinbase_api.get_candle_lookahead(int(minute['time']),60,lookahead)
                        coinbase_api.minute_candles[result['time']] = result
                except Exception:
                    count-= 1
                    continue
                low = Decimal(str(result['low']))
                high = Decimal(str(result['high']))
                start = Decimal(str(result['start']))
                close = Decimal(str(result['close']))
                est_avg = (low + high + start + close)/4
                if est_avg >= strike:
                    win_count+= 1

            coinbase_api.save_candles(coinbase_api.minute_candles, coinbase_api.minute_candle_memory)
        
            try:
                probability = Decimal(win_count)/Decimal(count)
                return float(probability)
            except Exception:
                return 0

    def get_mixed_estimate(self, params):
        estimation_methods = params['estimation_methods']
        strike = params['strike']
        benchmark = params['benchmark']
        minutes_remaining = params['minutes_remaining']

        total = float(0)
        count = 0

        for e in estimation_methods:
            try:
                match e:
                    case 'Historical':
                        estimate = self.prob_historical(minutes_remaining, strike, benchmark)
                    case _:
                        raise ValueError(f"Unknown estimation method: {e}")

                if estimate is None:
                    return None

                total += estimate
            except Exception as exc:
                print(str(exc))
                return None

            count += 1

        if count == 0:
            return None

        average = total / float(count)
        return average