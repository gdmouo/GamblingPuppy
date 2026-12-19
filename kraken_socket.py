
import asyncio
import threading
import json
import websockets

KRAKEN_WS_URL = "wss://ws.kraken.com/v2"


def get_coin_tag(ticker):
    match ticker:
        case "KXBTC15M":
            return "BTC/USD"
        case "KXETH15M":
            return "ETH/USD"
        case "KXSOL15M":
            return "SOL/USD"
        case "KXXRP15M":
            return "XRP/USD"
        case _:
            raise ValueError(f"Unknown ticker: {ticker}")

class KrakenSocket:

    def __init__(self, series_ticker):
        self.market_ticker = None
        self.ws_url = KRAKEN_WS_URL
        self.series_ticker = series_ticker
        self.symbol = get_coin_tag(series_ticker)

        self.connected = False
        self.running = True

        stream = threading.Thread(
            target=self.stream_market,
            daemon=True
        )
        stream.start()

    def stream_market(self):
        try:
            asyncio.run(self.connect())
        except Exception as exc:
            print(f"Kraken stream error: {exc}")

    async def subscribe_to_ticker(self, websocket, tag):

        subscription = {
            "method": "subscribe",
            "params": {
                "channel": "ticker",
                "symbol": [tag],
                "snapshot": True
            }
        }

        await websocket.send(json.dumps(subscription))

    async def process_message(self, message):
        data = json.loads(message)

        msg_type = data.get("channel")

        # Subscription confirmation / errors
        if data.get("method") == "subscribe":

            if not data.get("success", False):
                print("Kraken subscription error:", data)

            return

        if data.get("success") is False:
            print("Kraken error:", data)
            return

        # Connection status
        if msg_type == "status":
            return

        # Ticker updates
        if msg_type == "ticker":

            for ticker in data.get("data", []):

                self.market_ticker = {
                    "symbol": ticker["symbol"],
                    "price": float(ticker["last"]),
                    "bid": float(ticker["bid"]),
                    "ask": float(ticker["ask"]),
                    "volume": float(ticker["volume"]),
                    "high": float(ticker["high"]),
                    "low": float(ticker["low"]),
                    "change": float(ticker["change"]),
                    "change_pct": float(ticker["change_pct"])
                }

        elif data.get("error"):
            print("Kraken error:", data)

    async def connect(self):

        backoff = 1
        max_backoff = 60

        while self.running:

            try:
                async with websockets.connect(
                    self.ws_url,
                    ping_interval=20,
                    ping_timeout=30,
                    close_timeout=10
                ) as ws:

                    print(
                        f"Connected to Kraken WebSocket: {self.symbol}"
                    )

                    self.connected = True
                    backoff = 1

                    await self.subscribe_to_ticker(
                        ws,
                        self.symbol
                    )

                    async for message in ws:
                        await self.process_message(message)

            except (
                websockets.ConnectionClosed,
                OSError,
                asyncio.TimeoutError
            ) as e:

                print(
                    f"Connection dropped ({e}). "
                    f"Reconnecting in {backoff}s..."
                )

            except Exception as e:

                print(
                    f"Unexpected error ({e}). "
                    f"Reconnecting in {backoff}s..."
                )

            finally:
                self.connected = False

            if self.running:
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, max_backoff)

    def stop(self):
        self.running = False
