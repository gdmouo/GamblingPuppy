import asyncio
import threading
import json
import websockets

COINBASE_WS_URL = "wss://ws-feed.exchange.coinbase.com"

def get_coin_tag(ticker):
    match ticker:
        case "KXBTC15M":
            return "BTC-USD"
        case "KXETH15M":
            return "ETH-USD"
        case "KXSOL15M":
            return "SOL-USD"
        case "KXXRP15M":
            return "XRP-USD"
        
class CoinbaseSocket:
    def __init__(self, series_ticker):
        self.market_ticker = None
        self.ws_url = COINBASE_WS_URL
        self.series_ticker = series_ticker

        stream = threading.Thread(target=self.stream_market, daemon=True)
        stream.start()

    def stream_market(self):
        try:
            asyncio.run(self.connect())
        except Exception as exc:
            print(str(exc))

    async def subscribe_to_ticker(self, websocket, tag):
        subscription = {
            "type": "subscribe",
            "product_ids": [tag],
            "channels": ["ticker","heartbeat"]
        }
        await websocket.send(json.dumps(subscription))

    async def process_message(self, message):
        """Process incoming WebSocket messages"""
        data = json.loads(message)
        msg_type = data.get("type")

        if msg_type == "ticker":
            self.market_ticker = data

        elif msg_type == "error":
            print("Coinbase error:", data)

    async def connect(self):
        backoff = 1  # Start with a 1-second delay
        max_backoff = 60
        
        while True:
            try:
                ws_url = self.ws_url
                tag = get_coin_tag(self.series_ticker)
    
                # ping_timeout=20 ensures dead/silent connections are detected and closed
                async with websockets.connect(
                    ws_url,
                    ping_interval=20,
                    ping_timeout=30,
                ) as ws:
                    print("Connected to Coinbase WebSocket")
                    backoff = 1  # Reset backoff once connected

                    await self.subscribe_to_ticker(ws, tag)
                    # Listen for incoming messages
                    async for message in ws:
                        await self.process_message(message)

            except (websockets.ConnectionClosed, OSError, asyncio.TimeoutError) as e:
                print(f"Connection dropped ({e}). Reconnecting in {backoff}s...")
            except Exception as e:
                print(f"Unexpected error ({e}). Reconnecting in {backoff}s...")

            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, max_backoff)  # Exponential backoff

