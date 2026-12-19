import numpy as np
from datetime import datetime, timezone
import time
import requests
import pandas as pd

from memory import (Memory)

KRAKEN_URL = "https://api.kraken.com/0/public/OHLC"

class KrakenAPI:
    def __init__(self, series):
        self.session = requests.Session()
        
        match series:
            case "KXBTC15M":
                tag = "XBTUSD"
            case "KXETH15M":
                tag = "ETHUSD"
            case "KXSOL15M":
                tag = "SOLUSD"
            case "KXXRP15M":
                tag = "XRPUSD"

        self.tag = tag

        self.minute_candle_memory = Memory(f'candle_records/.{tag}_minute.json')
        self.daily_candle_memory = Memory(f'candle_records/.{tag}_daily.json')
        self.hourly_candles_memory = Memory(f'candle_records/.{tag}_hourly.json')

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

    def get_candles(self, lookback_hours=24):
        tag = self.tag

        start = int(time.time()) - (lookback_hours * 3600)
        end = int(time.time())

        candles = {}

        response = self.session.get(
            KRAKEN_URL,
            params={
                "pair": tag,
                "interval": 1,
                "since": start
            },
            timeout=15
        )

        response.raise_for_status()

        data = response.json()

        if data.get("error"):
            raise RuntimeError(f"Kraken API error: {data['error']}")

        result = data["result"]

        # Extract the actual trading pair key
        pair_key = next(
            key for key in result
            if key != "last"
        )

        raw_candles = result[pair_key]

        for candle in raw_candles:

            timestamp_unix = int(candle[0])

            if start <= timestamp_unix < end:

                timestamp = pd.to_datetime(
                    timestamp_unix,
                    unit="s",
                    utc=True
                )

                candles[timestamp] = candle

        ordered = sorted(
            candles.values(),
            key=lambda c: c[0]
        )

        if len(ordered) < 30:
            raise RuntimeError(
                f"Not enough historical candles: {len(ordered)}"
            )

        entries = []

        for candle in ordered:
            close = candle[4]
            entries.append({
                "time": str(candle[0]),
                "close": str(close)
            })

        return entries
