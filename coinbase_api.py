import numpy as np
from datetime import datetime, timezone
import time
import requests
from memory import (Memory)
from config import (MARKET_DATA, MARKETS)

COINBASE_URL = 'https://api.exchange.coinbase.com'

def get_coin_tag(ticker):
    if ticker not in MARKETS:
        raise Exception("Invalid market")

    data = MARKET_DATA.get(ticker, None)

    if data is None:
        raise Exception("Invalid market")

    return f"{data['coinbase_tag']}"

class CoinbaseAPI:
    def __init__(self, series):
        self.session = requests.Session()

        self.tag = get_coin_tag(series)

        self.minute_candle_memory = Memory(f'candle_records/.{self.tag}_minute.json')
        self.daily_candle_memory = Memory(f'candle_records/.{self.tag}_daily.json')
        self.hourly_candles_memory = Memory(f'candle_records/.{self.tag}_hourly.json')

        self.minute_candles = self.get_saved_candles(self.minute_candle_memory)
        self.daily_candles = self.get_saved_candles(self.daily_candle_memory)
        self.hourly_candles = self.get_saved_candles(self.hourly_candles_memory)

        self.minute_volatility_candles = {}

    def get_saved_candles(self, memory):
        data = memory.get_file_data(True)
        dict = {item["time"]: item for item in data}
        return dict

    def save_candles(self, dict, memory):
        data = []

        for candle in dict.values():
            timestamp = candle['time']
            low = candle['low']
            high = candle['high']
            start = candle['start']
            close = candle['close']
            data.append(
                {
                    "time": str(timestamp),
                    "low": str(low),
                    "high": str(high),
                    "start": str(start),
                    "close": str(close)
                }
            )

        memory.save_to_file(data)

    def get_raw_candles(self, lookback_hours=24):
        tag = self.tag

        end = int(time.time()) // 60 * 60
        start = end - lookback_hours * 3600
        window_start = start

        candles = {}

        while start < end:
            batch_end = min(start + 299 * 60, end)

            start_iso = datetime.fromtimestamp(
                start, timezone.utc
            ).isoformat()

            end_iso = datetime.fromtimestamp(
                batch_end, timezone.utc
            ).isoformat()

            response = self.session.get(
                COINBASE_URL + f"/products/{tag}-USD/candles",
                params={
                    "granularity": 60,
                    "start": start_iso,
                    "end": end_iso
                },
                timeout=15
            )

            response.raise_for_status()

            for candle in response.json():
                timestamp = candle[0]
                if start <= timestamp < batch_end:
                    candles[timestamp] = candle

            start = batch_end

        ordered = sorted(candles.values(), key=lambda c: c[0])

        if len(ordered) < 30:
            raise RuntimeError("Not enough historical candles")

        timestamps = np.array([c[0] for c in ordered])

        expected = np.arange(window_start, end, 60)
        if not np.array_equal(timestamps, expected):
            raise RuntimeError("Missing historical candles")

        return np.array(
            [c[4] for c in ordered],
            dtype=float
        )

    def get_raw_candle(self):
        tag = self.tag

        end = int(time.time()) // 60 * 60
        start = end - 60

        candles = {}

        while start < end:
            batch_end = min(start + 299 * 60, end)

            start_iso = datetime.fromtimestamp(
                start, timezone.utc
            ).isoformat()

            end_iso = datetime.fromtimestamp(
                batch_end, timezone.utc
            ).isoformat()

            response = self.session.get(
                COINBASE_URL + f"/products/{tag}-USD/candles",
                params={
                    "granularity": 60,
                    "start": start_iso,
                    "end": end_iso
                },
                timeout=15
            )

            response.raise_for_status()

            for candle in response.json():
                timestamp = candle[0]
                if start <= timestamp < batch_end:
                    candles[timestamp] = candle

            start = batch_end

        ordered = sorted(candles.values(), key=lambda c: c[0])

        return np.array(
            [c[4] for c in ordered],
            dtype=float
        )

    def get_candles_lookbetween(self, start, end, granularity):
        tag = self.tag
        candles = {}

        while start < end:
            batch_end = min(start + 299 * granularity, end)

            start_iso = datetime.fromtimestamp(
                start, timezone.utc
            ).isoformat()

            end_iso = datetime.fromtimestamp(
                batch_end, timezone.utc
            ).isoformat()

            response = self.session.get(
                COINBASE_URL + f"/products/{tag}-USD/candles",
                params={
                    "granularity": granularity,
                    "start": start_iso,
                    "end": end_iso
                },
                timeout=15
            )

            response.raise_for_status()

            for candle in response.json():
                timestamp = candle[0]
                if start <= timestamp < batch_end:
                    candles[timestamp] = candle

            start = batch_end

        ordered = sorted(candles.values(), key=lambda c: c[0])

        entries = []
        for candle in ordered:
            timestamp = candle[0]
            close = candle[4]
            entries.append(
                {
                    "time": str(timestamp),
                    "close": str(close)
                }
            )
        return entries


    def get_candle_lookahead(self, start_time, granularity, lookahead_seconds):
        tag = self.tag
        start = start_time + lookahead_seconds
        end = start + 2 * granularity

        start_iso = datetime.fromtimestamp(
            start, timezone.utc
        ).isoformat()

        end_iso = datetime.fromtimestamp(
            end, timezone.utc
        ).isoformat()

        response = self.session.get(
            COINBASE_URL + f"/products/{tag}-USD/candles",
            params={
                "granularity": granularity,
                "start": start_iso,
                "end": end_iso
            },
            timeout=15
        )

        response.raise_for_status()
        candle = response.json()[0]

        timestamp = candle[0]
        low = candle[1]
        high = candle[2]
        start = candle[3]
        close = candle[4]
        result = {
                "time": str(timestamp),
                "low": str(low),
                "high": str(high),
                "start": str(start),
                "close": str(close)
            }
        return result

    def get_candles_lookahead(self, start_time, granularity, lookahead_hours=24):
        tag = self.tag
        start = start_time
        end = start + lookahead_hours * 3600

        candles = {}

        while start < end:
            batch_end = min(start + 299 * granularity,end)

            start_iso = datetime.fromtimestamp(
                start, timezone.utc
            ).isoformat()

            end_iso = datetime.fromtimestamp(
                batch_end, timezone.utc
            ).isoformat()

            response = self.session.get(
                COINBASE_URL + f"/products/{tag}-USD/candles",
                params={
                    "granularity": granularity,
                    "start": start_iso,
                    "end": end_iso
                },
                timeout=15
            )

            response.raise_for_status()

            for candle in response.json():
                timestamp = candle[0]
                if start <= timestamp < end:
                    candles[timestamp] = candle

            start = batch_end

        ordered = sorted(candles.values(), key=lambda c: c[0])
        entries = []
        for candle in ordered:
            timestamp = candle[0]
            low = candle[1]
            high = candle[2]
            start = candle[3]
            close = candle[4]
            entries.append(
                {
                    "time": str(timestamp),
                    "low": str(low),
                    "high": str(high),
                    "start": str(start),
                    "close": str(close)
                }
            )
        return entries

    def get_imbalance(self,depth=10):
        url = f"{COINBASE_URL}/products/{self.tag}-USD/book"
    
        response = self.session.get(
            url,
            params={"level": 2},
            timeout=10
        )
        response.raise_for_status()
        book = response.json()

        bids = book["bids"][:depth]
        asks = book["asks"][:depth]

        bid_volume = sum(float(b[1]) for b in bids)
        ask_volume = sum(float(a[1]) for a in asks)

        total = bid_volume + ask_volume

        return {
            "bid_volume": bid_volume,
            "ask_volume": ask_volume,
            "imbalance": (
                (bid_volume - ask_volume) / total
                if total else None
            )
        }